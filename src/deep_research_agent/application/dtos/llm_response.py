from __future__ import annotations

from dataclasses import dataclass

@dataclass(frozen=True)
class LLMResponseMetadata:
    latency_ms:float
    tokens_in:int
    tokens_out:int
    cost_usd:float

@dataclass(frozen=True)
class LLMResponse:
    content:str
    metadata:LLMResponseMetadata