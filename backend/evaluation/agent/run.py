from __future__ import annotations

import argparse
import json
import os
from tempfile import TemporaryDirectory
from pathlib import Path

from evaluation.agent.evaluator import AgentEvaluator
from evaluation.agent.runner import AgentEvaluationRunner, EvaluationInfrastructureError


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Nexus against live Gemini.")
    parser.add_argument("--live", required=True, action="store_true",
                        help="Allow provider calls with the synthetic evaluation dataset.")
    parser.add_argument("--output", type=Path, default=Path("evaluation/agent/live-report.json"))
    args = parser.parse_args()
    with TemporaryDirectory(prefix="nexus-eval-") as folder:
        # Set paths before importing any application stores. Run in a fresh process.
        os.environ.update(
            ENVIRONMENT="evaluation",
            DATABASE_URL="sqlite://",
            CHROMA_PATH=str(Path(folder) / "chroma"),
            ANONYMIZED_TELEMETRY="false",
        )
        run_live(args.output)


def run_live(output_path: Path) -> None:
    from evaluation.agent.app_runner import execute_agent_task, seed_workspace

    seed_workspace()
    tasks_path = Path(__file__).with_name("tasks.json")
    tasks = AgentEvaluationRunner.load_tasks(
        tasks_path
    )

    runner = AgentEvaluationRunner(
        execute=execute_agent_task,
        evaluator=AgentEvaluator(),
    )

    try:
        report = runner.run(tasks)
    except EvaluationInfrastructureError as exc:
        raise SystemExit(str(exc)) from exc

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with output_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            report.to_dict(),
            file,
            indent=2,
            ensure_ascii=False,
        )

    metrics = report.metrics

    print("\nNexus Agent Evaluation")
    print("=" * 32)

    print(
        f"Tasks:                 {metrics.total_tasks}"
    )
    print(
        f"Successful:            {metrics.successful_tasks}"
    )
    print(
        f"Task success rate:     {metrics.task_success_rate:.2%}"
    )
    print(
        f"Tool selection:        {metrics.tool_selection_accuracy:.2%}"
    )
    print(
        f"Tool execution:        {metrics.tool_execution_success_rate:.2%}"
    )
    print(
        f"Average steps:         {metrics.average_steps:.2f}"
    )
    print(
        "Avg unnecessary tools: "
        f"{metrics.average_unnecessary_tool_calls:.2f}"
    )
    print(
        f"Max-step failures:     {metrics.maximum_step_failures}"
    )
    print(
        f"Answer relevance:      {metrics.average_answer_relevance:.2%}"
    )
    print(
        f"Evidence check:        {metrics.average_groundedness:.2%}"
    )

    print(
        f"\nReport written to: {output_path}"
    )

    if metrics.successful_tasks != metrics.total_tasks:
        raise SystemExit(1)


if __name__ == "__main__":
    main()