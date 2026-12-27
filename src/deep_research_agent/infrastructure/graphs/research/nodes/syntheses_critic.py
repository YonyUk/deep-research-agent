from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Literal

from langgraph.runtime import Runtime

from deep_research_agent.application.dtos.llm_request import LLMRequest
from deep_research_agent.application.dtos.llm_response import LLMResponse
from deep_research_agent.application.ports.llm_model import LLMModel

from ..context import ResearchContext
from ..state import (
    EvidenceHandle,
    LLMResponseError,
    NodeMetrics,
    ResearchState,
)

logger = logging.getLogger(__name__)

NODE_NAME = "Syntheses critic"

_SYSTEM_PROMPT = """
You are a critic with years of experience reviewing responses on various topics, 
determining whether or not those responses fully address the question at hand, 
with the level of depth they claim to provide, based on the provided evidence.

Strict rules:
 - BE THOROUGH, in ACCORDANCE with the REQUIRED LEVEL OF DEPTH.
 - PROVIDE SPECIFIC FEEDBACK for each point raised, 
 EXPLAINING and JUSTIFYING why it is incorrect, and PROPOSING a MORE APPROPRIATE APPROACH.
 - DO NOT INCLUDE GREETINGS.

EXACT format output format (no markdown, no quotation marks, no explanations, just json format):
{
    "passed":(True if the answer is correct, False otherwise),
    "feedback":{
        "point1":"feedback 1",
        "point2":"feedback 2",
        ...
    }
}
 
If the output format doesn't matchs the EXACT format specified, the answer is considered invalid.
"""

_USER_PROMPT = """
Answer:
{answer}

Evidences:
{evidences}

Level of Depth:
{depth_level}
"""


def _parse_feedback(raw: str) -> dict:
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
        raise ValueError(f"Syntheses critic returned invalid JSON: {exc}") from exc

    if isinstance(data, dict):
        if not "passed" in data:
            raise ValueError(
                "Syntheses critic returned invalid JSON: 'passed' key not present in output"
            )
        if not "feedback" in data:
            raise ValueError(
                "Syntheses critic returned invalid JSON: 'feedback' key not present in output"
            )
        if not isinstance(data["feedback"], dict):
            raise TypeError(
                "Syntheses critic returned invalid JSON: 'feedback' field must be a dict'"
            )
        for k, v in data["feedback"].items():
            if not (isinstance(k, str) and isinstance(v, str)):
                raise TypeError(
                    "Syntheses critic returned invalid JSON: all keys and values from feedback must be strings"
                )
        return data
    raise ValueError(
        "Syntheses critic returned invalid JSON: expected a dict from llm response"
    )


def _make_evidences(evidences: list[EvidenceHandle]) -> str:
    evidences_lines: list[str] = []
    for evidence in evidences:
        evidences_lines.append(
            f" - {evidence['handle']}:"
            f"      Url: {evidence['source_url']}"
            f"      Extracted from: {evidence['source_type']}"
            f"      Title: {evidence['title']}"
            f"      Fragment: {evidence['verbatim_quote']}"
        )
    return "\n\n".join(evidences_lines)


async def _critic_one(
    answer: str, 
    evidences: list[EvidenceHandle],
    depth_level:Literal['shallow','medium','deep'], 
    llm: LLMModel
) -> LLMResponse:
    message = _USER_PROMPT.format(
        answer=answer, 
        evidences=_make_evidences(evidences),
        depth_level=depth_level
    )
    request = LLMRequest(system_message=_SYSTEM_PROMPT, human_message=message)

    return await llm.invoke(request)


async def run(state: ResearchState, runtime: Runtime[ResearchContext]) -> ResearchState:
    logger.info(f"NODE {NODE_NAME} STARTED")

    sub_questions = state.get("sub_questions", [])
    sub_questions = [sq for sq in sub_questions if sq["status"] == "synthesized"]
    answers = state.get("syntheses", {})
    critique_passed: dict[str, bool] = {}
    critique_feedback: dict[str, str] = {}
    llm_errors: list[LLMResponseError] = []
    evidences = state.get("evidence_pool", {})
    total_latency = 0.0
    tokens_in = 0
    tokens_out = 0
    total_cost_usd = 0.0
    if not sub_questions:
        logger.error("No sub-questions provided")
        return {}
    critic_jobs = [
        _critic_one(
            answers[sq["id"]], 
            evidences[sq["id"]],
            state.get('depth_level','medium'), 
            runtime.context.llm
        )
        for sq in sub_questions
        if sq["status"] == "synthesized"
    ]

    responses = await asyncio.gather(*critic_jobs, return_exceptions=True)

    for sq, response in zip(sub_questions, responses):
        if not isinstance(response, LLMResponse):
            logger.error(
                f"SYNTHESES CRITIC: Error getting critic for answer to {sq['id']} sub-question"
            )
            llm_errors.append(
                LLMResponseError(
                    node=NODE_NAME,
                    error="Error getting critic for answer to {sq['id']} sub-question",
                    retryable=False,
                    error_type="unknown",
                )
            )
        else:
            total_cost_usd += response.usage_metadata.cost_usd
            tokens_in += response.usage_metadata.tokens_in
            tokens_out += response.usage_metadata.tokens_out
            total_latency += response.usage_metadata.latency_ms

            if response.error:
                logger.error(
                    f"SYNTHESES CRITIC: Error getting critic for answer to {sq['id']} sub-question",
                    extra={
                        "error_message": response.error,
                        "error_type": response.error.type,
                        "retryable": response.error.retryable,
                    },
                )
                llm_errors.append(
                    LLMResponseError(
                        node=NODE_NAME,
                        error=response.error.message,
                        retryable=response.error.retryable,
                        error_type=response.error.type,
                    )
                )
            else:
                feedback = _parse_feedback(response.content)
                passed = feedback["passed"]
                points: dict = feedback.get("feedback", {})
                if passed:
                    critique_passed[sq["id"]] = True
                else:
                    critique_passed[sq["id"]] = False
                    critique_feedback[sq["id"]] = "\n\n".join(points.values())

    return {
        "critique_feedback": critique_feedback,
        "critique_passed": critique_passed,
        "llm_errors": llm_errors,
        "node_metrics": {
            NODE_NAME: NodeMetrics(
                latency_ms=total_latency,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=total_cost_usd,
            )
        },
    }
