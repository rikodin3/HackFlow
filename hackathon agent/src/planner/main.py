import argparse
import json
import sys
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.planner.engine import PlannerEngine
from src.planner.form import collect_form_input, load_form_from_json, save_form_to_json
from src.settings import Settings


def run_scope_planning_agent(
    input_path: Optional[str] = None,
    save_input_path: Optional[str] = None,
    use_llm: bool = True,
) -> dict:
    print("Starting Scope Planning Agent...")

    if input_path:
        form = load_form_from_json(input_path)
    else:
        form = collect_form_input()

    if save_input_path:
        save_form_to_json(form, save_input_path)

    engine = PlannerEngine(Settings(), use_llm=use_llm)
    output = engine.run(form)
    return output.model_dump()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HackFlow scope planning")
    parser.add_argument("--input", type=str, help="Path to a JSON form input file")
    parser.add_argument("--save-input", type=str, help="Save the interactive form to JSON")
    parser.add_argument("--no-llm", action="store_true", help="Use heuristic planner only")
    args = parser.parse_args()

    try:
        result = run_scope_planning_agent(
            input_path=args.input,
            save_input_path=args.save_input,
            use_llm=not args.no_llm,
        )
        print("\n=== FINAL EXECUTION PLAN ===")
        print(json.dumps(result, indent=2))
    except Exception as exc:
        print(f"Execution Failed: {exc}")
        sys.exit(1)
