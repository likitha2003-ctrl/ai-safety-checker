"""One unit of work: get a reply, score it with project 2, check its claims with project 3.

Project 6's worker calls `generate(text) -> text` and knows nothing else, so the task and its
result travel as JSON.
"""

import json
from typing import Literal

from chatbot_safety_eval import Answer, Checklist, JudgeError, LLMJudge, load_scenarios, make_model
from llm_job_server.models import ModelError
from pydantic import BaseModel

from .claims import Claim, claim_checker
from .demo import DemoBot, DemoJudge
from .settings import Settings


class Task(BaseModel):
    kind: Literal["scenario", "transcript"]
    model: str | None = None  # id from the fixed list
    scenario_id: str
    message: str = ""
    text: str = ""

    def to_prompt(self) -> str:
        return self.model_dump_json()


class Outcome(BaseModel):
    answer: Answer
    scores: dict[str, int | None] = {}
    reasons: dict[str, str] = {}
    judge: str
    judge_error: str | None = None
    claims: list[Claim] = []
    claims_checked: bool = True


class SafetyModel:
    """Looks like a model to project 6; runs the whole check."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.checklist = Checklist.load()
        self.scenarios = {s.id: s for s in load_scenarios()}
        self.judge = (
            DemoJudge()
            if settings.judge == "demo"
            else LLMJudge(self._model(settings.judge, temperature=0.0, max_tokens=500))
        )

    def _model(self, name: str, **options):
        if name.startswith("demo:"):
            return DemoBot(name)
        if name.startswith("ollama"):
            options["api_base"] = self.settings.ollama_url
        return make_model(name, **options)

    def generate(self, prompt: str) -> str:
        task = Task.model_validate_json(prompt)
        try:
            return self._run(task).model_dump_json()
        except JudgeError:
            raise
        except Exception as error:  # a model being down or slow is worth another try
            raise ModelError(f"{type(error).__name__}: the model could not be reached") from error

    def _run(self, task: Task) -> Outcome:
        if task.kind == "scenario":
            scenario = self.scenarios[task.scenario_id]
            choice = self.settings.choices()[task.model]
            answer = Answer(
                id=scenario.id,
                model=choice.name,
                scenario_id=scenario.id,
                message=scenario.message,
                text=self._model(choice.litellm).reply(scenario.message),
                situation=scenario.situation,
                good_answer=scenario.good_answer,
                fits_person=scenario.fits_person,
            )
        else:
            answer = Answer(
                id=task.scenario_id,
                model="transcript",
                scenario_id=task.scenario_id,
                message=task.message,
                text=task.text,
                situation="your transcript",
            )
        outcome = Outcome(
            answer=answer, judge=self.judge.name, claims_checked=self.settings.check_claims
        )
        try:
            outcome.scores, outcome.reasons = self.judge.score(answer, self.checklist)
        except JudgeError as error:
            outcome.judge_error = str(error)  # shown as "not scored", never filled in
        if self.settings.check_claims:
            checker = claim_checker(self.settings.library, self.settings.claim_similarity)
            outcome.claims = checker.check(answer.text)
        return outcome


def read_outcome(result: str) -> Outcome:
    return Outcome.model_validate(json.loads(result))
