# Notebook LLM — Project Workflow

Personal NotebookLM-style RAG app. Sources: PDF, DOCX, PPTX. Cloud: GCP. Python 3.12, FastAPI, `uv`.

## 1. Phases and milestones

| Phase | Goal | Exit criteria |
|---|---|---|
| 0. Foundation | Repo, tooling, CI, architecture rules | CI green on empty skeleton; layer rules enforced |
| 1. Core RAG (local) | Ingest PDF, chunk, embed, retrieve, answer with citations via CLI | Golden set recall@8 >= 0.85, citations valid |
| 2. Eval harness | Repeatable quality measurement | Eval runs in CI nightly; baseline stored |
| 3. Docs/Slides | DOCX, PPTX parsing | Same eval passes on mixed corpus |
| 4. Cloud backend | API, GCS, Pub/Sub worker, Cloud SQL, Terraform | Upload -> ready -> chat works in dev project |
| 5. Auth + isolation | Firebase Auth, per-user/notebook scoping | Cross-tenant test suite passes |
| 6. Frontend | Sources / chat / viewer panes, citation jump | E2E: upload, ask, click citation opens page |
| 7. Hardening | Observability, quotas, retries, cost controls | Runbook written; load test passes |
| 8. Extras | Summaries, study guide, audio overview, quizzes | Per-feature, after core stable |

Rule: no phase starts until previous exit criteria met.

## 2. Daily development loop

```
pick issue -> branch -> write failing test -> implement -> make check -> PR -> CI -> review -> squash merge -> deploy dev
```

1. Issue has: goal, acceptance criteria, layer(s) touched.
2. Branch from `main`: `feat/<short>`, `fix/<short>`, `chore/<short>`.
3. Test first for domain/application code (fakes for ports).
4. `make check` locally = ruff + mypy --strict + import-linter + pytest.
5. Small PR (< ~400 lines). Conventional Commit title.
6. Squash merge. Trunk-based, no long-lived branches.

## 3. Git and branching

- `main` always deployable. Protected: CI required, no direct push.
- Conventional Commits: `feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`, `ci:`.
- Tag releases `vX.Y.Z` (semver) from `main`.
- Pre-commit: ruff, mypy, gitleaks, end-of-file/trailing-whitespace.

## 4. CI/CD pipeline

```
PR:      lint -> types -> import-linter -> unit -> integration (testcontainers) -> security scan -> build image
main:    above -> push image -> terraform plan -> deploy dev (auto)
release: tag -> deploy prod (manual approval) -> smoke test -> rollback on fail
nightly: RAG eval suite -> compare vs baseline -> alert on regression
```

Gates (block merge):
- ruff clean, mypy strict clean
- import-linter: domain imports nothing; application imports domain+ports only
- coverage >= 90% on `domain` + `application`
- bandit, pip-audit, Trivy, gitleaks clean

## 5. Environments

| Env | Purpose | Deploy |
|---|---|---|
| local | docker-compose: Postgres+pgvector, GCS emulator, fake LLM | `make up` |
| dev | GCP project, shared, auto-deploy from `main` | CI |
| prod | GCP project, isolated, approval gate | tag |

Config: env vars only (pydantic-settings). Secrets in Secret Manager. Never commit `.env`.

## 6. Request flows

**Ingest**
```
client -> API: request signed URL
client -> GCS: upload file
GCS event -> Pub/Sub -> worker
worker: parse -> chunk -> embed -> write chunks -> source.status=ready
failure: retry w/ backoff -> DLQ -> source.status=failed
```

**Ask**
```
client -> API: question (JWT)
API: scope by user+notebook -> rewrite query -> embed
retrieve: vector top-30 + full-text top-30 -> RRF -> rerank top-8
LLM: answer from context only, cite [n], stream SSE
API: validate citations -> return answer + (source, page, chunk) refs
```

## 7. Definition of Done (per PR)

- [ ] Acceptance criteria met
- [ ] Tests added (unit at minimum)
- [ ] `make check` passes
- [ ] Layer rules respected
- [ ] New external call has timeout, retry, log, metric
- [ ] ADR added if architecture changed
- [ ] Docs/README updated if behavior changed

## 8. Decision records

`docs/adr/NNNN-title.md`: Context, Decision, Consequences. Required for: DB choice, LLM/embedding model, chunking strategy, auth approach, queue choice.

## 9. Quality loop for RAG

1. Maintain `evals/golden.jsonl` (30-50 Q/A with expected source+page).
2. Metrics: recall@k, MRR, faithfulness, citation correctness, latency, cost per query.
3. Any change to chunking, embedding, prompt, or retrieval must show eval delta in PR description.
4. Regression > 3% on any metric blocks merge.

## 10. Operations

- Logs: structured JSON, request id on every line.
- Traces: OpenTelemetry; LLM traces in Langfuse.
- Metrics: ingest latency, retrieval latency, tokens, error rate, queue depth, DLQ size.
- Alerts: DLQ > 0, error rate > 2%, p95 chat latency > 8s, daily cost > budget.
- Runbook in `docs/runbook.md`: stuck ingest, LLM outage, DB restore.

## 11. Immediate next actions (Phase 0)

1. `uv init`, pyproject with ruff/mypy/pytest/import-linter configs.
2. Create layer folders and `ports/` protocols.
3. Makefile: `check`, `test`, `up`, `down`, `eval`.
4. pre-commit config.
5. GitHub Actions CI (PR pipeline).
6. docker-compose with Postgres+pgvector.
7. ADR 0001: hexagonal architecture; ADR 0002: GCP + pgvector.
