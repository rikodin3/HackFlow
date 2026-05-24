#!/usr/bin/env python3
"""Simple CLI to call the PlannerAgent from the terminal.

Usage:
    python run_planner_chat.py "Your prompt here"

If no args are given, it will prompt interactively.
"""
import sys
import argparse
import json
from pathlib import Path

from src.planner.agent import PlannerAgent


def load_form(path: str):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(path)
    return json.loads(p.read_text())


def main():
    parser = argparse.ArgumentParser(description="Run PlannerAgent chat from the terminal")
    parser.add_argument("prompt", nargs="?", help="Prompt to send to the planner")
    parser.add_argument("--form", "-f", help="Path to a planner form JSON file to include as context")
    args = parser.parse_args()

    if args.prompt:
        prompt = args.prompt
    else:
        try:
            prompt = input("Planner prompt: ")
        except EOFError:
            return

    form = None
    if args.form:
        try:
            form = load_form(args.form)
        except Exception as e:
            print(f"Failed to load form {args.form}: {e}")
            return

    agent = PlannerAgent()
    try:
        out = agent.run(prompt, form=form)
    except Exception as e:
        print("Error running planner:", e)
        raise

    print(out)


if __name__ == "__main__":
    main()
