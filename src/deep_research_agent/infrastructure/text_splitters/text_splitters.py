from __future__ import annotations

from collections.abc import Callable

from langchain_text_splitters import RecursiveCharacterTextSplitter

from deep_research_agent.application.ports.text_splitter import TextSplitter
from deep_research_agent.config.text_splitter import TextSplitterSettings

from .text_splitter_type import TextSplitterType


class LangChainRecursiveCharacterTextSplitter(TextSplitter):
    """
    `TeextSplitter` adapter that delegates in
    `langchain_text_splitters.RecursiveCharacterTextSplitter`.

    Divides by paragraph, phrases and words, (in that order), trying to don't cut a any word.
    `chunk_overlap` repites the final of a chunk at the begining of the next chunk to preserve
    context at the edges.
    """

    def __init__(
        self,
        *,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        length_function: Callable[[str], int] = len,
    ):
        if chunk_size <= 0:
            raise ValueError(f"chunk_size must be > 0, got {chunk_size}")
        if chunk_overlap < 0:
            raise ValueError(f"chunk_overlap must be >= 0, got {chunk_overlap}")
        if chunk_overlap >= chunk_size:
            raise ValueError(
                f"chunk_overlap ({chunk_overlap}) must be < chunk_size ({chunk_size})"
            )
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=length_function,
        )

    def split(self, text: str) -> list[str]:
        return self._splitter.split_text(text)


def get_text_splitter(
    splitter: TextSplitterType, settings: TextSplitterSettings
) -> TextSplitter:
    splitters = {
        TextSplitterType.LANGCHAIN_RECURSIVE_CHARACTER_TEXT_SPLITTER: lambda: (
            LangChainRecursiveCharacterTextSplitter(
                chunk_size=settings.text_splitter_chunk_size,
                chunk_overlap=settings.text_splitter_chunk_overlap,
            )
        )
    }
    factory = splitters.get(splitter)
    if factory is None:
        raise ValueError(f"Unsupported text splitter: {splitter!r}")
    return factory()
