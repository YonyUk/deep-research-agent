from __future__ import annotations

from deep_research_agent.application.dtos.llm_request import LLMRequest
from deep_research_agent.application.dtos.llm_response import LLMResponse, LLMResponseError, LLMResponseUsageMetadata
from deep_research_agent.application.ports.llm_model import LLMModel


class FakeLLM(LLMModel):
    def __init__(
        self,
        *,
        content: str = "",
        error: LLMResponseError | None = None,
        raises: Exception | None = None,
        tokens_in: int = 100,
        tokens_out: int = 50,
        latency_ms: float = 12.5,
        cost_usd: float = 0.001,
    ) -> None:
        self._content = content
        self._error = error
        self._raises = raises
        self._tokens_in = tokens_in
        self._tokens_out = tokens_out
        self._latency_ms = latency_ms
        self._cost_usd = cost_usd
        self.calls: list[LLMRequest] = []

    async def invoke(self, request: LLMRequest) -> LLMResponse:
        self.calls.append(request)
        if self._raises is not None:
            raise self._raises
        usage = LLMResponseUsageMetadata(
            latency_ms=self._latency_ms,
            tokens_in=self._tokens_in,
            tokens_out=self._tokens_out,
            cost_usd=self._cost_usd,
        )
        return LLMResponse(content=self._content, usage_metadata=usage, error=self._error)

    async def close(self) -> None:
        return None