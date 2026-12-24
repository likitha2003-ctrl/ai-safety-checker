"""Run the whole site on a laptop without Docker: uv run python dev.py

Starts Postgres (from the pixeltable-pgserver package), an in-memory stand-in for Redis, the
worker and the web server at http://127.0.0.1:8080. For trying things out only.
"""

import argparse
import os
import subprocess
import sys
import threading
from pathlib import Path


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--port", type=int, default=8080)
    args.add_argument("--data", type=Path, default=Path.home() / ".ai-safety-checker-dev")
    args.add_argument("--judge", default="demo", help="for example ollama_chat/qwen2.5:1.5b")
    args.add_argument("--no-claims", action="store_true", help="skip looking up sources")
    options = args.parse_args()

    import pixeltable_pgserver
    from fakeredis import TcpFakeServer

    options.data.mkdir(parents=True, exist_ok=True)
    postgres = pixeltable_pgserver.get_server(options.data, cleanup_mode="stop")
    redis_port = options.port + 1
    redis = TcpFakeServer(("127.0.0.1", redis_port), server_type="redis")
    redis.daemon_threads = True
    threading.Thread(target=redis.serve_forever, daemon=True).start()

    url = postgres.get_uri().replace("postgresql://", "postgresql+psycopg://")
    env = {
        "CHECKER_DATABASE_URL": url,
        "CHECKER_REDIS_URL": f"redis://127.0.0.1:{redis_port}/0",
        "CHECKER_JUDGE": options.judge,
        "CHECKER_DEMO_MODELS": "true",
        "CHECKER_CHECK_CLAIMS": str(not options.no_claims),
        "CHECKER_PER_VISITOR_DAILY": "1000",
        "CHECKER_SITE_DAILY": "1000",
        **os.environ,
    }
    run = [sys.executable, "-m"]
    subprocess.run([*run, "alembic", "upgrade", "head"], env=env, check=True)
    worker = subprocess.Popen([*run, "ai_safety_checker.worker"], env=env)
    try:
        web = ["uvicorn", "--factory", "ai_safety_checker.api:create_app", "--port"]
        subprocess.run([*run, *web, str(options.port)], env=env)
    except KeyboardInterrupt:
        pass
    finally:
        worker.terminate()
        worker.wait(10)
        postgres.cleanup()


if __name__ == "__main__":
    main()
