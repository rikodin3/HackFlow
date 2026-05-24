"""Planner agent built with ``langchain_core`` runnables and a lightweight fallback.

The runnable path formats planner context and sends it through a chat model when
available. If no runnable-compatible model is available, the agent falls back to
``PlannerEngine.chat()``.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnablePassthrough

from src.planner.engine import PlannerEngine
from src.settings import Settings

logger = logging.getLogger(__name__)


class ToolUnavailableError(RuntimeError):
    pass


class PlannerAgent:
    """Planner wrapper that prefers a runnable chat chain when possible."""

    def __init__(self, engine: Optional[PlannerEngine] = None, llm: Optional[Any] = None):
        self.engine = engine or PlannerEngine()
        self.llm = llm or getattr(self.engine, "llm", None) or self._build_default_llm()
        self.chain = self._build_chain()

    def _build_default_llm(self) -> Optional[Any]:
        settings = Settings()
        if not settings.GROQ_API_KEY:
            return None

        try:
            from langchain_groq import ChatGroq

            return ChatGroq(
                model=settings.MODEL_LIGHTWEIGHT,
                temperature=0.0,
                api_key=settings.GROQ_API_KEY,
            )
        except Exception as exc:  # pragma: no cover - environment dependent
            logger.info("PlannerAgent default LLM unavailable: %s", exc)
            return None

    def _web_search(self, query: str, max_results: int = 3) -> List[Dict[str, str]]:
        try:
            from src.assistant.web_tools import WebSearchClient

            client = WebSearchClient()
            results = client.search(query, max_results=max_results)
            return [{"title": r.title, "url": r.url, "snippet": r.snippet} for r in results]
        except Exception as exc:
            logger.warning("web_search failed: %s", exc)
            return []

    def _collect_context(self, inputs: Dict[str, Any]) -> str:
        query = str(inputs.get("query", "")).strip()
        sections: List[str] = []

        # Include submitted planner form in context when provided.
        form_obj = inputs.get("form")
        if form_obj:
            try:
                # form may be a dict or a JSON string
                if isinstance(form_obj, str):
                    form_json = json.loads(form_obj)
                else:
                    form_json = form_obj
                sections.append("Submitted planner form:\n" + json.dumps(form_json, indent=2, default=str))
            except Exception:
                sections.append("Submitted planner form: <unserializable form object>")

        rules = self.engine._db_tool_get_rules(query)
        if rules:
            sections.append("Persisted rules:\n" + json.dumps(rules, indent=2, default=str))

        web_results = self._web_search(query, max_results=3)
        if web_results:
            web_lines = [f"- {item['title']} | {item['url']} | {item['snippet']}" for item in web_results]
            sections.append("Web search results:\n" + "\n".join(web_lines))

        return "\n\n".join(sections)

    def _build_chain(self):
        if self.llm is None:
            return None

        prompt = ChatPromptTemplate.from_template(
            """You are a hackathon planning assistant.
Use the provided context when it is relevant and answer clearly and concisely.

Query: {query}

Context:
{context}
"""
        )

        return (
            RunnablePassthrough.assign(context=RunnableLambda(self._collect_context))
            | prompt
            | self.llm
            | StrOutputParser()
        )

    def run(self, prompt: str, *, max_tokens: int = 512, form: Optional[Any] = None) -> str:
        """Run the agent on a prompt.

        Uses a ``langchain_core`` runnable chain when a chat model is available.
        Falls back to ``PlannerEngine.chat()`` when no runnable-compatible model is
        available or the chain errors.
        """
        try:
            if self.chain is None:
                raise ToolUnavailableError("No runnable-compatible planner model available")

            invoke_payload = {"query": prompt}
            if form is not None:
                # pass form through as raw dict or JSON string for _collect_context
                invoke_payload["form"] = form if not isinstance(form, str) else form
            result = self.chain.invoke(invoke_payload)
            return str(result)
        except Exception as exc:  # pragma: no cover - environment dependent
            logger.info("Planner runnable chain unavailable or errored: %s", exc)
            # If caller provided a serialized form on the prompt, try to preserve it
            # Fallback: include form summary in prompt when available
            fallback_prompt = prompt
            if form is not None:
                try:
                    form_json = form if not isinstance(form, str) else json.loads(form)
                    summary = json.dumps(form_json, indent=2, default=str)
                    fallback_prompt = f"Submitted planner form:\n{summary}\n\nUser query:\n{prompt}"
                except Exception:
                    fallback_prompt = f"Submitted planner form: <unserializable>\n\nUser query:\n{prompt}"

            # If a submitted form was provided, prefer deterministic plan generation
            if form is not None:
                try:
                    from src.planner.models import PlannerForm

                    if isinstance(form, str):
                        form_obj = PlannerForm.model_validate(json.loads(form))
                    elif isinstance(form, dict):
                        form_obj = PlannerForm.model_validate(form)
                    elif isinstance(form, PlannerForm):
                        form_obj = form
                    else:
                        form_obj = PlannerForm.model_validate(form)

                    plan = self.engine.generate_plan(form_obj)
                    # Return as JSON string for CLI consumption
                    return json.dumps(plan.model_dump(), indent=2, default=str)
                except Exception:
                    # Fall back to chat if plan generation fails
                    pass

            resp = self.engine.chat(fallback_prompt, use_web_search=True)
            if isinstance(resp, str):
                return resp
            return getattr(resp, "answer", str(resp))


__all__ = ["PlannerAgent", "ToolUnavailableError"]
