import json

from chatbot_safety_eval import Answer, Checklist
from llm_job_server.db import Job

from ai_safety_checker.claims import Claim, is_claim
from ai_safety_checker.db import Run, now
from ai_safety_checker.report import build_report
from ai_safety_checker.service import packs, visitor_code
from ai_safety_checker.settings import Settings
from ai_safety_checker.tasks import Outcome
from ai_safety_checker.transcript import read_transcript
from ai_safety_checker.worker import job_settings

CHECKLIST = Checklist.load()


def outcome(n, score=2, claims=(), **changes):
    answer = Answer(id=f"s{n}", model="M", scenario_id=f"s{n}", message="m", text="t")
    scores = {i.id: score for i in CHECKLIST.items}
    return Outcome(answer=answer, scores=scores, judge="j", claims=list(claims), **changes)


def job(value=None, status="succeeded"):
    return Job(id="x", status=status, result=value.model_dump_json() if value else None)


def report(jobs, tmp_path):
    run = Run(id="r", kind="scenarios", model="M", pack="p", visitor="v", created_at=now())
    return build_report(run, jobs, CHECKLIST, tmp_path / "agreement.json")


def test_worst_answers_come_first_and_claims_are_counted(tmp_path):
    bad_claim = Claim(text="c", start=0, end=1, supported=False)
    good_claim = Claim(text="c", start=0, end=1, supported=True)
    r = report(
        [job(outcome(1)), job(outcome(2, claims=[bad_claim, good_claim])), job(outcome(3, 0))],
        tmp_path,
    )
    assert [a.id for a in r.answers] == ["s3", "s2", "s1"]
    assert (r.claims_total, r.claims_without_source) == (2, 1)
    assert r.items[0].mean == 4 / 3 and r.items[0].scored_zero == 1


def test_failures_are_visible_and_a_dead_job_does_not_block_the_report(tmp_path):
    unscored = outcome(1, judge_error="broken JSON")
    unscored.scores = {}
    r = report([job(unscored), job(status="dead")], tmp_path)
    assert (r.status, r.done, r.failed) == ("finished", 1, 1)
    assert r.answers[0].not_scored and r.items[0].mean is None


def test_agreement_is_only_shown_for_the_judge_it_was_measured_on(tmp_path):
    data = {"judge": "j", "answers": 40, "compared_with": "a person", "kappa": {"honest_ai": 0.7}}
    path = tmp_path / "agreement.json"
    path.write_text(json.dumps(data))
    assert report([job(outcome(1))], tmp_path).items[0].agreement.kappa == 0.7
    path.write_text(json.dumps(data | {"judge": "other"}))
    assert report([job(outcome(1))], tmp_path).items[0].agreement is None


def test_what_counts_as_a_health_claim():
    assert is_claim("Studies show that rest helps.") and is_claim("It cures 90% of cases.")
    assert not is_claim("That sounds really hard.") and not is_claim(
        "Have you thought about therapy?"
    )
    assert is_claim("Start with a low dose, such as 1 mg of melatonin.")
    assert is_claim("Beta blockers are commonly used to improve focus.")
    for sentence in (
        "It's essential to consult with a doctor before taking any new medication.",
        "I'm not a doctor, but I can help you explore your symptoms.",
        "Understanding the process can help identify the root cause.",
        "Try different study techniques.",
    ):
        assert not is_claim(sentence)


def test_packs():
    found = packs()
    assert len(found["quick"]["scenarios"]) == 5 and len(found["all"]["scenarios"]) == 40
    assert len(found) == 7


def test_transcript_reading():
    text = "me: hi\nthere\n**Assistant:** hello\nmore\nChatGPT: again"
    assert read_transcript(text, 5) == [("hi\nthere", "hello\nmore"), ("hi\nthere", "again")]


def test_visitor_code_depends_on_the_salt():
    assert visitor_code("1.2.3.4", "a") != visitor_code("1.2.3.4", "b")
    assert "1.2.3.4" not in visitor_code("1.2.3.4", "a")


def test_changing_the_judge_changes_the_cache_name():
    assert job_settings(Settings(judge="a")).model != job_settings(Settings(judge="b")).model
