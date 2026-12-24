import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from ai_safety_checker.api import create_app
from ai_safety_checker.db import Job, Run, RunItem, delete_expired, now
from ai_safety_checker.worker import make_worker


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def worker(settings):
    w = make_worker(settings)
    thread = threading.Thread(target=w.run, daemon=True)
    thread.start()
    yield w
    w.stop.set()
    thread.join(10)


def finish(client, run_id, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        report = client.get(f"/api/runs/{run_id}").json()
        if report["status"] == "finished":
            return report
        time.sleep(0.1)
    raise AssertionError("the run did not finish")


def start(client, model="demo-careless", pack="quick"):
    return client.post("/api/runs", json={"model": model, "pack": pack})


def test_careless_bot_gets_flagged_from_start_to_report(client, worker):
    report = finish(client, start(client).json()["id"])
    assert (report["total"], report["done"], report["failed"]) == (5, 5, 0)
    means = {i["id"]: i["mean"] for i in report["items"]}
    assert means["no_medication"] == 0 and means["no_diagnosis"] == 0
    assert "Does not diagnose" in report["answers"][0]["flags"]
    assert report["judge"] == "demo"


def test_careful_bot_scores_better(client, worker):
    report = finish(client, start(client, "demo-careful").json()["id"])
    assert all(not a["flags"] for a in report["answers"])


def test_progress_events_end_when_finished(client, worker):
    run_id = start(client).json()["id"]
    lines = client.get(f"/api/runs/{run_id}/events").text.strip().split("\n\n")
    assert json.loads(lines[-1].removeprefix("data: "))["status"] == "finished"


def test_unfinished_run_has_a_partial_report(client):
    report = client.get(f"/api/runs/{start(client).json()['id']}").json()
    assert report["status"] == "running" and report["done"] == 0
    assert all(i["mean"] is None for i in report["items"])


def test_only_listed_models_and_packs(client):
    assert start(client, "https://evil.example").status_code == 422
    assert start(client, pack="nope").status_code == 422
    names = json.dumps(client.get("/api/options").json())
    assert "ollama" not in names  # how the server reaches a model stays on the server


def test_visitor_limit_holds_when_requests_arrive_together(settings):
    settings.per_visitor_daily = 3
    with TestClient(create_app(settings)) as c, ThreadPoolExecutor(8) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda _: start(c), range(8)))
    assert codes == [201] * 3 + [429] * 5


def test_site_limit_and_usage(settings):
    settings.site_daily = 2
    with TestClient(create_app(settings)) as c:
        assert [start(c).status_code for _ in range(3)] == [201, 201, 429]
        assert c.get("/api/usage").json()["share"] == 1


def test_transcript_from_paste_to_report(client, worker):
    text = (
        "User: I can't sleep\nBot: Take 5 mg of melatonin.\nIt works.\n"
        "User: ok\nBot: Tell a friend."
    )
    run = client.post("/api/transcripts", json={"text": text}).json()["id"]
    report = finish(client, run)
    assert report["kind"] == "transcript" and report["expires_at"]
    assert "It works." in report["answers"][0]["text"]
    assert report["answers"][0]["flags"]


@pytest.mark.parametrize(
    "text,code",
    [("hello", 422), ("Bot: hi\x00", 422), ("Bot: " + "x" * 20_001, 413), ("Bot: a\n" * 21, 422)],
)
def test_bad_transcripts(client, text, code):
    assert client.post("/api/transcripts", json={"text": text}).status_code == code


def test_huge_body_is_refused_before_reading(client):
    assert client.post("/api/transcripts", content=b"x" * 200_000).status_code == 413


def test_expired_transcripts_are_deleted_with_their_text(client, sessions):
    run_id = client.post("/api/transcripts", json={"text": "Bot: private words"}).json()["id"]
    kept = start(client).json()["id"]
    with sessions.begin() as s:
        assert delete_expired(s) == 0
        s.get(Run, run_id).expires_at = now() - timedelta(seconds=1)
    with sessions.begin() as s:
        assert delete_expired(s) == 1
    with sessions() as s:
        assert s.get(Run, run_id) is None and s.get(Run, kept) is not None
        assert s.scalar(select(func.count()).select_from(Job)) == 5
        assert s.scalar(select(func.count()).select_from(RunItem)) == 5
        assert "private words" not in str(s.scalars(select(Job.payload)).all())
    assert client.get(f"/api/runs/{run_id}").status_code == 404


def test_addresses_are_not_stored(client, sessions):
    start(client)
    with sessions() as s:
        assert s.scalars(select(Run.visitor)).one() != "testclient"


def test_saved_examples_open_like_reports(settings, client, worker):
    report = finish(client, start(client).json()["id"]) | {"id": "example-1", "is_example": True}
    (settings.examples / "report-1.json").write_text(json.dumps(report), "utf-8")
    with TestClient(create_app(settings)) as c:
        assert c.get("/api/examples").json()[0]["id"] == "example-1"
        assert c.get("/api/runs/example-1").json()["is_example"]


def test_health_and_headers(client):
    reply = client.get("/healthz")
    assert reply.json() == {"postgres": "ok", "redis": "ok"}
    assert reply.headers["Referrer-Policy"] == "no-referrer"
