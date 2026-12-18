from __future__ import annotations

import asyncio
import time

from deep_research_agent.application.dtos.llm_request import LLMRequest
from deep_research_agent.application.dtos.llm_response import LLMResponse
from deep_research_agent.application.dtos.llm_response_error_type import (
    LLMResponseErrorType,
)
from deep_research_agent.config.llm import llm_settings
from deep_research_agent.infrastructure.llms.llm_type import LLMType
from deep_research_agent.infrastructure.llms.llms import get_llm


def print_response(label: str, response: LLMResponse) -> None:
    error = response.error
    error_str = f"{error.type.value} (retryable={error.retryable})" if error else "None"
    preview = response.content[:120].replace("\n", " ")
    suffix = "…" if len(response.content) > 120 else ""
    print(f"  [{label}]")
    print(f"    content:    {preview!r}{suffix}")
    print(f"    latency_ms: {response.usage_metadata.latency_ms:.1f}")
    print(
        f"    tokens:     in={response.usage_metadata.tokens_in} "
        f"out={response.usage_metadata.tokens_out} "
        f"cost=${response.usage_metadata.cost_usd:.4f}"
    )
    print(f"    error:      {error_str}")


async def main() -> None:
    print(f"Building LLM (model={llm_settings.llm_model!r}, url={llm_settings.llm_url}) ...")
    llm = get_llm(llm_settings, LLMType.CUSTOM_KAGGLE_HOSTED)

    request = LLMRequest(
        system_message="You are a concise assistant. Answer in one short sentence.",
        human_message="What is the capital of France?",
    )

    try:
        print("\nCase 1: basic invoke")
        response = await llm.invoke(request)
        print_response("case 1", response)

        assert response.error is None, f"unexpected error: {response.error}"
        assert len(response.content.strip()) > 0, "empty content"
        assert response.usage_metadata.latency_ms > 0, "latency not measured"
        assert response.usage_metadata.latency_ms < 120_000, (
            f"latency_ms={response.usage_metadata.latency_ms:.0f} — "
            f"tunnel sleept or Kaggle reloading?"
        )
        assert response.usage_metadata.tokens_in > 0, (
            "tokens_in=0 — stream_usage is not getting to the client"
            "(review that the backend in Kaggle sends the event of usage)"
        )
        assert response.usage_metadata.tokens_out > 0, (
            "tokens_out=0 — stream_usage is not getting to the client"
        )
        print("\nCase 2: error path (unreachable URL)")
        bad_settings = llm_settings.model_copy(update={
            "llm_url": "http://127.0.0.1:1",
            "llm_max_retries": 0,
            "llm_timeout_seconds": 10.0,
        })
        bad_llm = get_llm(bad_settings, LLMType.CUSTOM_KAGGLE_HOSTED)
        try:
            t_start = time.perf_counter()
            response = await bad_llm.invoke(request)
            wall_ms = (time.perf_counter() - t_start) * 1000.0
            print_response("case 2", response)
            print(f"    wall_clock_ms: {wall_ms:.1f}")

            assert response.error is not None, "expected an error, got success"
            assert response.error.type == LLMResponseErrorType.API_CONNECTION, (
                f"expected API_CONNECTION, got {response.error.type}"
            )
            assert response.error.retryable is True, (
                "API_CONNECTION must be retryable"
            )
            assert response.usage_metadata.latency_ms < 60_000, (
                f"latency_ms={response.usage_metadata.latency_ms:.0f} — "
            )
            assert abs(response.usage_metadata.latency_ms - wall_ms) < 5_000, (
                f"latency_ms={response.usage_metadata.latency_ms:.0f} "
                f"!= wall_clock={wall_ms:.0f} — unexpected mismatch"
            )
        finally:
            await bad_llm.close()

        print("\nCase 3: trunking forced (max_tokens=5)")
        trunc_settings = llm_settings.model_copy(update={
            "llm_max_tokens": 5,
            "llm_max_retries": 0,
        })
        trunc_llm = get_llm(trunc_settings, LLMType.CUSTOM_KAGGLE_HOSTED)
        try:
            response = await trunc_llm.invoke(LLMRequest(
                system_message="You are a helpful assistant.",
                human_message="Write a 500-word essay about the ocean.",
            ))
            print_response("case 3", response)
            if response.error and response.error.type == LLMResponseErrorType.TRUNCATED:
                print("  ✅ trunking detected successfully")
            else:
                print(
                    "  ⚠️  trunking not triggered"
                )
        finally:
            await trunc_llm.close()

        print("\n✅ Checks completes")
    finally:
        await llm.close()
        print("LLM closed")


if __name__ == "__main__":
    asyncio.run(main())