import json
import pytest
from src.planner.models import HackathonRules, IdeaInput, TeamInput, TeamMember
from src.planner.engine import PlannerEngine
from src.planner.rules import RulesResolver

class MockLLM:
    def __init__(self, responses: dict):
        self.responses = responses
        self.call_count = 0

    def invoke(self, prompt: str):
        # Very simple mock matching
        self.call_count += 1
        for k, v in self.responses.items():
            if k in prompt:
                return type("MockResponse", (object,), {"content": v})
        return type("MockResponse", (object,), {"content": "{}"})

    def __call__(self, prompt: str):
        return self.invoke(prompt).content

def test_rules_resolver():
    mock_json = '''{
        "brief": "AI for good",
        "time_limit_hours": 24,
        "team_size_limit": 3,
        "allowed_tools": ["Python"]
    }'''
    llm = MockLLM({"You are a hackathon rules analyzer": mock_json})
    resolver = RulesResolver(llm)
    rules = resolver.resolve("Some raw text about hackathon")
    
    assert rules.time_limit_hours == 24
    assert rules.team_size_limit == 3
    assert rules.allowed_tools == ["Python"]
    assert rules.brief == "AI for good"

def test_planner_engine():
    mock_plan_json = '''{
        "scope_check": {
            "is_feasible": true,
            "time_required_hours": 15,
            "time_available_hours": 20,
            "rule_violations": [],
            "report": "Looks good."
        },
        "tasks": [
            {"id": "t1", "name": "DB Setup", "description": "Set up Postgres", "estimated_hours": 2, "is_mvp": true}
        ],
        "dependencies": [],
        "assignments": [
            {"task_id": "t1", "member_name": "Alice"}
        ],
        "timeline": [
            {"time_offset_hours": 0, "event_description": "Kickoff"}
        ],
        "schedule": [
            {"member_name": "Alice", "tasks_timeline": ["DB Setup"]}
        ],
        "risks": [
            {"name": "Time", "description": "Not enough time", "mitigation": "Cut features"}
        ],
        "idea_updates": {
            "proposed_changes": ["Simplify UI"]
        }
    }'''
    
    llm = MockLLM({"You are a hackathon project planner": mock_plan_json})
    engine = PlannerEngine(llm)
    
    rules = HackathonRules(brief="Test", time_limit_hours=48, team_size_limit=4, allowed_tools=[])
    idea = IdeaInput(name="TestIdea", description="TestDesc", features=[])
    team = TeamInput(members=[TeamMember(name="Alice", skills=["DB"], available_hours=20)])
    
    plan = engine.generate_plan(rules, idea, team)
    
    assert plan.scope_check.is_feasible is True
    assert len(plan.tasks) == 1
    assert plan.tasks[0].id == "t1"
    assert len(plan.assignments) == 1
    assert plan.assignments[0].member_name == "Alice"
    assert len(plan.timeline) == 1
    assert len(plan.schedule) == 1
    assert plan.schedule[0].tasks_timeline[0] == "DB Setup"

def test_chat_with_web_search():
    llm = MockLLM({
        "Available tools:": "Thought: I should search the web.\nAction: web_search\nAction Input: React frontend framework",
        "Observation:": "Final: You can use React.",
        "You are a hackathon planner assistant.": "You can use React."
    })
    engine = PlannerEngine(llm)
    
    # Mocking web search to avoid real network call in tests
    engine.web_client.search = lambda q, max_results: []
    
    response = engine.chat("What frontend framework should I use?")
    assert "React" in response


def test_chat_react_loop_uses_web_search_tool():
    class ToolAwareMockLLM:
        def __init__(self):
            self.calls = []

        def invoke(self, prompt: str):
            self.calls.append(prompt)
            if "Available tools:" in prompt and "Observation:" not in prompt:
                return type(
                    "MockResponse",
                    (object,),
                    {
                        "content": "Thought: I need current info.\nAction: web_search\nAction Input: best frontend framework for hackathons"
                    },
                )
            if "Observation:" in prompt:
                return type("MockResponse", (object,), {"content": "Final: Use React."})
            return type("MockResponse", (object,), {"content": "Final: Use React."})

    llm = ToolAwareMockLLM()
    engine = PlannerEngine(llm)

    web_calls = []
    engine.web_client.search = lambda q, max_results: web_calls.append((q, max_results)) or []

    response = engine.chat("What frontend framework should I use?")

    assert response == "Use React."
    assert web_calls == [("best frontend framework for hackathons", 3)]
