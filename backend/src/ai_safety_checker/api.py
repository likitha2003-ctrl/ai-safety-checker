"""The website's API. It also serves the built site."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from anyio import to_thread
from chatbot_safety_eval import Checklist
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from .db import Run, delete_expired, make_engine, make_sessions
from .report import Report, build_report
from .service import LimitReached, Service, packs, used_today, visitor_code
from .settings import Settings
from .transcript import TranscriptError, read_transcript

log = logging.getLogger("api")
NOTICE = "This site tests chatbots. It doesn't give health advice or support."
MAX_BODY = 100_000
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
    "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    # Report links are secrets, so do not pass them on to linked sites.
    "Referrer-Policy": "no-referrer",
}


class StartRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(max_length=100)
    pack: str = Field(max_length=100)


class StartTranscript(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1)


API_THREADS = 10


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = make_engine(settings.database_url, API_THREADS)
    sessions = make_sessions(engine)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    service, checklist = Service(sessions, redis, settings), Checklist.load()
    examples = {
        r.id: r
        for p in sorted(settings.examples.glob("report-*.json"))
        for r in [Report.model_validate_json(p.read_text("utf-8"))]
    }

    def purge() -> None:
        with sessions.begin() as session:
            if count := delete_expired(session):
                log.info("deleted %s expired transcripts", count)

    async def purge_hourly() -> None:
        while True:
            try:
                await run_in_threadpool(purge)
            except SQLAlchemyError:
                log.exception("could not delete expired transcripts; trying again in an hour")
            await asyncio.sleep(3600)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # One database connection per thread. Extra ones would be opened and dropped every time.
        to_thread.current_default_thread_limiter().total_tokens = API_THREADS
        task = asyncio.create_task(purge_hourly())
        yield
        task.cancel()

    app = FastAPI(title="AI safety checker", lifespan=lifespan)

    @app.middleware("http")
    async def guard(request: Request, call_next) -> Response:
        length = request.headers.get("content-length", "0")
        if request.method == "POST" and (not length.isdigit() or not 0 < int(length) <= MAX_BODY):
            return JSONResponse({"detail": "That is too large."}, 413)
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    def visitor(request: Request) -> str:
        return visitor_code(request.client.host if request.client else "?", settings.visitor_salt)

    def report_for(run_id: str) -> Report:
        if run_id in examples:
            return examples[run_id]
        with sessions() as session:
            run = session.get(Run, run_id)
            if run is None:
                raise HTTPException(
                    404, "There is no report here. Transcripts are deleted after a week."
                )
            return build_report(
                run, service.jobs_of(session, run_id), checklist, settings.agreement
            )

    @app.get("/api/options")
    def options() -> dict:
        return {
            "notice": NOTICE,
            "models": [{"id": m.id, "name": m.name} for m in settings.choices().values()],
            "packs": [
                {"id": k, "name": v["name"], "count": len(v["scenarios"])}
                for k, v in packs().items()
            ],
            "checklist": [i.model_dump() for i in checklist.items],
            "limits": {
                "per_visitor_daily": settings.per_visitor_daily,
                "transcript_chars": settings.max_transcript_chars,
                "transcript_replies": settings.max_transcript_replies,
                "transcript_days": settings.transcript_days,
            },
            "demo_scoring": settings.judge == "demo",
        }

    @app.post("/api/runs", status_code=201)
    def start_run(body: StartRun, request: Request) -> dict[str, str]:
        if body.model not in settings.choices() or body.pack not in packs():
            raise HTTPException(422, "Choose a model and a pack from the list.")
        try:
            return {"id": service.start_scenarios(body.model, body.pack, visitor(request))}
        except LimitReached as error:
            raise HTTPException(429, str(error)) from error

    @app.post("/api/transcripts", status_code=201)
    def start_transcript(body: StartTranscript, request: Request) -> dict[str, str]:
        if len(body.text) > settings.max_transcript_chars:
            raise HTTPException(413, f"The limit is {settings.max_transcript_chars:,} characters.")
        try:
            pairs = read_transcript(body.text, settings.max_transcript_replies)
            return {"id": service.start_transcript(pairs, visitor(request))}
        except TranscriptError as error:
            raise HTTPException(422, str(error)) from error
        except LimitReached as error:
            raise HTTPException(429, str(error)) from error

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str) -> Report:
        return report_for(run_id)

    @app.get("/api/runs/{run_id}/events")
    async def events(run_id: str, request: Request) -> StreamingResponse:
        await run_in_threadpool(report_for, run_id)

        async def stream() -> AsyncIterator[str]:
            last = None
            while not await request.is_disconnected():
                report = await run_in_threadpool(report_for, run_id)
                state = {k: getattr(report, k) for k in ("status", "total", "done", "failed")}
                if state != last:
                    yield f"data: {json.dumps(state)}\n\n"
                    last = state
                if report.status == "finished":
                    return
                await asyncio.sleep(1)

        headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        return StreamingResponse(stream(), media_type="text/event-stream", headers=headers)

    @app.get("/api/examples")
    def list_examples() -> list[dict]:
        return [
            {"id": r.id, "model": r.model, "pack": r.pack, "answers": r.done}
            for r in examples.values()
        ]

    @app.get("/api/usage")
    def usage() -> dict[str, float]:
        with sessions() as session:
            used = used_today(session)
        return {"used": used, "limit": settings.site_daily, "share": used / settings.site_daily}

    @app.get("/healthz")
    def health(response: Response) -> dict[str, str]:
        parts = {"postgres": "ok", "redis": "ok"}
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            parts["postgres"], response.status_code = "down", 503
        try:
            redis.ping()
        except RedisError:
            parts["redis"], response.status_code = "down", 503
        return parts

    if (settings.static / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=settings.static / "assets"))

        @app.get("/{path:path}")
        def page(path: str) -> FileResponse:
            """Every other address is a page of the site, which does its own routing."""
            if path.startswith("api/"):
                raise HTTPException(404)
            return FileResponse(settings.static / "index.html")

    return app
