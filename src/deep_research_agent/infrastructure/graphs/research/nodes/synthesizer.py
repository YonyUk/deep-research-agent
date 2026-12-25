from __future__ import annotations

import logging

from langgraph.runtime import Runtime

from ..state import ResearchState
from ..context import ResearchContext

logger = logging.getLogger(__name__)

async def run(state:ResearchState,runtime:Runtime[ResearchContext]) -> ResearchState:
    