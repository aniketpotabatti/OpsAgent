# OpsAgent implementation notes

Updated: 28 November 2026. plan.md remains the product-intent source. production_roadmap.md defines the production work and release gates.

## Implemented application path

1. The Next.js page obtains the saved board through a same-origin backend proxy and places the snapshot in CopilotKit agent state.
2. Engineer actions invoke the registered opsagent through CopilotKit's v2 runtime and AG-UI HttpAgent. Credentials and the Python endpoint URL stay on the server.
3. The FastAPI endpoint validates the command. It ignores client incident snapshots as a source of truth.
4. The application service checks the board revision and applies an explicit ingest, update, or chat operation.
5. Alert ingestion runs the canonical LangGraph analysis pipeline with bounded per-batch concurrency. Each alert gets classification, catalog matching, suggested actions, conditional critical escalation, and a summary.
6. The service merges new results without overwriting existing engineer updates. SQLite commits the board with a compare-and-swap revision.
7. The AG-UI stream emits the saved state and a factual command result. React re-renders the board, checklist, notes, activity, and chat.

Initial load and explicit refresh read the server snapshot. Automatic multi-user event fanout remains future work.

## Domain and behavior

- Validated alerts have title, description, source, optional source event ID, severity, labels, numeric value, and timestamp.
- Incident statuses are open, acknowledged, in_progress, and resolved. Escalation is a separate flag rather than an incompatible status value.
- Incidents retain triage mode, warnings, matched runbook, completed step indices, notes, a current summary, and a timestamped timeline.
- Event identity uses source plus supplied event ID, or a deterministic hash of the alert when no ID exists. Repeated delivery does not reset existing incidents.
- Catalog matching uses category/severity and actual tag evidence. Unknown alerts can remain unmatched.
- LLM outputs use Pydantic schemas; missing credentials, provider failures, and malformed responses fall back to deterministic behavior. Errors expose exception categories rather than raw provider error text.
- Explicit chat commands mutate application records. Optional LLM answers are read-only and receive the recorded incident context.
- Critical escalation is a graph branch and an application flag. No external notification or infrastructure action is claimed.
- SQLite persistence is for completed board state. Graph checkpoints, durable queues, per-user thread history, and an execution approval system are not implemented.

## Source ownership

- agent/ops_agent.py: the analysis graph; no database writes inside graph nodes.
- agent/models.py: input and structured-output validation.
- agent/service.py: incident lifecycle commands.
- agent/store.py: persistent snapshots and concurrency protection.
- tools/triage_classification.py and tools/runbook_matching.py: deterministic baseline and versioned catalog lookup.
- api.py: REST and SSE boundaries.
- src/lib/types.ts: matching frontend incident/board types.
- src/app/api/copilotkit/[[...slug]]/route.ts: runtime routing.
- src/app/page.tsx: board state and command submission.
- scripts/dev.mjs: cross-process local startup and teardown.
- scripts/test-integration.mjs: isolated application transport verification.
- tests/: workflow, catalog, persistence, command, and HTTP regression tests.

Legacy graph/tool entry points delegate to these implementations. Removed frontend placeholders no longer simulate successful mutations or notifications.

## Configuration and operational boundary

Provider credentials are read from the server environment/.env. The settings modal exposes configuration status; it no longer stores API keys in browser storage.

OPSAGENT_API_TOKEN optionally protects Python requests and is forwarded server-side. This is service authentication, not end-user authorization. Bind local services to loopback until the roadmap's identity, tenant isolation, deployment, and secret-management gates are complete.

LangSmith tracing is off by default. There is no production SLA, live connector, autonomous remediation, or recovery guarantee yet.

## Validation strategy

Offline Python tests validate classification, catalog regressions, structured-output/fallback paths, all-alert batch processing, stable identity, revision conflicts, persisted engineer updates, actual chat mutations, authenticated HTTP calls, and AG-UI error/snapshot semantics.

Frontend checks use strict TypeScript, ESLint, and a production build. The application integration script exercises the actual Next.js runtime against Python and verifies saved state through the proxy. Browser interaction/accessibility and paid-provider validation must be reported separately rather than inferred from those checks.

See progress_tracker.md for observed verification results.

