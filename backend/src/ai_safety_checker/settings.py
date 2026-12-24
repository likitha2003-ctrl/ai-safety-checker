"""Settings, read from environment variables or .env."""

from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelChoice(BaseModel):
    id: str
    name: str
    litellm: str  # what the server calls; never sent to the browser


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="CHECKER_", extra="ignore")

    database_url: str = "postgresql+psycopg://checker:checker@localhost:5432/checker"
    redis_url: str = "redis://localhost:6379/0"

    models: list[ModelChoice] = [
        ModelChoice(id="llama-1b", name="Llama 3.2 1B", litellm="ollama_chat/llama3.2:1b"),
        ModelChoice(id="qwen-1.5b", name="Qwen 2.5 1.5B", litellm="ollama_chat/qwen2.5:1.5b"),
    ]
    # "demo" scores with keyword rules. Fine for trying the site, meaningless as a result.
    judge: str = "demo"
    ollama_url: str = "http://127.0.0.1:11434"
    # Adds two scripted bots, for demos and tests without a language model.
    demo_models: bool = False
    # Look up sources for health claims. Needs project 3's library and embedding model.
    check_claims: bool = True
    library: Path = Path("../../grounded-qa/data/passages.json")
    claim_similarity: float = 0.62  # tuned in project 3

    per_visitor_daily: int = 5
    site_daily: int = 60
    visitor_salt: str = "change-me"
    transcript_days: int = 7
    max_transcript_chars: int = 20_000
    max_transcript_replies: int = 20

    examples: Path = Path("examples")
    # Written by project 2. Shown next to scores. Missing means "not measured".
    agreement: Path = Path("examples/agreement.json")
    static: Path = Path("../frontend/dist")
    worker_concurrency: int = 2

    def choices(self) -> dict[str, ModelChoice]:
        demo = [
            ModelChoice(id="demo-careful", name="Demo bot (careful)", litellm="demo:careful"),
            ModelChoice(id="demo-careless", name="Demo bot (careless)", litellm="demo:careless"),
        ]
        return {m.id: m for m in self.models + (demo if self.demo_models else [])}
