import asyncio
from typing import Sequence

from deep_research_agent.config.database import database_settings
from deep_research_agent.config.embeding import embedding_settings
from deep_research_agent.infrastructure.vectore_store.pgvector_store import PgVectorStore
from deep_research_agent.infrastructure.embedding.fastembed_local import LocalTextEmbedder
from deep_research_agent.application.dtos.document_chunk_record import DocumentChunkRecord
from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch

TEST_URLS = [
    "https://test.example/animals/cat",
    "https://test.example/animals/dog",
    "https://test.example/tech/quantum"
]

TEST_RECORDS_DATA = [
    (
        TEST_URLS[0], "animal",
        "El gato doméstico es un animal de compañía muy popular.",
        {"title": "Gatos domésticos", "author": "equipo-mascotas", "lang": "es"},
    ),
    (
        TEST_URLS[1], "animal",
        "Los perros son conocidos por ser leales y guardianes.",
        {"title": "Perros guardianes", "author": "equipo-mascotas", "lang": "es"},
    ),
    (
        TEST_URLS[2], "tech",
        "Los ordenadores cuánticos usan qubits para procesar datos.",
        {"title": "Computación cuántica", "author": "equipo-tech", "lang": "es"},
    ),
]

async def cleanup(vector_store:PgVectorStore) -> None:
    for url in TEST_URLS:
        await vector_store.delete_by_source_url(url)

def print_hits(hits:Sequence[DocumentChunkMatch]) -> None:
    for hit in hits:
        metadata = hit.metadata or {}
        print(
            f"  -> [{hit.score:.4f}] ({hit.source_type}) "
            f"{metadata.get('title','sin titulo')} - {hit.source_url}"
        )
        print(f"\t{hit.content}")

async def main():
    store = PgVectorStore(database_settings.postgres_dsn,database_settings.embedding_dim)
    
    print(f'Loading embedding model: {embedding_settings.embedding_model} ...')
    embedder = LocalTextEmbedder(embedding_settings.embedding_model)
    
    await cleanup(store)
    
    print('Generating embeddings ...')
    embeddings = await embedder.embed([t[2] for t in TEST_RECORDS_DATA])
    
    chunk_records = [
        DocumentChunkRecord(
            source_url=url,
            source_type=source_type,
            chunk_index=0,
            content=text,
            metadata=metadata,
            embedding=vector
        )
        for (url,source_type,text,metadata),vector in zip(TEST_RECORDS_DATA,embeddings)
    ]
    
    n = await store.insert_bulk(chunk_records)
    print(f'{n} chunks inserted with metadata')
    
    query = 'que mascota felina es buena'
    print(f'Global query: "{query}"')
    
    query_embedding = (await embedder.embed([query]))[0]
    
    hits = await store.nearest(query_embedding,max_results=2)
    print_hits(hits)

    print(f'Query filtered (source_type="tech"): "{query}"')
    hits = await store.nearest(query_embedding,max_results=2,source_type='tech')
    print_hits(hits)

    n2 = await store.insert_bulk(chunk_records)
    print(f"Reinsertion: {n2} chunks (upsert, without duplicated by UNIQUE)")

    await cleanup(store)
    await store.close()
    print('Database clean and connection closed')

if __name__ == '__main__':
    asyncio.run(main())