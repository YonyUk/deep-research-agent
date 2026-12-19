# Development main roadmap

> Legend
> - :lock: stable / contract frozen
> - :exclamation: :unlock: may change in future iterations
> - :construction: in progress

---

## Phase: Research graph building

### Steps

- [x] **State design**: :exclamation: :unlock: May change in the future.
- [x] **Checkpointer**: :lock:.
- [x] **Context**: :lock:.
- [ ] **Graph**:
    - [ ] **Nodes**:
        - [x] **Planner**: :lock:.
        - [ ] **Retriever**: :construction:
            - [x] **Data ingestion**.
            - [x] **Error mapping**: fail of fetch/search → `errors: list[RetrievalError]` sin romper el grafo.
            - [ ] **Content refinement**: :construction:
            - [ ] **Evidence handle normalization**: `source_type` → `str`, `retrieved_at` → ISO-8601, `title`/`language` from `metadata`.
            - [ ] **SubQuestion status**: `pending` → `retrieved` / `failed` (devolver la lista completa).
        - [ ] **Synthesizer**:
            - [ ] **Draft**.
            - [ ] **Cites**: `[E1]`, `[E2]`, ... and `syntheses` by subquestion + `draft`.
            - [ ] **Citation post-validation**.
        - [ ] **Critic**:
            - [ ] **Critique**: `critique_passed`, `critique_feedback`, `missing_branches`, `critique_rounds`.
            - [ ] **Unsupported claims**: `unsupported_claims: list[UnsupportedClaim]`.
        - [ ] **Reformulator**:
            - [ ] **Reformulation**: `reformulations: list[Reformulation]`.
            - [ ] **Same `id` of subquestion** (do not create news) to not break handles.
    - [ ] **Edges / Router**:
        - [ ] **Linear**: `START -> planner -> retriever -> synthesizer -> critic`.
        - [ ] **Conditional**: `critic → researcher | synthesizer | END`.
        - [ ] **Guardrails**: `critique_rounds >= max_rounds` ∨ `iteration >= max_iterations` ∨ `total_tokens >= max_tokens` → `END`.
    - [ ] **Graph-level**:
        - [ ] **Resume** with `thread_id`.
        - [ ] **Metrics aggregation**: `node_metrics`, `total_tokens`, `total_cost_usd` by node.
        - [ ] **Full-graph integration check**.

---

## Phase: Delivery & persistence

### Steps

- [ ] **Final report**:
    - [ ] **Markdown with enumerated cites** (`[E1]`, `[E2]`, …).
    - [ ] **`final_report` in `ResearchState`**.
- [ ] **Google Drive**:
    - [ ] **Upload best-effort** in `LangGraphResearchAgent.invoke` after the graph (read `final_report` from checkpoint).
    - [ ] **`google_drive_url` in state**.
    - [ ] **`UNAUTHORIZED`**: report is saved, `google_drive_url=""`, error is registered.
- [ ] **Session lifecycle**:
    - [ ] **Transitions**: `RUNNING -> DONE` / `FAILED`.
    - [ ] **`query` + `created_at` + `updated_at`** in `research_sessions` (for listing).
- [ ] **TTL end-to-end**:
    - [ ] **`ttl_hours` in `DocumentReplacement`** and `replace_document`.
    - [ ] **Check `pg_cron`**: expired -> `documents` + `documents_chunks` deletes by `ON DELETE CASCADE`.
- [ ] **Checkpoint pruning**:
    - [ ] **`adelete_thread` at session deleting**.
    - [ ] **Periodic job** of old sessions (`DONE`/`FAILED` > N days).

---

## Phase: API layer (FastAPI)

### Steps

- [ ] **Composition root**:
    - [ ] **`lifespan`**: shared pool, checkpointer, graph, agent; `ResearchContext` by execution.
- [ ] **Auth**:
    - [ ] **`get_current_user`** dependency (JWT).
- [ ] **Endpoints**:
    - [ ] **`POST /research`**: creates session, raise `agent.invoke` in `BackgroundTasks`, responds `202` + `session_id`.
    - [ ] **`GET /research/{session_id}`**: state + result, **owner check**.
    - [ ] **`GET /research`**: list by user (`list_by_user` in repo).
- [ ] **Errors**:
    - [ ] **Mapping** domain -> HTTP (`404` owner, `409` Google Drive not connected, `502` LLM).