"""Real Postgres, and fakeredis unless CHECKER_REDIS_URL points at a real server."""

import os
import socket
import threading

import pytest
from alembic import command
from alembic.config import Config
from redis import Redis
from sqlalchemy import text

from ai_safety_checker.db import make_engine, make_sessions
from ai_safety_checker.settings import Settings


@pytest.fixture(scope="session")
def redis_url():
    if url := os.environ.get("TEST_REDIS_URL"):
        yield url
        return
    from fakeredis import TcpFakeServer

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = TcpFakeServer(("127.0.0.1", port), server_type="redis")
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"redis://127.0.0.1:{port}/0"
    server.shutdown()


def migrate(url: str) -> None:
    """Build the tables the way a real server does, then check they match the models."""
    config = Config("alembic.ini")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CHECKER_DATABASE_URL", url)
        command.upgrade(config, "head")
        command.check(config)


@pytest.fixture(scope="session")
def database_url(tmp_path_factory):
    if url := os.environ.get("TEST_DATABASE_URL"):
        migrate(url)
        yield url
        return
    import pixeltable_pgserver

    server = pixeltable_pgserver.get_server(tmp_path_factory.mktemp("pg"), cleanup_mode="stop")
    url = server.get_uri().replace("postgresql://", "postgresql+psycopg://")
    migrate(url)
    yield url
    server.cleanup()


@pytest.fixture
def settings(redis_url, database_url, tmp_path):
    engine = make_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE run_items, runs, jobs"))
    engine.dispose()
    Redis.from_url(redis_url).flushall()
    return Settings(
        database_url=database_url,
        redis_url=redis_url,
        judge="demo",
        demo_models=True,
        check_claims=False,
        examples=tmp_path,
        agreement=tmp_path / "agreement.json",
        static=tmp_path,
    )


@pytest.fixture
def sessions(settings):
    engine = make_engine(settings.database_url)
    yield make_sessions(engine)
    engine.dispose()
