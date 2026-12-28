from __future__ import annotations

import asyncio
import logging
from typing import Literal

from langgraph.runtime import Runtime
from langgraph.types import Overwrite

from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.application.dtos.llm_request import LLMRequest
from deep_research_agent.application.dtos.llm_response import LLMResponse
from deep_research_agent.application.ports.llm_model import LLMModel
from deep_research_agent.application.ports.text_embeder import TextEmbedder
from deep_research_agent.application.ports.vector_store import VectorStore
from deep_research_agent.domain.value_objects.source_type import SourceType

from ..context import ResearchContext
from ..state import (
    DocumentReference,
    EvidenceHandle,
    LLMResponseError,
    NodeMetrics,
    ResearchState,
    SubQuestion,
)

logger = logging.getLogger(__name__)

NODE_NAME = "Synthesizer"

_SYSTEM_PROMPT = """
You are a research synthesizer. Answer the user's question
using ONLY the provided numerated context.

Strict rules:
- Use in-line citations [n] immediately following each statement supported by the context.
- Do not invent citations or claims that are not present in the context.
- If the context does NOT answer the question, write exactly:
"Insufficient evidence in the retrieved sources to answer the question: {question}."
- Respond in the same language as the question.
- {length_instruction}
- Do not repeat the question as a title, and do not include greetings.
"""

_LENGTH_INSTRUCTION = {
    "shallow": "Be very brief: 2-3 paragraph.",
    "medium": "Be concise: 3-5 paragraph.",
    "deep": "Be thorough: 5-8 paragraph with no filler.",
}

_USER_PROMPT_TEMPLATE = """
Question: {question}

Context:
{context}
"""

_MAX_CHARS_PER_SOURCE = 2000


def _make_context(chunks: list[DocumentChunkMatch]) -> str:
    context = ""
    for index, chunk in enumerate(chunks):
        context += f"\n\n - [{index + 1}]"
        context += f"\n Title: {chunk.metadata.get('title', 'no-title')}"
        context += f"\n Source Url: {chunk.source_url}"
        context += f"\n Source Type: {chunk.source_type}"
        context += f"\n Retrieved At: {chunk.metadata.get('retrieved_at', '')}"
        context += f"\nContent: {chunk.content[:_MAX_CHARS_PER_SOURCE]} ..."

    return context


def _make_references(
    sub_question_id: str, evidences: list[EvidenceHandle]
) -> list[DocumentReference]:
    references: list[DocumentReference] = []
    docs_seen: list[str] = []
    for evidence in evidences:
        if not evidence["source_url"] in docs_seen:
            docs_seen.append(evidence["source_url"])
            references.append(
                DocumentReference(
                    source_url=evidence["source_url"],
                    source_type=evidence["source_type"],
                    title=evidence["title"],
                    sub_question_id=sub_question_id,
                )
            )
    return references


async def _synthesize_one(
    subquestion: SubQuestion,
    vectore_store: VectorStore,
    text_embedder: TextEmbedder,
    llm: LLMModel,
    depth_level: Literal["shallow", "medium", "deep"],
    max_results: int,
    source_type: SourceType | str | None = None,
    allowed_urls: list[str] | None = None,
    feedback: str | None = None,
    previous_answer: str | None = None,
) -> tuple[LLMResponse, list[EvidenceHandle]]:

    query = subquestion["text"]
    query_embedding = (await text_embedder.embed([query]))[0]

    chunks = await vectore_store.nearest(
        embedding=query_embedding,
        max_results=max_results * 3,
        source_type=source_type,
        source_urls=allowed_urls,
    )
    chunks = list(chunks)[:max_results]
    context = _make_context(chunks)
    human_message = _USER_PROMPT_TEMPLATE.format(question=query, context=context)
    if feedback:
        human_message += f"\n\n Feedback from previous answer:\n\t previous answer: {previous_answer}\n\t feedback: {feedback}"
    response = await llm.invoke(
        LLMRequest(
            system_message=_SYSTEM_PROMPT.format(
                length_instruction=_LENGTH_INSTRUCTION[depth_level], question=query
            ),
            human_message=human_message,
        )
    )
    if response.error:
        logger.error(
            response.error.message,
            extra={
                "error_type": response.error.type,
                "retryable": response.error.retryable,
            },
        )
        return response, []

    return response, [
        EvidenceHandle(
            handle=f"[{index + 1}]",
            verbatim_quote=chunk.content,
            source_url=chunk.source_url,
            source_type=chunk.source_type,
            title=chunk.metadata.get("title", "no-title"),
            retrieved_at=chunk.metadata.get("retrieved_at", ""),
            sub_question_id=subquestion["id"],
        )
        for index, chunk in enumerate(chunks)
    ]


async def run(state: ResearchState, runtime: Runtime[ResearchContext]) -> dict:
    logger.info(f"NODE {NODE_NAME} STARTED")

    context = runtime.context
    sub_questions_by_id = {sq["id"]: sq for sq in state.get("sub_questions", [])}
    references = state.get("references", {})
    llm_errors: list[LLMResponseError] = []
    depth_level = state.get("depth_level", "medium")
    rewrite_iterations = state.get("rewrite_iterations", {})
    retrieval_errors = state.get("retrieval_errors", [])

    targets = [
        sq
        for sq in sub_questions_by_id.values()
        if sq["status"] == "retrieved"
        and not list(
            filter(lambda err: err["sub_question_id"] == sq["id"], retrieval_errors)
        )
    ]

    new_syntheses: dict[str, str] = {}
    new_evidence_pool: dict[str, list[EvidenceHandle]] = {}

    tokens_in = 0
    tokens_out = 0
    total_latency = 0.0
    total_cost = 0.0

    max_evidence = context.settings.research_agent_max_results_per_subquestion

    if not targets:
        logger.warning("No subquestions with status retrived")
        return {"missed_branches": [sq["id"] for sq in sub_questions_by_id.values()]}

    if sum(rewrite_iterations.values()) > 0:
        critique_passed = state.get("critique_passed", {})
        max_rewrite_iterations = state.get("max_rewrite_iterations", 3)
        targets_iteration = [
            (sq, rewrite_iterations[sq["id"]])
            for sq in sub_questions_by_id.values()
            if not critique_passed.get(sq["id"], False)
            and sq["id"] in rewrite_iterations
            and rewrite_iterations[sq["id"]] < max_rewrite_iterations
        ]
        targets = [sq.copy() for sq, _ in targets_iteration]
        if not targets:
            logger.warning("No subquestions with status retrived")
            return {
                "missed_branches": [sq["id"] for sq in sub_questions_by_id.values()]
            }

        for sq, iteration in targets_iteration:
            rewrite_iterations[sq["id"]] = iteration + 1
        critique_feedback = state.get("critique_feedback", {})
        synteses = state.get("syntheses", {})
        syntheses_jobs = [
            _synthesize_one(
                subquestion=sq,
                vectore_store=context.vector_store,
                text_embedder=context.text_embedder,
                llm=context.llm,
                depth_level=depth_level,
                max_results=max_evidence,
                previous_answer=synteses[sq["id"]],
                feedback=critique_feedback[sq["id"]],
            )
            for sq in targets
        ]
    else:
        syntheses_jobs = [
            _synthesize_one(
                subquestion=sq,
                vectore_store=context.vector_store,
                text_embedder=context.text_embedder,
                llm=context.llm,
                depth_level=depth_level,
                max_results=max_evidence,
            )
            for sq in targets
        ]

    syntheses_responses = await asyncio.gather(*syntheses_jobs, return_exceptions=True)
    for sq, response in zip(targets, syntheses_responses):
        if isinstance(response, BaseException):
            logger.exception(f"SYNTHESIZER EXCEPTION: Unexpected exception {response}")
        else:
            resp, evidences = response
            references[sq["id"]] = _make_references(sq["id"], evidences)
            usage_metadata = resp.usage_metadata
            if not evidences:
                continue
            if resp.error:
                logger.error(
                    resp.error.message,
                    extra={
                        "retryable": resp.error.retryable,
                        "error_type": resp.error.type,
                    },
                )
                llm_errors.append(
                    LLMResponseError(
                        node=NODE_NAME,
                        error=resp.error.message,
                        retryable=resp.error.retryable,
                        error_type=resp.error.type,
                    )
                )

            tokens_out += usage_metadata.tokens_out
            tokens_in += usage_metadata.tokens_in
            total_cost += usage_metadata.cost_usd
            total_latency += usage_metadata.latency_ms

            content = resp.content.strip()
            if not content:
                logger.warning(f'No content for subquestion {sq["id"]}: "{sq["text"]}"')
                sub_questions_by_id[sq["id"]]["status"] = "failed"
                continue

            new_syntheses[sq["id"]] = resp.content
            sub_questions_by_id[sq["id"]]["status"] = "synthesized"
            new_evidence_pool[sq["id"]] = evidences

    return {
        "references": references,
        "syntheses": new_syntheses,
        "evidence_pool": new_evidence_pool,
        "syntheses_to_rewrite": Overwrite({}),
        "critique_passed": Overwrite({}),
        "critique_feedback": Overwrite({}),
        "rewrite_iterations": rewrite_iterations,
        "node_metrics": {
            NODE_NAME: NodeMetrics(
                latency_ms=total_latency,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=total_cost,
            )
        },
        "llm_errors": llm_errors,
        "sub_questions": list(sub_questions_by_id.values()),
    }
