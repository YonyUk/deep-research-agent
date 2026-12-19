from __future__ import annotations

from dataclasses import dataclass

from .llm_response_error_type import LLMResponseErrorType


@dataclass(frozen=True)
class LLMResponseError:
    type: LLMResponseErrorType
    message: str
    retryable: bool = False


@dataclass(frozen=True)
class LLMResponseUsageMetadata:
    latency_ms: float
    tokens_in: int
    tokens_out: int
    cost_usd: float


@dataclass(frozen=True)
class LLMResponse:
    content: str
    usage_metadata: LLMResponseUsageMetadata
    error: LLMResponseError | None = None
