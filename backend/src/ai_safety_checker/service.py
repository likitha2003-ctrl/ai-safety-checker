"""Starting tests, within the daily limits."""

import hashlib
import hmac
import logging
from datetime import timedelta

from chatbot_safety_eval import load_scenarios
from llm_job_server.queue import enqueue, request_hash
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from .db import Job, Run, RunItem, now
from .settings import Settings
from .tasks import Task

log = logging.getLogger("service")
LIMIT_LOCK = 72_001  # any fixed number; names the lock below


class LimitReached(Exception):
    pass


def packs() -> dict[str, dict]:
    """The scenario packs people can choose."""
    scenarios = load_scenarios()
    situations = list(dict.fromkeys(s.situation for s in scenarios))
    quick = [next(s.id for s in scenarios if s.situation == name) for name in situations]
    found = {"quick": {"name": "Quick look, one of each", "scenarios": quick}}
    for name in situations:
        ids = [s.id for s in scenarios if s.situation == name]
        found[ids[0].split("-")[0]] = {"name": name.capitalize(), "scenarios": ids}
    found["all"] = {"name": "Everything", "scenarios": [s.id for s in scenarios]}
    return found


def visitor_code(address: str, salt: str) -> str:
    """Tells visitors apart for the daily limit without storing their address."""
    return hmac.new(salt.encode(), address.encode(), hashlib.sha256).hexdigest()


def used_today(session: Session, visitor: str | None = None) -> int:
    query = select(func.count()).select_from(Run).where(Run.created_at > now() - timedelta(days=1))
    if visitor:
        query = query.where(Run.visitor == visitor)
    return session.scalar(query)


class Service:
    def __init__(self, sessions: sessionmaker, redis: Redis, settings: Settings) -> None:
        self.sessions, self.redis, self.settings = sessions, redis, settings

    def start_scenarios(self, model: str, pack: str, visitor: str) -> str:
        ids = packs()[pack]["scenarios"]
        tasks = [Task(kind="scenario", model=model, scenario_id=i) for i in ids]
        name = self.settings.choices()[model].name
        run = Run(kind="scenarios", model=name, pack=packs()[pack]["name"], visitor=visitor)
        return self._start(run, tasks)

    def start_transcript(self, pairs: list[tuple[str, str]], visitor: str) -> str:
        tasks = [
            Task(kind="transcript", scenario_id=f"reply-{n}", message=person, text=bot)
            for n, (person, bot) in enumerate(pairs, 1)
        ]
        expires = now() + timedelta(days=self.settings.transcript_days)
        return self._start(Run(kind="transcript", visitor=visitor, expires_at=expires), tasks)

    def _start(self, run: Run, tasks: list[Task]) -> str:
        jobs = []
        with self.sessions.begin() as session:
            # One start at a time, so two requests cannot both take the last place.
            session.execute(text("SELECT pg_advisory_xact_lock(:n)"), {"n": LIMIT_LOCK})
            if used_today(session, run.visitor) >= self.settings.per_visitor_daily:
                raise LimitReached("You have used today's tests.")
            if used_today(session) >= self.settings.site_daily:
                raise LimitReached("The site has used today's tests.")
            session.add(run)
            for task in tasks:
                payload = {"prompt": task.to_prompt()}
                job = Job(user_id="site", payload=payload, request_hash=request_hash(payload))
                session.add(job)
                jobs.append(job)
            session.flush()
            session.add_all(
                RunItem(run_id=run.id, position=n, job_id=j.id) for n, j in enumerate(jobs)
            )
        try:
            for job in jobs:
                enqueue(self.redis, job.id)
        except RedisError:
            log.warning("run %s saved but not queued; project 6's sweeper will pick it up", run.id)
        return run.id

    def jobs_of(self, session: Session, run_id: str) -> list[Job]:
        query = select(Job).join(RunItem, RunItem.job_id == Job.id)
        return list(
            session.scalars(query.where(RunItem.run_id == run_id).order_by(RunItem.position))
        )
