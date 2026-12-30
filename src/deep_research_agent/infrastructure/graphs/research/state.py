from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict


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
    """Unique and stable identifier. e.g., [1] """
    verbatim_quote: str
    """Textual cite extracted from the document"""
    source_url: str
    source_type: str
    title: str
    retrieved_at: str
    sub_question_id: str


class UnsupportedClaim(TypedDict):
    claim_id: str
    claim_text: str
    status: Literal["GROUNDED", "CONTRADICTED"]
    reason: str
    cited_handle: str


class RelatedUrl(TypedDict):
    processed: bool
    depth: int
    url: str
    subquestion_id: str


class ResearchState(TypedDict, total=False):
    query: str
    depth_level: Literal["shallow", "medium", "deep"]
    sub_questions: list[SubQuestion]
    references: Annotated[dict[str, list[DocumentReference]], operator.or_]
    cache_hits: Annotated[list[str], operator.add]
    cache_misses: Annotated[list[str], operator.add]
    syntheses: Annotated[dict[str, str], operator.or_]
    related_urls: list[RelatedUrl]
    critique_passed: Annotated[dict[str, bool], operator.or_]
    critique_feedback: Annotated[dict[str, str], operator.or_]
    missed_branches: list[str]
    """IDs of sub-questions with insuficent coberture."""
    critique_rounds: int
    reformulations: Annotated[list[Reformulation], operator.add]
    final_report: str
    """Final markdown with enumerated cites."""
    google_drive_url: str
    evidence_pool: Annotated[dict[str, list[EvidenceHandle]], operator.or_]
    syntheses_to_rewrite: list[str]
    sub_questions_to_reformulate: list[str]
    syntheses_ready: bool

    # CONTROL FIELDS

    rewrite_iterations: Annotated[dict[str, int], operator.or_]
    reformulate_iterations: Annotated[dict[str, int], operator.or_]
    max_reformulate_iterations: int
    reformulate: bool
    max_rewrite_iterations: int
    max_rounds: int
    max_iterations: int
    max_tokens: int
    retrieval_errors: Annotated[list[RetrievalError], operator.add]
    ingestion_errors: Annotated[list[IngestionError], operator.add]
    llm_errors: Annotated[list[LLMResponseError], operator.add]
    node_metrics: Annotated[dict[str, NodeMetrics], operator.or_]
    total_tokens: Annotated[int, operator.add]
    total_cost_usd: Annotated[float, operator.add]


def build_initial_state(
    *,
    query: str,
    depth_level: Literal["shallow", "medium", "deep"],
    max_rewrite_iterations: int,
    max_reformulate_iterations: int,
    max_rounds: int = 2,
    max_iterations: int = 5,
    max_tokens: int = 8000,
) -> ResearchState:
    return {
        "query": query,
        "depth_level": depth_level,
        "sub_questions": [],
        "references": {},
        "cache_hits": [],
        "cache_misses": [],
        "syntheses": {},
        "critique_passed": {},
        "critique_feedback": {},
        "missed_branches": [],
        "critique_rounds": 0,
        "reformulations": [],
        "final_report": "",
        "google_drive_url": "",
        "evidence_pool": {},
        "rewrite_iterations": {},
        "reformulate_iterations": {},
        "max_rewrite_iterations": max_rewrite_iterations,
        "max_reformulate_iterations": max_reformulate_iterations,
        "reformulate": False,
        "max_rounds": max_rounds,
        "max_iterations": max_iterations,
        "max_tokens": max_tokens,
        "retrieval_errors": [],
        "ingestion_errors": [],
        "node_metrics": {},
        "total_tokens": 0,
        "total_cost_usd": 0.0,
        "llm_errors": [],
        "related_urls": [],
    }
