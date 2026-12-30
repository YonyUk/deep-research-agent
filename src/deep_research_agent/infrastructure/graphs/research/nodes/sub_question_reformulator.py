from __future__ import annotations

import json
import logging
import re

from langgraph.runtime import Runtime

from deep_research_agent.application.dtos.llm_request import LLMRequest

from ..context import ResearchContext
from ..state import LLMResponseError, NodeMetrics, ResearchState, SubQuestion

NODE_NAME = "Sub question reformulator"

_SYSTEM_PROMPT = """
You are an expert researcher with a deep understanding of how search engines work to locate 
information on a given topic. Your primary skill lies in reformulating queries to generate a 
larger number of search results, while preserving the core intent of the original query that 
failed to yield sufficient results.

Strict Rules:
 - KEEP the core intent of the original query.
 - DO NOT INCLUDE GREETINGS

EXACT format output (no markdown, no quotation marks, no explanations, just json format):

{
    "sub_question_id":"reformulation",
    ...
}

If the output format doesn't matchs the EXACT format specified, the answer is considered invalid.
"""

_USER_PROMPT = """
Main question:
{query}

Sub questions to reformulate:
{sub_questions}
"""

logger = logging.getLogger(__name__)


def _parse_reformulation(raw: str) -> dict:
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
        raise ValueError(
            f"Sub question reformulator returned invalid JSON: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise TypeError(
            "Sub question reformulator returned invalid JSON: expected a dict from llm response"
        )

    return data


def _make_sub_questions(sub_questions: list[SubQuestion]) -> str:
    lines = []
    for sq in sub_questions:
        lines.append(f"{sq['id']}: {sq['text']}")
    return "\n".join(lines)


async def run(state: ResearchState, runtime: Runtime[ResearchContext]) -> ResearchState:

    sub_questions = state.get("sub_questions", [])
    query = state.get("query", "")
    reformulate_iterations = state.get("reformulate_iterations", {})
    if not sub_questions:
        logger.error("SUB QUESTION REFORMULATOR Error: no sub-questions provided")

    sub_questions_id_to_reformulate = state.get("sub_questions_to_reformulate", [])
    if not sub_questions_id_to_reformulate:
        logger.error(
            "SUB QUESTION REFORMULATOR Error: no sub-questions to reformulate provided"
        )

    sub_questions_to_reformulate = [
        sq for sq in sub_questions if sq["id"] in sub_questions_id_to_reformulate
    ]
    human_message = _USER_PROMPT.format(
        query=query, sub_questions=_make_sub_questions(sub_questions_to_reformulate)
    )

    response = await runtime.context.llm.invoke(
        LLMRequest(human_message=human_message, system_message=_SYSTEM_PROMPT)
    )

    if response.error:
        logger.error(
            f"SUB QUESTION REFORMULATOR Error: {response.error.message}",
            extra={
                "retryable": response.error.retryable,
                "error_type": response.error.type,
            },
        )
        return {
            "reformulate_iterations": {
                sq_id: reformulate_iterations.get(sq_id, 0) + 1
                for sq_id in sub_questions_id_to_reformulate
            },
            "llm_errors": [
                LLMResponseError(
                    node=NODE_NAME,
                    error=response.error.message,
                    retryable=response.error.retryable,
                    error_type=response.error.type,
                )
            ],
        }

    new_sub_questions = _parse_reformulation(response.content)
    usage_data = response.usage_metadata
    for sq in sub_questions:
        if sq["id"] in new_sub_questions:
            sq["text"] = new_sub_questions[sq["id"]]
            sq["status"] = "pending"

    return {
        "reformulate_iterations": {
            sq_id: reformulate_iterations.get(sq_id, 0) + 1
            for sq_id in sub_questions_id_to_reformulate
        },
        "reformulate": False,
        "sub_questions_to_reformulate": [],
        "node_metrics": {
            NODE_NAME: NodeMetrics(
                latency_ms=usage_data.latency_ms,
                tokens_in=usage_data.tokens_in,
                tokens_out=usage_data.tokens_out,
                cost_usd=usage_data.cost_usd,
            )
        },
    }
