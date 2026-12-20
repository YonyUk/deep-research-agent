from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict

from deep_research_agent.domain.entities.document import Document


class SubQuestion(TypedDict):
    """
    A subquetion
    """

    id: str
    text: str
    status: Literal["pending", "retrieved", "synthesized", "failed"]


class DocumentReference(TypedDict):
    """
    A reference to a document
    """

    source_url: str
    source_type: str
    title: str
    sub_question_id: str
    """The subquestion related with this document"""


class RetrievalError(TypedDict):
    sub_question_id: str
    message: str


class IngestionError(TypedDict):
    source_url: str
    message: str


class LLMResponseError(TypedDict):
    node: str
    error: str
    retryable: bool
    error_type: str


class NodeMetrics(TypedDict):
    latency_ms: float
    tokens_in: int
    tokens_out: int
    cost_usd: float


class Reformulation(TypedDict):
    round: int
    original_sub_question_id: str
    reformulated_query: str
    reason: str


class EvidenceHandle(TypedDict):
    handle: str
    """Unique and stable identifier. e.g., [E1] """
    verbatim_quote: str
    """Textual cite extracted from the document"""
    source_url: str
    source_type: str
    title: str
    retrieved_at: str
    sub_question_id: str
    chunk_index: int
    language: str


class UnsupportedClaim(TypedDict):
    claim_id: str
    claim_text: str
    status: Literal["GROUNDED", "CONTRADICTED"]
    reason: str
    cited_handle: str


class ResearchState(TypedDict, total=False):
    query: str
    depth_level: Literal["shallow", "medium", "deep"]
    sub_questions: list[SubQuestion]
    documents: Annotated[list[DocumentReference], operator.add]
    cache_hits: Annotated[list[str], operator.add]
    cache_misses: Annotated[list[str], operator.add]
    syntheses: Annotated[dict[str, str], operator.or_]
    related_urls: Annotated[dict[str,tuple[bool,int,str,str]],operator.or_]
    """
    every document have a list (processed,depth,url,snippet) of urls presents in the document
    
     - processed: if it was already processed
     - depth: the deep of the expanded search (for quotation)
     - url: the url
     - snippet: small description of the link
    """
    draft: str
    critique_passed: bool
    critique_feedback: str
    missing_branches: list[str]
    """IDs of sub-questions with insuficent coberture."""
    critique_rounds: int
    reformulations: Annotated[list[Reformulation], operator.add]
    final_report: str
    """Final markdown with enumerated cites."""
    google_drive_url: str
    evidence_pool: Annotated[list[EvidenceHandle], operator.add]

    # CONTROL FIELDS

    iteration: int
    max_rounds: int
    max_iterations: int
    max_tokens: int
    retrieval_errors: Annotated[list[RetrievalError], operator.add]
    ingestion_errors: Annotated[list[IngestionError], operator.add]
    llm_errors: Annotated[list[LLMResponseError], operator.add]
    node_metrics: Annotated[dict[str, NodeMetrics], operator.or_]
    total_tokens: Annotated[int, operator.add]
    total_cost_usd: Annotated[float, operator.add]


def make_evidence_handle(
    *,
    handle: str,
    verbatim_quote: str,
    sub_question_id: str,
    chunk_index: int,
    document: Document,
) -> EvidenceHandle:
    if not verbatim_quote.strip():
        raise ValueError(f"{handle}: verbatim_quote vacío")
    if not handle.startswith("E"):
        raise ValueError(f"{handle}: handle debe empezar por 'E'")
    return EvidenceHandle(
        handle=handle,
        verbatim_quote=verbatim_quote.strip(),
        source_url=document.source_url.value,
        source_type=document.source_type,
        title=document.title,
        retrieved_at=document.fetched_at,
        sub_question_id=sub_question_id,
        chunk_index=chunk_index,
        language=document.metadata.get("language") or "en",
    )


def build_initial_state(
    *,
    query: str,
    depth_level: Literal["shallow", "medium", "deep"],
    max_rounds: int = 2,
    max_iterations: int = 5,
    max_tokens: int = 8000,
) -> ResearchState:
    return {
        "query": query,
        "depth_level": depth_level,
        "sub_questions": [],
        "documents": [],
        "cache_hits": [],
        "cache_misses": [],
        "syntheses": {},
        "draft": "",
        "critique_passed": False,
        "critique_feedback": "",
        "missing_branches": [],
        "critique_rounds": 0,
        "reformulations": [],
        "final_report": "",
        "google_drive_url": "",
        "evidence_pool": [],
        "iteration": 0,
        "max_rounds": max_rounds,
        "max_iterations": max_iterations,
        "max_tokens": max_tokens,
        "retrieval_errors": [],
        "ingestion_errors": [],
        "node_metrics": {},
        "total_tokens": 0,
        "total_cost_usd": 0.0,
        "llm_errors": [],
        "related_urls":{}
    }
