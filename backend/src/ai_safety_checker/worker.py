"""Project 6's worker, running whole safety checks instead of single prompts."""

import logging
import signal

from llm_job_server.settings import Settings as JobSettings
from llm_job_server.worker import Worker
from redis import Redis

from .db import make_engine, make_sessions
from .settings import Settings
from .tasks import SafetyModel


def job_settings(settings: Settings) -> JobSettings:
    # The name is part of the cache key, so changing the judge never reuses old scores.
    name = f"safety-v1:{settings.judge}:{settings.check_claims}:{settings.claim_similarity}"
    return JobSettings(
        database_url=settings.database_url,
        redis_url=settings.redis_url,
        model=name,
        max_attempts=3,
        worker_concurrency=settings.worker_concurrency,
    )


def make_worker(settings: Settings) -> Worker:
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    engine = make_engine(settings.database_url, settings.worker_concurrency)
    return Worker(redis, make_sessions(engine), SafetyModel(settings), job_settings(settings))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    worker = make_worker(Settings())
    signal.signal(signal.SIGTERM, lambda *_: worker.stop.set())
    logging.info("worker started, judge: %s", worker.model.judge.name)
    try:
        worker.run()
    except KeyboardInterrupt:
        worker.stop.set()


if __name__ == "__main__":
    main()
