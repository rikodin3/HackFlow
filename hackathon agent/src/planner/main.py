"""CLI entry point for the planner package."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    project_root = Path(__file__).resolve().parents[2]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

from src.planner.engine import PlannerEngine
from src.planner.models import PlannerForm


def _load_form(path: str | Path) -> PlannerForm:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return PlannerForm.model_validate(payload)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the HackFlow planner.")
    parser.add_argument(
        "--form",
        required=True,
        help="Path to a JSON file containing a PlannerForm payload.",
    )
    parser.add_argument(
        "--question",
        help="Optional question to send to the planner chat helper instead of generating a plan.",
    )
    return parser


def run(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    form = _load_form(args.form)
    engine = PlannerEngine()

    if args.question:
        response = engine.chat(args.question)
        print(response if isinstance(response, str) else json.dumps(response.model_dump(), indent=2))
        return 0

    plan = engine.generate_plan(form)
    print(json.dumps(plan.model_dump(), indent=2))
    return 0


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
