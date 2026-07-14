import json

import src.planner.main as planner_main
from src.planner.models import PlannerOutput, ScopeCheck


def test_cli_generates_plan(tmp_path, monkeypatch, capsys):
    form_payload = {
        "hackathon": {
            "name": "Test Hack",
            "url": "https://example.com",
            "time_limit_hours": 24,
            "team_size_limit": 4,
            "rules_text": "Build an MVP.",
        },
        "idea": {
            "name": "Idea",
            "core_features": ["Frontend", "Backend"],
        },
        "team": {
            "members": [
                {"name": "Alice", "availability_hours": 12},
                {"name": "Bob", "availability_hours": 12},
            ]
        },
    }
    form_path = tmp_path / "form.json"
    form_path.write_text(json.dumps(form_payload), encoding="utf-8")

    class FakeEngine:
        def generate_plan(self, form):
            return PlannerOutput(scope_check=ScopeCheck(is_feasible=True, report="ok"))

    monkeypatch.setattr(planner_main, "PlannerEngine", lambda: FakeEngine())

    exit_code = planner_main.run(["--form", str(form_path)])
    captured = capsys.readouterr()

    assert exit_code == 0
    output = json.loads(captured.out)
    assert output["scope_check"]["is_feasible"] is True
