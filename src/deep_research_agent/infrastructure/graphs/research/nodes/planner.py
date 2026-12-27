from __future__ import annotations

import json
import logging
import re

from langgraph.runtime import Runtime

from deep_research_agent.application.dtos.llm_request import LLMRequest

from ..context import ResearchContext
from ..state import LLMResponseError, NodeMetrics, ResearchState, SubQuestion

logger = logging.getLogger(__name__)

NODE_NAME = "Planner"

_SUB_QUESTION_RANGE_PER_DEPTH: dict[str, tuple[int, int]] = {
    "shallow": (3, 5),
    "medium": (6, 8),
    "deep": (9, 11),
}

_MAX_WORDS_PER_SUBQUESTION = 30

_SYSTEM_PROMPT = f"""
You are an expert research planner. Break down the user's question into atomic, 
independent sub-questions that can be verified with evidence.

Rules:
- Cover DISTINCT angles (definitions, state of the art, comparisons, risks, specific cases). No overlaps.
- Each sub-question: MAXIMUM {_MAX_WORDS_PER_SUBQUESTION} words. No prefixes like "Sub-question 1:".
- Each sub-question must keep the minimum context to stay related to the original question.

EXACT output format (no markdown, no quotation marks, no explanations,just json format):
{{
    "q1":"sub-question 1",
    "q2":"sub-question 2",
    ... 
}}

If the output format doesn't matchs the EXACT format specified, the answer is considered invalid
"""

_USER_PROMT_TEMPLATE = (
    "Original question: {query}.\n"
    "Depth: {depth}.\n"
    "Generate between {min_n} and {max_n} sub-questions."
)


def _parse_sub_questions(raw: str) -> list[SubQuestion]:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Planner returned invalid JSON: {exc}") from exc
    if isinstance(data, dict):
        return [
            SubQuestion(id=f"q{i + 1}", status="pending", text=v)
            for i, v in enumerate(data.values())
            if str(v).strip()
        ]
    raise ValueError("Planner JSON must be an object")


async def run(state: ResearchState, runtime: Runtime[ResearchContext]) -> dict:
    logger.info(f'NODE {NODE_NAME} STARTED')
    query = (state.get("query") or "").strip()

    if not query:
        raise ValueError("ResearchState.query is empty")

    depth = state.get("depth_level", "medium")
    min_n, max_n = _SUB_QUESTION_RANGE_PER_DEPTH.get(
        depth, _SUB_QUESTION_RANGE_PER_DEPTH["medium"]
    )

    user_prompt = _USER_PROMT_TEMPLATE.format(
        query=query, depth=depth, min_n=min_n, max_n=max_n
    )

    response = await runtime.context.llm.invoke(
        LLMRequest(system_message=_SYSTEM_PROMPT, human_message=user_prompt)
    )

    if response.error is not None:
        logger.error(
            f"LLM error: {response.error.message}",
            extra={
                "error_type": response.error.type,
                "retryable": response.error.retryable,
            },
        )
        return {
            "llm_errors": [
                LLMResponseError(
                    node=NODE_NAME,
                    error=response.error.message,
                    retryable=response.error.retryable,
                    error_type=response.error.type,
                )
            ]
        }

    try:
        sub_questions = _parse_sub_questions(response.content)
    except ValueError as exc:
        return {
            "llm_errors": [
                LLMResponseError(
                    node=NODE_NAME,
                    error=str(exc),
                    retryable=True,
                    error_type="INVALID_JSON",
                )
            ]
        }
    usage_metadata = response.usage_metadata
    return {
        "sub_questions": sub_questions,
        "iteration": state.get("iteration", 0) + 1,
        "node_metrics": {
            NODE_NAME: NodeMetrics(
                latency_ms=usage_metadata.latency_ms,
                tokens_in=usage_metadata.tokens_in,
                tokens_out=usage_metadata.tokens_out,
                cost_usd=usage_metadata.cost_usd,
            )
        },
        "total_tokens": usage_metadata.tokens_in + usage_metadata.tokens_out,
        "total_cost_usd": usage_metadata.cost_usd,
    }
