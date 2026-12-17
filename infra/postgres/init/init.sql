CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_cron;

CREATE TABLE IF NOT EXISTS documents (
    source_url    TEXT        PRIMARY KEY,
    content_hash  TEXT        NOT NULL,
    source_type   TEXT        NOT NULL,
    fetched_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ttl_hours     INTEGER     NOT NULL DEFAULT 24 CHECK(ttl_hours > 0),
    metadata      JSONB       NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS documents_chunks (
    id            BIGSERIAL   PRIMARY KEY,
    source_url    TEXT        NOT NULL REFERENCES documents(source_url) ON DELETE CASCADE,
    source_type   TEXT        NOT NULL,
    chunk_index   INTEGER     NOT NULL,
    content       TEXT        NOT NULL,
    embedding     vector(384) NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source_url, chunk_index)
);

CREATE TABLE IF NOT EXISTS users (
    id                      UUID    PRIMARY KEY,
    email                   TEXT    UNIQUE NOT NULL,
    encrypted_refresh_token TEXT    NULL
);

CREATE TABLE IF NOT EXISTS research_sessions (
    session_id              UUID        PRIMARY KEY,
    user_id                 UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_status          VARCHAR(50) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_chunks_source_type ON documents_chunks (source_type);
CREATE INDEX IF NOT EXISTS idx_chunks_source_url ON documents_chunks (source_url);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON documents_chunks USING hnsw (embedding vector_cosine_ops);

CREATE OR REPLACE FUNCTION sync_chunk_source_type()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.source_type IS DISTINCT FROM OLD.source_type THEN
        UPDATE documents_chunks
        SET source_type = NEW.source_type
        WHERE source_url = NEW.source_url;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_documents_source_type_sync ON documents;
CREATE TRIGGER trg_documents_source_type_sync
AFTER UPDATE OF source_type ON documents
FOR EACH ROW EXECUTE FUNCTION sync_chunk_source_type();

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM cron.job WHERE jobname = 'cleanup-expired-documents') THEN
        PERFORM cron.schedule(
            'cleanup-expired-documents',
            '*/15 * * * *',
            $cmd$
            DELETE FROM documents
            WHERE ttl_hours IS NOT NULL
              AND fetched_at + (ttl_hours * INTERVAL '1 hour') < NOW();
            $cmd$
        );
    END IF;
END
$$;