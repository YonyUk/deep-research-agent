# Deep Research Agent

> An autonomous research agent built with LangGraph and PostgreSQL/pgvector.

[![Python](https://img.shields.io/badge/Python-3.13%2B-blue)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.3.3-green)](https://github.com/langchain-ai/langgraph)
[![Status](https://img.shields.io/badge/Status-Early%20development-orange)](#project-status)

---

## Description

Deep Research Agent is a research agent that breaks down open-ended questions, performs searches and web scraping from external sources, stores and vectorizes documents in PostgreSQL (using `pgvector`), and synthesizes evidence-based answers via an agent graph orchestrated by LangGraph. The project follows a "Clean Architecture" pattern, with distinct domain, application, and infrastructure layers.

Current version: `0.1.0`. The research graph is currently under active development.

---

## Features

- **Orchestration with LangGraph**: An agent graph for the research workflow, featuring persistent context and checkpoints stored in PostgreSQL.
- **RAG via PostgreSQL + pgvector**: Storage for documents and chunks using 384-dimensional vector embeddings, indexed with HNSW for cosine similarity search.
- **Caching with Redis**: Document caching and Redis connectivity verification.
- **Scraping and External Sources**: Integration with Apify (for web scraping and YouTube videos) and Google Drive for cloud storage.
- **Local Embeddings with FastEmbed**: Generation of embeddings without external API dependencies, with persistent on-disk caching.
- **Credential Encryption**: `MultiFernetEncryptionService` for securing user refresh tokens.
- **Research Session Persistence**: A `ResearchSession` entity managed via a dedicated PostgreSQL repository. - **CLI and verification scripts**: `deep-research-agent` entry point, along with scripts to check connectivity and component-level functionality. ---

## Architecture

Clean Architecture with the following layers within `src/deep_research_agent/`:

```
src/deep_research_agent/
├── application/          # Use cases, DTOs, ports, and services
│   ├── dtos/
│   ├── ports/
│   └── services/
│       └── ingestion/      # Document ingestion service
├── config/                 # Application configuration
│   ├── apify.py            # Apify configuration
│   ├── base.py             # Base configuration
|   ├── cache.py            # Cache configuration
│   ├── database.py         # PostgreSQL configuration
│   ├── embeding.py         # Embeddings configuration
│   ├── encryption.py       # Encryption configuration
│   ├── google_drive.py     # Google Drive configuration
│   ├── ingestor.py         # Ingestor configuration
|   ├── llm.py              # LLM configuration
|   ├── redis.py            # Redis configuration
|   ├── research_agent.py   # Research agent workflow configuration
│   └── text_splitter.py    # TextSplitter configuration
├── domain/                 # Entities, repositories, and value objects
│   ├── entities/           # Domain entities (ResearchSession, etc.)
│   ├── repositories/       # Repository interfaces
│   └── value_objects/      # Value objects
└── infrastructure/         # Concrete implementations
    ├── agents/             # Research agents (research_agent.py)
    ├── cloud_store/        # Google Drive storage
    ├── data_retriever/     # Web data retriever implementation
    ├── document_cache/     # Document cache using Redis
    ├── embedding/          # Embeddings implementation using FastEmbed
    ├── encryption/         # MultiFernet encryption service
    ├── graphs/             # Research graph (LangGraph)
    ├── llms/               # LLM integration (LangChain OpenAI)
    ├── persistence/        # PostgreSQL repositories
    ├── scraping/           # Scrapers for differents source of data
    ├── text_splitters/     # Adapters for TextSplitter
    ├── vector_store/       # Adapters for VectorStore
    └── exceptions.py       # Common exceptions for the infrastructure layer
```

---

## Technology Stack

| Component | Technology | Version |
| :---: | :---: | :---: |
| Language | Python | ≥ 3.13 |
| Agent orchestration | LangGraph | ≥ 1.3.3 |
| Vector database | PostgreSQL + pgvector | pg16 (Docker image) |
| Cache | Redis | 7-alpine |
| Embeddings | FastEmbed | ≥ 0.9.1 |
| LLM | LangChain OpenAI | ≥ 1.8.9 |
| Scraping | Apify | ≥ 4.3.0 |
| Google APIs | google-api-python-client | ≥ 2.204.1 |
| Checkpoint persistence | langgraph-checkpoint-postgres | ≥ 3.3.0 |
| PostgreSQL driver | psycopg + psycopg-pool | ≥ 3.3.10 / ≥ 3.3.4 |
| Configuration | pydantic-settings | ≥ 2.16.4 |
| Environment variables | python-dotenv | ≥ 1.2.4 |
| Testing | pytest | ≥ 9.2.0 |
| Package manager | uv | Build system `uv_build` |
| Containers | Docker / Docker Compose | — |

---

## Requirements

- Python 3.13+ (or the included Docker image)
- Docker and Docker Compose (recommended for the full stack)
- uv (Python package and environment manager)
- Credentials for Apify, Google Cloud, and OpenAI (or a provider compatible with LangChain OpenAI)

---

## Installation and execution

### Using Docker Compose

The `docker-compose.yml` file spins up PostgreSQL (with pgvector), Redis, and the application. Data is persisted in the `pgdata` and `red` volumes. `isdata`, and the schema is automatically initialized from `infra/postgres/init.sql`.

```bash
git clone https://github.com/YonyUk/deep-research-agent.git
cd deep-research-agent

cp .env.example .env
# edit .env with your credentials and configuration

docker compose up --build
```

### Locally using `uv`

```bash
git clone https://github.com/YonyUk/deep-research-agent.git
cd deep-research-agent

uv sync
# edit .env

uv run deep-research-agent
```

The entry point `deep-research-agent` is defined in `pyproject.toml` and points to `deep_research_agent:main`.

---

## Configuration

Configuration is handled using `pydantic-settings` and `python-dotenv`. The variables defined are:

```ini
APIFY_API_TOKEN=your-apify-token
APIFY_USER_ID=your-apify-user-id
REDDIT_APIFY_ACTOR_ID=TwqHBuZZPHJxiQrTU
TWITTER_APIFY_ACTOR_ID=CJdippxWmn9uRfooo
GOOGLE_NEWS_APIFY_ACTOR_ID=eWUEW5YpCaCBAa0Zs
GOOGLE_SEARCH_APIFY_ACTOR_ID=YNcgn7yiLc72ayYeB
YOUTUBE_TRANSCRIPT_APIFY_ACTOR_ID=vKlQCAJRI72MdyK1u
YOUTUBE_SEARCH_APIFY_ACTOR_ID=sHBJeNWwtXcIZaqaL
LINKEDIN_APIFY_ACTOR_ID=RE0MriXnFhR3IgVnJ
WEB_FETCHER_APIFY_ACTOR_ID=a6Sqhlnt4touIHTub
EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
HF_TOKEN=your-token
POSTGRES_DSN=postgresql://dra:dra@localhost:5432/dra
DOCUMENT_MIN_CONTENT_LENGTH=50
TEXT_SPLITTER_CHUNK_SIZE=1000
TEXT_SPLITTER_CHUNK_OVERLAP=200
LLM_URL=your-llm-url # currently using a self-hosted llm on kaggle for testing
LLM_API_KEY=your-api-key
LLM_MODEL=DeepSeek-V4-Pro-Qwen3.5-9B-UNCENSORED-heretic.Q8_0
GOOGLE_DRIVE_API_CREDENTIALS_FILE=google_drive_api_credentials.json # the file with your  google drive credentials from google cloud
GOOGLE_DRIVE_API_SCOPES=["https://www.googleapis.com/auth/drive.file"]
GOOGLE_DRIVE_OUTPUT_PARENTS=["1kYG5Q-B5hWGYHer_MCFyTHq7mLdL4U_G"] # change this by yours
TEST_GOOGLE_DRIVE_REFRESH_TOKEN=your-test-token
SECRET_KEYS=[] # generate yours with felnet
```

---

## Verification Scripts

The `scripts/` directory contains utilities to check the connectivity and functionality of each component:

- `scripts/cache/` — Redis
- `scripts/cloud_store/` — Google Drive (`check_google_drive_store.py`)
- `scripts/embedding/` — Embeddings
- `scripts/encryption/` — Encryption
- `scripts/graph/` — Research graph
- `scripts/ingestion/` — Document ingestion
- `scripts/llms/` — LLMs (`check_custom_kaggle_hosted_llm.py`)
- `scripts/repositories/` — PostgreSQL repositories
- `scripts/scraping/` — Scrapers (`check_google_search_scraper.py`)

---

## Project Status

- ✅ Infrastructure: PostgreSQL + pgvector and Redis.
- ✅ Embedding, encryption, caching, and cloud storage services.
- ✅ Domain entities and research session repositories.
- 🔄 In progress: Research graph using LangGraph (`infrastructure/graphs/research/`) and research agent (`infrastructure/agents/research_agent.py`).
- ⏳ Pending: User interface, REST API, usage documentation, and comprehensive testing.

Project in early development; the API is subject to change without notice.