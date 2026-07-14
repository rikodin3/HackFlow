"""LLM-powered Project Blueprint Generator (Module B).

Calls the heavyweight Groq model using the BLUEPRINT_ENGINE_PROMPT to perform
a feasibility assessment and generate a task dependency graph.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from src.modules.shared.schemas import (
    HackathonContext,
    ProjectIdeaInput,
    TeamProfileInput,
    ProjectBlueprint,
)
from src.modules.shared.prompts import BLUEPRINT_ENGINE_PROMPT
from src.modules.shared.llm_client import invoke_llm_json
from src.settings import Settings

logger = logging.getLogger(__name__)
settings = Settings()


def _clean_json_markdown(text: str) -> str:
    """Strip markdown code block tags or extract raw JSON from conversational wrapper."""
    cleaned = (text or "").strip()
    
    # 1. Search for code blocks anywhere in the text
    import re
    matches = re.findall(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if matches:
        return matches[0].strip()
        
    # 2. Extract JSON by searching for first '{' and last '}'
    first_brace = cleaned.find('{')
    last_brace = cleaned.rfind('}')
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        return cleaned[first_brace:last_brace+1].strip()
        
    return cleaned


def generate_via_llm(
    hackathon_context: HackathonContext,
    project_idea: ProjectIdeaInput,
    team_profile: TeamProfileInput,
) -> Optional[ProjectBlueprint]:
    """Call the Groq LLM to generate a ProjectBlueprint.

    Returns None if the LLM call fails, timeouts, or returns invalid JSON.
    """
    logger.info("Generating project blueprint via LLM for project: %s", project_idea.name)

    # Prepare inputs for the prompt
    payload = {
        "hackathon_context": hackathon_context.model_dump(),
        "project_idea": project_idea.model_dump(),
        "team_profile": team_profile.model_dump(),
    }
    user_message = json.dumps(payload, indent=2, default=str)

    models_to_try = [settings.MODEL_HEAVYWEIGHT, settings.MODEL_LIGHTWEIGHT]
    last_exc = None

    for model_name in models_to_try:
        try:
            logger.info("Attempting blueprint generation with model: %s", model_name)
            response_content = invoke_llm_json(
                model=model_name,
                system_prompt=BLUEPRINT_ENGINE_PROMPT,
                user_message=user_message,
                temperature=0.1,  # Low temperature for consistency/determinism
                max_tokens=4096,
            )

            cleaned_json = _clean_json_markdown(response_content)
            parsed_data = json.loads(cleaned_json)

            # Validate with Pydantic
            blueprint = ProjectBlueprint.model_validate(parsed_data)
            logger.info("Successfully generated blueprint via %s. Tasks generated: %d", model_name, len(blueprint.tasks))
            return blueprint

        except Exception as exc:
            logger.warning("LLM blueprint generation failed with model %s: %s", model_name, exc)
            last_exc = exc

    logger.warning("All LLM models failed for blueprint generation. Falling back to heuristics. Last error: %s", last_exc)
    return None
