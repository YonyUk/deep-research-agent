from __future__ import annotations

import json
import logging
import re
from typing import Literal

from langgraph.runtime import Runtime

from deep_research_agent.application.dtos.llm_request import LLMRequest

from ..context import ResearchContext
from ..state import (
    EvidenceHandle,
    LLMResponseError,
    NodeMetrics,
    ResearchState,
    SubQuestion,
)

NODE_NAME = "Syntheses critic router"

_SYSTEM_PROMPT = """
You are a writer and editor with extensive experience working on reports and manuscripts, 
covering a wide range of topics. Your greatest strength lies in your ability to determine 
whether the information gathered on a given subject is sufficient to produce a report, 
or whether it is worth refining the existing material, based on specific feedback, 
to enhance its overall quality.

Strict rules:
 - IGNORE the suggested criticisms if they DO NOT ALIGN with the REQUESTED LEVEL OF DEPTH.
 - DO NOT INCLUDE GREETINGS.

EXACT output format (no markdown, no quotation marks, no explanations, just json format):

{
    "ready": bool,
    "rewrite": dict[str,str] (Optional)
    "expand_research": list[str] (Optional)
}

FIELDS DESCRIPTIONS (Strict rules):
 - ready: true only if the report can already be prepared, false otherwise.
 - rewrite: A dict with the IDs of the sub-questions whose answers need to be rewritten 
 according to the corresponding criticism received, with its corresponding feedback.
 - expand_research: A list with the subquestions ids that even when the answers to the questions 
align with the information obtained, this is still not enough to answer the overall question, 
so further research is required. Prioritize questions that did not yield any answers, 
and only if necessary, include questions that need to be rephrased, even though they 
already have a valid answer.

If the output format doesn't matchs the EXACT format specified, the answer is considered invalid.
"""

_USER_PROMPT = """
Main question:
{question}

Subquestions:
{subquestions}

Answers:
{answers}

Level of depth:
{depth_level}
"""

logger = logging.getLogger(__name__)


def _parse_llm_response(raw: str) -> dict:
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
        return data
    raise ValueError("Planner JSON must be an object")


def _make_subquestions(sub_questions: list[SubQuestion]) -> str:
    lines = []
    for sq in sub_questions:
        lines.append(f" - {sq['id']}: {sq['text']}")
    return "\n".join(lines)


def _make_single_answer(
    subquestion_id: str,
    answer: str,
    evidences: list[EvidenceHandle],
    feedback: str | None = None,
) -> str:
    text = f" - R {subquestion_id}:\n \t{answer}"
    evidence_lines = []
    for evidence in evidences:
        evidence_lines.append(
            f" \t - {evidence['handle']}: ({evidence['source_url']},{evidence['source_type']},{evidence['title']}) {evidence['verbatim_quote']}"
        )
    text = f"{text}\n\n - Local evidences:\n{'\n'.join(evidence_lines)}"
    if feedback:
        text += f"\n\n - Feedback:\n \t{feedback}"
    return text


def _make_answers(
    syntheses: dict[str, str],
    evidences: dict[str, list[EvidenceHandle]],
    critique_feedback: dict[str, str],
) -> str:
    answers = []
    for k, v in syntheses.items():
        sq_evidences = evidences.get(k, [])
        answers.append(
            _make_single_answer(k, v, sq_evidences, critique_feedback.get(k))
        )
    return "\n\n\n\n".join(answers)


async def run(state: ResearchState, runtime: Runtime[ResearchContext]) -> ResearchState:
    logger.info(f"NODE {NODE_NAME} STARTED")
    syntheses = state.get("syntheses", {})
    evidences = state.get("evidence_pool", {})
    sub_questions = state.get("sub_questions", [])
    critique_feedback = state.get("critique_feedback", {})
    critique_passed = state.get("critique_passed", {})
    if not syntheses:
        logger.error("SYNTHESES CRITIC ROUTER Error: No syntheses provided")
        return {}

    human_message = _USER_PROMPT.format(
        question=state.get("query"),
        answers=_make_answers(
            syntheses,
            evidences,
            {
                sq: critique_feedback[sq]
                for sq in critique_passed
                if not critique_passed[sq]
            },
        ),
        subquestions=_make_subquestions(sub_questions),
        depth_level=state.get("depth_level", "medium"),
    )

    response = await runtime.context.llm.invoke(
        LLMRequest(system_message=_SYSTEM_PROMPT, human_message=human_message)
    )

    if response.error:
        logger.error(
            f"SYNTHESES CRITIC ROUTER Error: {response.error.message}",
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

    llm_response = _parse_llm_response(response.content)
    usage_metadata = response.usage_metadata

    if llm_response.get("ready", False):
        return {"syntheses_ready": True}
    else:
        rewrite_iterations = {}
        rewrite = llm_response.get("rewrite", {})
        for sq in sub_questions:
            if sq["id"] in rewrite:
                sq["status"] = "retrieved"
                critique_feedback[sq["id"]] = rewrite[sq["id"]]
                critique_passed[sq["id"]] = False
                rewrite_iterations[sq["id"]] = 1
        return {
            "syntheses_ready": False,
            "critique_feedback": critique_feedback,
            "critique_passed": critique_passed,
            "sub_questions": sub_questions,
            "rewrite_iterations": rewrite_iterations,
            "syntheses_to_rewrite": llm_response.get("rewrite", []),
            "sub_questions_to_reformulate": llm_response.get("expand_research", []),
            "node_metrics": {
                NODE_NAME: NodeMetrics(
                    latency_ms=usage_metadata.latency_ms,
                    tokens_in=usage_metadata.tokens_in,
                    tokens_out=usage_metadata.tokens_out,
                    cost_usd=usage_metadata.cost_usd,
                )
            },
        }


def route_after_syntheses_critic_router(
    state: ResearchState,
) -> Literal["ready", "rewrite", "reformulate", "ended"]:
    if state.get("syntheses_ready", False):
        return "ready"
    if state.get("syntheses_to_rewrite", []):
        return "rewrite"
    if state.get("sub_questions_to_reformulate", []):
        return "reformulate"
    return "ended"
