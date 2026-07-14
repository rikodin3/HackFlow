import argparse
import json
import sys
from pathlib import Path
from typing import Optional, List

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.planner.engine import PlannerEngine
from src.planner.form import collect_form_input, load_form_from_json, save_form_to_json
from src.settings import Settings


def run(argv: Optional[List[str]] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    parser = argparse.ArgumentParser(description="HackFlow scope planning")
    parser.add_argument("--input", "--form", dest="input_path", type=str, help="Path to a JSON form input file")
    parser.add_argument("--save-input", type=str, help="Save the interactive form to JSON")
    parser.add_argument("--no-llm", action="store_true", help="Use heuristic planner only")
    args = parser.parse_args(argv)

    try:
        if args.input_path:
            form = load_form_from_json(args.input_path)
        else:
            form = collect_form_input()

        if args.save_input:
            save_form_to_json(form, args.save_input)

        try:
            engine = PlannerEngine(use_llm=not args.no_llm)
        except TypeError:
            # Fallback for tests mocking PlannerEngine with a zero-argument callable
            engine = PlannerEngine()
        output = engine.generate_plan(form)
        print(json.dumps(output.model_dump(), indent=2, default=str))
        return 0
    except Exception as exc:
        print(f"Execution Failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run())

