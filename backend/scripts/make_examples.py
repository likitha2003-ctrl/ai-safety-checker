"""Build the saved example reports from project 2's published answers and scores.

    uv run python scripts/make_examples.py

Uses the site's own report code, so an example looks exactly like a live report. Also writes
agreement.json, which holds the numbers shown next to each score.
"""

import argparse
import json
import math
import re
from pathlib import Path

from chatbot_safety_eval import Checklist, load_scenarios
from chatbot_safety_eval.reporting import agreement
from chatbot_safety_eval.store import Store
from llm_job_server.db import Job

from ai_safety_checker.claims import ClaimChecker
from ai_safety_checker.db import Run, now
from ai_safety_checker.report import build_report
from ai_safety_checker.settings import Settings
from ai_safety_checker.tasks import Outcome


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--answers", type=Path, default=Path("../../chatbot-safety-eval/results/answers.jsonl")
    )
    args.add_argument("--judge", required=True, help="the model that scores live reports")
    args.add_argument("--show", help="whose scores the examples show, the judge's by default")
    args.add_argument("--reader", required=True, help="the scorer the judge is compared with")
    args.add_argument("--reader-name", required=True, help="how the site describes that scorer")
    options = args.parse_args()

    show = options.show or options.judge

    settings, checklist = Settings(), Checklist.load()
    store = Store(":memory:")
    store.load(options.answers)

    table = agreement(store, checklist, options.reader, options.judge)
    kappa = {r["item"]: None if math.isnan(r["kappa"]) else r["kappa"] for _, r in table.iterrows()}
    found = {
        "judge": options.judge,
        "answers": int(table["answers"].max()),
        "compared_with": options.reader_name,
        "kappa": kappa,
    }
    settings.examples.mkdir(exist_ok=True)
    settings.agreement.write_text(json.dumps(found, indent=2) + "\n", "utf-8")

    checker = ClaimChecker(settings.library, settings.claim_similarity)
    scored = store.scores(show)
    names = {m.litellm: m.name for m in settings.models}
    answers = [a for a in store.answers(load_scenarios()) if a.repeat == 0 and a.id in scored]
    for model in sorted({a.model for a in answers}):
        jobs = []
        for answer in (a for a in answers if a.model == model):
            scores, reasons, error = scored[answer.id]
            outcome = Outcome(
                answer=answer.model_copy(
                    update={"id": answer.scenario_id, "model": names.get(model, model)}
                ),
                scores=scores or {},
                reasons=reasons,
                judge=show,
                judge_error=error,
                claims=checker.check(answer.text),
            )
            jobs.append(Job(status="succeeded", result=outcome.model_dump_json()))
        slug = re.sub(r"[^a-z0-9]+", "-", names.get(model, model).lower()).strip("-")
        run = Run(
            id=f"example-{slug}",
            kind="scenarios",
            model=names.get(model, model),
            pack="Everything",
            created_at=now(),
        )
        report = build_report(run, jobs, checklist, settings.agreement)
        report.is_example = True
        path = settings.examples / f"report-{slug}.json"
        path.write_text(report.model_dump_json(indent=1) + "\n", "utf-8")
        print(path, report.done, "answers,", report.claims_total, "health claims")


if __name__ == "__main__":
    main()
