"""Planner form collection, loading, and saving."""

import json
from pathlib import Path
from src.planner.models import PlannerForm, HackathonRules, IdeaInput, TeamInput, TeamMember


def collect_form_input() -> PlannerForm:
    """Collect form input interactively from the console."""
    print("\n--- Hackathon Planner Form Input ---")
    hack_name = input("Hackathon Name: ").strip() or "General Hackathon"
    hack_url = input("Hackathon URL: ").strip() or "https://example.com"
    time_limit = input("Time Limit (hours, default 48): ").strip()
    try:
        time_limit_hours = float(time_limit) if time_limit else 48.0
    except ValueError:
        time_limit_hours = 48.0

    idea_name = input("Project Idea Name: ").strip() or "My Project"
    one_liner = input("One-liner/Description: ").strip() or "A cool project"

    features_input = input("Core features (comma-separated): ").strip()
    features = [f.strip() for f in features_input.split(",") if f.strip()] if features_input else ["MVP"]

    member_name = input("Developer Name (default Alice): ").strip() or "Alice"
    avail = input("Available Hours (default 24): ").strip()
    try:
        availability_hours = float(avail) if avail else 24.0
    except ValueError:
        availability_hours = 24.0

    return PlannerForm(
        hackathon=HackathonRules(name=hack_name, url=hack_url, time_limit_hours=time_limit_hours),
        idea=IdeaInput(name=idea_name, one_liner=one_liner, core_features=features),
        team=TeamInput(members=[TeamMember(name=member_name, availability_hours=availability_hours)]),
    )


def load_form_from_json(path: str) -> PlannerForm:
    """Load a PlannerForm from a JSON file."""
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    return PlannerForm.model_validate(data)


def save_form_to_json(form: PlannerForm, path: str) -> None:
    """Save a PlannerForm to a JSON file."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(form.model_dump(), indent=2, default=str), encoding="utf-8")
