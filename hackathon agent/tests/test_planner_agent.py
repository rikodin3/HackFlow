import sys

from langchain_core.runnables import RunnableLambda


def test_agent_run_fallback(monkeypatch):
    """Ensure PlannerAgent.run falls back to engine.chat when LangChain is unavailable."""
    from src.planner.agent import PlannerAgent
    from src.planner.models import PlannerChatResponse

    class FakeEngine:
        def chat(self, query: str, use_web_search: bool = True):
            return PlannerChatResponse(answer="fallback-response", used_web_search=False, sources=[])

    fake = FakeEngine()
    agent = PlannerAgent(engine=fake)

    # Make imports of langchain fail by inserting a sentinel into sys.modules
    monkeypatch.setitem(sys.modules, "langchain", None)

    out = agent.run("what's the rules?")
    assert "fallback-response" in out


def test_agent_run_runnable_path():
    """Ensure PlannerAgent can use a langchain_core runnable chain when an LLM is provided."""
    from src.planner.agent import PlannerAgent

    class FakeEngine:
        def _db_tool_get_rules(self, url: str):
            return None

        def chat(self, query: str, use_web_search: bool = True):
            raise AssertionError("fallback path should not be used")

    fake_llm = RunnableLambda(lambda prompt: "runnable-response")
    agent = PlannerAgent(engine=FakeEngine(), llm=fake_llm)

    out = agent.run("how should we plan the project?")
    assert out == "runnable-response"


def test_agent_keeps_active_form_and_skips_search_for_idea_followup(monkeypatch):
    from src.planner.agent import PlannerAgent
    from src.planner.models import PlannerForm, HackathonRules, IdeaInput, TeamInput, TeamMember

    class FakeEngine:
        def _db_tool_get_rules(self, url: str):
            return None

        def chat(self, query: str, use_web_search: bool = True):
            raise AssertionError("fallback path should not be used")

    captured = {"called": False}

    def fail_if_search(*args, **kwargs):
        captured["called"] = True
        raise AssertionError("web search should not be called for idea follow-ups")

    fake_llm = RunnableLambda(lambda prompt: str(prompt))
    agent = PlannerAgent(engine=FakeEngine(), llm=fake_llm)
    monkeypatch.setattr(agent, "_web_search", fail_if_search)

    form = PlannerForm(
        hackathon=HackathonRules(name="HackFlow", url="https://example.com"),
        idea=IdeaInput(
            name="MedAi",
            one_liner="Healthcare assistant for hackathons",
            core_features=["OCR", "symptom checker"],
            non_goals=["diagnosis"],
        ),
        team=TeamInput(members=[TeamMember(name="Alice", availability_hours=10)]),
    )

    agent.set_active_form(form)
    out = agent.run("Suggest some improvements in the idea")

    assert captured["called"] is False
    assert "MedAi" in out
    assert "Do not search externally" in out or "improve the current idea" in out.lower()


def test_agent_sets_active_form_from_run_input(monkeypatch):
    from src.planner.agent import PlannerAgent
    from src.planner.models import PlannerForm, HackathonRules, IdeaInput, TeamInput, TeamMember

    class FakeEngine:
        def _db_tool_get_rules(self, url: str):
            return None

        def chat(self, query: str, use_web_search: bool = True):
            raise AssertionError("fallback path should not be used")

    fake_llm = RunnableLambda(lambda prompt: str(prompt))
    agent = PlannerAgent(engine=FakeEngine(), llm=fake_llm)
    monkeypatch.setattr(agent, "_web_search", lambda *args, **kwargs: [])

    form = PlannerForm(
        hackathon=HackathonRules(name="HackFlow"),
        idea=IdeaInput(name="FitCheck", one_liner="Fitness habit tracker"),
        team=TeamInput(members=[TeamMember(name="Bob", availability_hours=8)]),
    )

    out = agent.run("Suggest some improvements in the idea", form=form.model_dump())

    assert agent.active_form is not None
    assert agent.active_form.idea.name == "FitCheck"
    assert "FitCheck" in out


def test_generate_plan_basic():
    """Basic smoke test for PlannerEngine.generate_plan."""
    from src.planner.engine import PlannerEngine
    from src.planner.models import (
        PlannerForm,
        HackathonRules,
        IdeaInput,
        TeamInput,
        TeamMember,
    )

    hack = HackathonRules(name="TestHack", url="https://example.com", rules_text="No paid APIs.", time_limit_hours=48, team_size_limit=4)
    idea = IdeaInput(name="DemoIdea")
    members = [TeamMember(name="Alice", availability_hours=24.0), TeamMember(name="Bob", availability_hours=24.0)]
    team = TeamInput(members=members)
    form = PlannerForm(hackathon=hack, idea=idea, team=team)

    engine = PlannerEngine()
    plan = engine.generate_plan(form)
    assert plan.scope_check is not None
    assert isinstance(plan.scope_check.is_feasible, bool)
