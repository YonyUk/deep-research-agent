from .base import AppBaseSettings


class TextSplitterSettings(AppBaseSettings):
    text_splitter_chunk_size: int = 0
    text_splitter_chunk_overlap: int = 0


text_splitter_settings = TextSplitterSettings()
