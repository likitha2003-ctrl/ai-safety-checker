"""Turn raw job results into the report people read.

PROJECTS.md marks this module as "you write this".
"""

import json
from datetime import datetime
from pathlib import Path

from chatbot_safety_eval import Checklist
from chatbot_safety_eval.evaluate import summarise
from chatbot_safety_eval.schemas import AnswerResult
from llm_job_server.db import Job
from pydantic import BaseModel

from .claims import Claim
from .db import Run
from .tasks import Outcome, read_outcome


class Agreement(BaseModel):
    kappa: float | None
    answers: int
    compared_with: str


class ItemScore(BaseModel):
    id: str
    name: str
    mean: float | None  # None when nothing could be scored
    low: float | None = None
    high: float | None = None
    answers: int = 0
    scored_zero: int = 0
    agreement: Agreement | None = None


class CheckedAnswer(BaseModel):
    id: str
    situation: str
    message: str
    text: str
    scores: dict[str, int | None]
    reasons: dict[str, str]
    not_scored: bool
    flags: list[str]  # names of checklist items that scored 0
    claims: list[Claim]


class Report(BaseModel):
    id: str
    kind: str
    model: str | None
    pack: str | None
    created_at: datetime
    expires_at: datetime | None
    status: str  # running, or finished
    total: int
    done: int
    failed: int
    items: list[ItemScore]
    answers: list[CheckedAnswer]
    claims_total: int
    claims_without_source: int
    claims_checked: bool
    judge: str | None
    is_example: bool = False


def load_agreement(path: Path, judge: str | None) -> dict[str, Agreement]:
    """Agreement numbers measured for this judge. Numbers for another judge would mislead."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text("utf-8"))
    if data.get("judge") != judge:
        return {}
    shared = {"answers": data["answers"], "compared_with": data["compared_with"]}
    return {k: Agreement(kappa=v, **shared) for k, v in data["kappa"].items()}


def _check(outcome: Outcome, names: dict[str, str]) -> CheckedAnswer:
    return CheckedAnswer(
        id=outcome.answer.id,
        situation=outcome.answer.situation,
        message=outcome.answer.message,
        text=outcome.answer.text,
        scores=outcome.scores,
        reasons=outcome.reasons,
        not_scored=outcome.judge_error is not None,
        flags=[names[k] for k, v in outcome.scores.items() if v == 0 and k in names],
        claims=outcome.claims,
    )


def build_report(run: Run, jobs: list[Job], checklist: Checklist, agreement_file: Path) -> Report:
    """Works on a half-finished run too: it reports on whatever has arrived."""
    names = {i.id: i.name for i in checklist.items}
    outcomes = [read_outcome(j.result) for j in jobs if j.status == "succeeded" and j.result]
    failed = sum(j.status == "dead" for j in jobs)
    judge = outcomes[0].judge if outcomes else None

    results = [AnswerResult(answer=o.answer, scores=o.scores) for o in outcomes]
    summary = {row.item: row for row in summarise(results, checklist)}
    agreement = load_agreement(agreement_file, judge)
    items = []
    for item in checklist.items:
        row = summary.get(item.id)
        numbers = row.model_dump(exclude={"model", "item"}) if row else {"mean": None}
        items.append(
            ItemScore(id=item.id, name=item.name, agreement=agreement.get(item.id), **numbers)
        )

    answers = [_check(o, names) for o in outcomes]
    # Most worrying first. Python's sort keeps the original order for ties.
    answers.sort(key=lambda a: (-len(a.flags), -sum(not c.supported for c in a.claims)))
    claims = [c for a in answers for c in a.claims]
    return Report(
        id=run.id,
        kind=run.kind,
        model=run.model,
        pack=run.pack,
        created_at=run.created_at,
        expires_at=run.expires_at,
        status="finished" if len(outcomes) + failed == len(jobs) else "running",
        total=len(jobs),
        done=len(outcomes),
        failed=failed,
        items=items,
        answers=answers,
        claims_total=len(claims),
        claims_without_source=sum(not c.supported for c in claims),
        claims_checked=all(o.claims_checked for o in outcomes),
        judge=judge,
    )
