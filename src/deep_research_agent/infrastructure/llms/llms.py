from __future__ import annotations

import logging
import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)
from pydantic import SecretStr

from deep_research_agent.application.dtos.llm_request import LLMRequest
from deep_research_agent.application.dtos.llm_response import (
    LLMResponse,
    LLMResponseError,
    LLMResponseUsageMetadata,
)
from deep_research_agent.application.dtos.llm_response_error_type import (
    LLMResponseErrorType,
)
from deep_research_agent.application.ports.llm_model import LLMModel
from deep_research_agent.config.llm import LLMSettings

from .llm_type import LLMType

logger = logging.getLogger(__name__)

class CustomKaggleHostedLLM(LLMModel):

    def __init__(self,settings:LLMSettings) -> None:
        
        if not settings.llm_url.startswith(('https://','http://')):
            raise ValueError(f'Invalid url provided: "{settings.llm_url}"')
        
        if settings.llm_max_tokens <= 0:
            raise ValueError('llm_max_tokens must greater than zero')

        self._model_name = settings.llm_model
        self._llm = ChatOpenAI(
            base_url=settings.llm_url,
            api_key=SecretStr(settings.llm_api_key),
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_completion_tokens=settings.llm_max_tokens,
            streaming=True,
            stream_usage=True,
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries
        )

    def _finish_reason(self,response:AIMessage) -> str | None:
        metadata = response.response_metadata
        finish = metadata.get('finish_reason')
        if finish is None:
            finish = metadata.get('stop_reason')
        return finish

    def _get_usage_metadata(self,latency:float,response:AIMessage) -> LLMResponseUsageMetadata:
        usage_metadata = response.usage_metadata or {} # type: ignore[var-annotated]
        return LLMResponseUsageMetadata(
            latency_ms=latency,
            tokens_in=usage_metadata.get('input_tokens',0),
            tokens_out=usage_metadata.get('output_tokens',0),
            cost_usd=0.0
        )

    def _get_error_from_finish_reason(self,reason:str | None) -> LLMResponseError | None:
        if reason is None:
            return None
        if reason == 'length':
            return LLMResponseError(
                type=LLMResponseErrorType.TRUNCATED,
                message="Output truncated (finish_reason=length), consider raising LLM_MAX_TOKENS."
            )
        if reason == 'content_filter':
            return LLMResponseError(
                type=LLMResponseErrorType.CONTENT_FILTER,
                message="LLM output blocked by content filter."
            )
        if reason == 'tool_calls':
            return LLMResponseError(
                type=LLMResponseErrorType.TOOL_CALLS,
                message="LLM requested tool calls; this adapter does not execute tools."
            )
        return None

    def _error(self,t0:float,error_type:LLMResponseErrorType,message:str,retryable:bool) -> LLMResponse:
        latency = (time.perf_counter() - t0) * 1000.0
        return LLMResponse(
            content='',
            error=LLMResponseError(
                type=error_type,
                message=message,
                retryable=retryable
            ),
            usage_metadata=LLMResponseUsageMetadata(
                latency_ms=latency,
                tokens_in=0,
                tokens_out=0,
                cost_usd=0.0
            )
        )

    def _extract_text(self,content:str | list[str | dict[Any,Any]]) -> str:
        if isinstance(content,str):
            return content
        parts:list[str] = []
        for block in content:
            if isinstance(block,str):
                parts.append(block)
            elif isinstance(block,dict) and block.get('type') == 'text':
                parts.append(block.get('text',''))
        return ''.join(parts)

    async def close(self) -> None:
        await self._llm.root_async_client.close()

    async def invoke(self, request: LLMRequest) -> LLMResponse:

        t0 = time.perf_counter()
        try:
            llm_response = await self._llm.ainvoke([
                SystemMessage(request.system_message),
                HumanMessage(request.human_message)
            ])

            latency_ms = (time.perf_counter() - t0) * 1000.0

            raw_content = llm_response.content
            text = self._extract_text(raw_content)
            finish = self._finish_reason(llm_response)
            usage_metadata = self._get_usage_metadata(latency_ms,llm_response)
            error = self._get_error_from_finish_reason(finish)

            return LLMResponse(
                content=text,
                usage_metadata=usage_metadata,
                error=error
            )
        except APITimeoutError as ex:
            return self._error(t0,LLMResponseErrorType.TIMEOUT,str(ex),True)
        except RateLimitError as ex:
            return self._error(t0,LLMResponseErrorType.RATE_LIMIT,str(ex),True)
        except AuthenticationError as ex:
            return self._error(t0,LLMResponseErrorType.AUTHENTICATION,str(ex),False)
        except BadRequestError as ex:
            return self._error(t0,LLMResponseErrorType.BAD_REQUEST,str(ex),False)
        except APIConnectionError as ex:
            return self._error(t0,LLMResponseErrorType.API_CONNECTION,str(ex),True)
        except Exception as ex:
            logger.exception(
                "llm invoke failed unexpectly",
                extra={'model':self._model_name}
            )
            return self._error(t0,LLMResponseErrorType.UNKNOWN,str(ex),False)

def get_llm(settings:LLMSettings,llm_type:LLMType) -> LLMModel:
    llms = {
        LLMType.CUSTOM_KAGGLE_HOSTED:lambda :CustomKaggleHostedLLM(settings)
    }
    factory = llms.get(llm_type)
    if factory is None:
        raise ValueError(f"Unsupported llm type: {llm_type!r}")
    return factory()