from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

@dataclass(frozen=True)
class ScrapedDocument:
    """
    represents the result of a scraping
    """

    # title of the document
    title:str

    # source type of the document
    source_type:Literal['reddit','twitter','web','youtube']

    # url of the source
    source_url:str

    snippet:str

    description:str

    content:str