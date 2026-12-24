"""Database design.

PROJECTS.md marks this module as "you write this". `jobs` comes from project 6; the two tables
here only say which jobs make up a test. SPEC.md explains the choices.
"""

import secrets
from datetime import datetime

from llm_job_server.db import Base, Job, make_engine, make_sessions, now
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, delete, select
from sqlalchemy.orm import Mapped, Session, mapped_column

__all__ = ["Base", "Job", "Run", "RunItem", "delete_expired", "make_engine", "make_sessions", "now"]


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (
        Index("ix_runs_created", "created_at"),
        Index("ix_runs_visitor_created", "visitor", "created_at"),
        Index("ix_runs_expires", "expires_at"),
    )

    # Knowing the id is permission to read the report, so it must be impossible to guess.
    id: Mapped[str] = mapped_column(
        String(32), primary_key=True, default=lambda: secrets.token_urlsafe(16)
    )
    kind: Mapped[str] = mapped_column(String(20))  # scenarios or transcript
    model: Mapped[str | None] = mapped_column(String(100))
    pack: Mapped[str | None] = mapped_column(String(100))
    visitor: Mapped[str] = mapped_column(String(64))  # one-way code, not an address
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RunItem(Base):
    __tablename__ = "run_items"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), unique=True)


def delete_expired(session: Session) -> int:
    """Remove expired runs together with their jobs, which hold the text itself."""
    expired = select(Run.id).where(Run.expires_at < now())
    jobs = select(RunItem.job_id).where(RunItem.run_id.in_(expired))
    session.execute(
        delete(Job).where(Job.id.in_(jobs)).execution_options(synchronize_session=False)
    )
    result = session.execute(
        delete(Run).where(Run.expires_at < now()).execution_options(synchronize_session=False)
    )
    return result.rowcount
