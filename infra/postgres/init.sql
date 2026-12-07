CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id            BIGSERIAL PRIMARY KEY,
    source_url    TEXT        NOT NULL,
    source_type   TEXT        NOT NULL,
    chunk_index   INTEGER     NOT NULL,
    content       TEXT        NOT NULL,
    embedding     vector(384) NOT NULL,
    metadata      JSONB       NOT NULL DEFAULT '{}'::jsonb,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source_url, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_documents_source_type ON documents (source_type);
CREATE INDEX IF NOT EXISTS idx_documents_source_url  ON documents (source_url);
CREATE INDEX IF NOT EXISTS idx_documents_metadata    ON documents USING GIN (metadata);
CREATE INDEX IF NOT EXISTS idx_documents_embedding   ON documents
    USING hnsw (embedding vector_cosine_ops);