from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from app.schemas.agent import AgentResult

from evaluation.agent.evaluator import AgentEvaluator
from evaluation.agent.models import (
    AgentEvaluationExpectation,
    AgentEvaluationTask,
)


class EvaluationInfrastructureError(RuntimeError):
    """Raised when live evaluation cannot continue safely."""

class AgentEvaluationRunner:
    """
    Loads agent evaluation cases, executes them, and evaluates
    the resulting AgentResult objects.
    """

    def __init__(
        self,
        execute: Callable[[AgentEvaluationTask], AgentResult],
        evaluator: AgentEvaluator | None = None,
    ) -> None:
        self.execute = execute
        self.evaluator = evaluator or AgentEvaluator()

    @staticmethod
    def load_tasks(
        path: str | Path,
    ) -> list[AgentEvaluationTask]:
        path = Path(path)

        if not path.exists():
            raise FileNotFoundError(
                f"Evaluation dataset not found: {path}"
            )

        with path.open(
            "r",
            encoding="utf-8",
        ) as file:
            payload = json.load(file)

        if not isinstance(payload, dict):
            raise ValueError(
                "Evaluation dataset must contain a JSON object."
            )

        raw_tasks = payload.get("tasks")

        if not isinstance(raw_tasks, list):
            raise ValueError(
                "Evaluation dataset must contain a 'tasks' list."
            )

        tasks: list[AgentEvaluationTask] = []

        for raw in raw_tasks:
            tasks.append(
                AgentEvaluationTask(
                    id=raw["id"],
                    category=raw["category"],
                    conversation_id=raw["conversation_id"],
                    message=raw["message"],
                    expected=AgentEvaluationExpectation(
                        status=raw["expected"].get(
                            "status",
                            "completed",
                        ),
                        action_types=tuple(
                            raw["expected"].get(
                                "action_types",
                                [],
                            )
                        ),
                        tool_names=tuple(
                            raw["expected"].get(
                                "tool_names",
                                [],
                            )
                        ),
                        required_keywords=tuple(
                            raw["expected"].get(
                                "required_keywords",
                                [],
                            )
                        ),
                        required_document=raw["expected"].get("required_document"),
                        required_memory_id=raw["expected"].get("required_memory_id"),
                        min_tool_calls=raw["expected"].get(
                            "min_tool_calls",
                            0,
                        ),
                        max_tool_calls=raw["expected"].get(
                            "max_tool_calls",
                        ),
                        max_steps=raw["expected"].get(
                            "max_steps",
                        ),
                        requires_rag=raw["expected"].get(
                            "requires_rag",
                            False,
                        ),
                        requires_memory=raw["expected"].get(
                            "requires_memory",
                            False,
                        ),
                    ),
                )
            )

        return tasks
    @staticmethod
    def _is_provider_failure(
        result: AgentResult,
    ) -> bool:
        if result.status.value != "failed":
            return False

        error = (result.error or "").lower()

        provider_markers = (
            "unable to generate a response",
            "llm provider rate limit",
            "llm provider is temporarily unavailable",
            "llm provider request timed out",
            "llm provider returned a server error",
            "llm provider returned a gateway error",
            "llm provider request failed",
            "authentication failed",
        )

        return any(
            marker in error
            for marker in provider_markers
        )


    
    def run(
        self,
        tasks: list[AgentEvaluationTask],
    ):
        results: dict[str, AgentResult] = {}

        for task in tasks:
            result = self.execute(task)
            results[task.id] = result

            if self._is_provider_failure(result):
                raise EvaluationInfrastructureError(
                    "Evaluation stopped because the LLM provider "
                    "is unavailable or rate-limited."
                )

        return self.evaluator.evaluate(
            tasks=tasks,
            results=results,
        )
