from __future__ import annotations

import json

from deep_research_agent.application.dtos.llm_request import LLMRequest

from ..context import ResearchContext
from ..state import NodeMetrics, ResearchState

_SUB_QUESTION_RANGE_PER_DEPTH: dict[str, tuple[int, int]] = {
    "shallow": (3, 5),
    "medium":  (6, 8),
    "deep":    (9, 11),
}

_MAX_WORDS_PER_SUBQUESTION = 30

_SYSTEM_PROMPT = f"""
You are an expert research planner. Break down the user's question into atomic, 
independent sub-questions that can be verified with evidence.

Rules:
- Cover DISTINCT angles (definitions, state of the art, comparisons, risks, specific cases). No overlaps.
- Each sub-question: MAXIMUM {_MAX_WORDS_PER_SUBQUESTION} words. No prefixes like "Sub-question 1:".

EXACT output format (no markdown, no quotation marks, no explanations,just json format):
{
"""
{
    "q1":"sub-question 1",
    "q2":"sub-question 2",
    ... 
}
"""    
}

If the output format doesn't matchs the EXACT format specified, the answer is considered invalid
"""

_USER_PROMT_TEMPLATE = (
    "Original question: {query}.\n"
    "Depth: {depth}.\n"
    "Generate between {min_n} and {max_n} sub-questions."
)

async def _invoke_planner(state:ResearchState,context:ResearchContext) -> dict:
    query = (state.get('query') or "").strip()

    if not query:
        raise ValueError('ResearchState.query is empty')

    depth = state.get('depth_level','medium')
    sub_questions_range = _SUB_QUESTION_RANGE_PER_DEPTH[depth]
    min_n,max_n = sub_questions_range[0],sub_questions_range[1]

    user_prompt = _USER_PROMT_TEMPLATE.format(
        query = query,
        depth=depth,
        min_n=min_n,
        max_n=max_n
    )

    response = await context.llm.invoke(
        LLMRequest(
            system_message=_SYSTEM_PROMPT,
            human_message=user_prompt
        )
    )

    if response.error is not None:
        return {
            'error':response.error.message,
            'retryable':response.error.retryable,
            'error_type':response.error.type
        }

    sub_questions = json.loads(response.content)
    usage_metadata = response.usage_metadata
    return {
        'sub_questions':sub_questions,
        'iteration':state.get('iteration',0) + 1,
        'node_metrics':usage_metadata
    }