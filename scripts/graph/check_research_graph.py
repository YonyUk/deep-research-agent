from __future__ import annotations

import asyncio
import json
import sys

from deep_research_agent.config.encryption import encryption_settings

from .parts.part1_graph_with_fake_llm import part1_graph_with_fake_llm
from .parts.part2_agent_with_postgres import part2_agent_with_postgres

VALID_SUBQUESTIONS = json.dumps({
    "q1": "¿Qué es la computación cuántica?",
    "q2": "¿Cuáles son sus aplicaciones actuales de la computacion cuantica?",
    "q3": "¿Qué riesgos implica para la criptografía la computacion cuantica?",
})

TEST_QUERY = "¿Impacto de la computación cuántica en la criptografía?"

async def main() -> None:
    try:
        await part1_graph_with_fake_llm(
            TEST_QUERY,
            VALID_SUBQUESTIONS,
            'shallow'
        )
        await part2_agent_with_postgres(TEST_QUERY,VALID_SUBQUESTIONS,encryption_settings)
    except AssertionError as exc:
        print(f"\n❌ FALLO: {exc}")
        sys.exit(1)
    except Exception as exc:
        print(f"\n❌ UNEXPECTED ERROR: {exc}")
        raise
    print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    asyncio.run(main())