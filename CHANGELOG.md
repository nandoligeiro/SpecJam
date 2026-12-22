# Changelog

## Unreleased

## 0.8.0 — 2026-12-21

- Added provider-neutral workspace learning: scoped recall, evidence fingerprints, reviewed learning receipts, idempotent promotion and consumed-memory feedback, and retry of recorded receipts.
- Wired the installed flow and Daily skill to the learning cycle; configured runtimes now construct LearningLoop and retrieve scoped lessons across graphs.
- Learning is operator-declared, not authenticated approval or automatic chat ingestion. Existing unscoped records are preserved; re-review them before adopting into workspace-scoped recall.

## 0.7.0 — 2026-12-12

### Trusted engineering controls

- Centralized execution authorization around canonical stage and reviewer identities, registered specification baselines, and signed approval for writable BUILD.
- Restricted built-in provider profiles and separated untrusted context from execution instructions. Remote Devin dispatch remains disabled pending verified enforcement.
- Added tamper-evident SQLite audit chains, execution log fingerprints, and stronger immutable skill resolution.
- Persisted session state and dispatch reservations in repository-local SQLite; added optimistic concurrency, single-writer coordination, and explicit reconciliation of uncertain dispatches.
- Unified writer reservations across managed local execution, direct built-in execution/replay, and artifact application.
- Added scoped, operator-reviewed artifact proposals with content fingerprints, structural validation, and atomic replacement; connected advisory outcomes to proposal preparation.
- Added optional OpenTelemetry instrumentation, duration and retry controls, reported-cost assessment, and expanded read-only runtime diagnostics.
- Added a threat model, conservative enterprise assurance report, and regression tests for invalid authorization, duplicate dispatch, state tampering, and false readiness.
- Aligned Postmortem's canonical graph with its existing four-document scaffold. Fixed isolated read-only Codex benchmark profile compatibility.

### Compatibility and limitations

- Upgrade with `uv tool upgrade specjam`, then run `specjam update` and `specjam verify`. Review preserved custom definitions; legacy incident documents are not migrated or deleted automatically.
- No new mandatory per-feature documents or external services. SQLite runtime state is local; preserve and protect it when upgrading.
- Codex BUILD requires signed approval; Claude is advisory-only with tools disabled. Devin Cloud dispatch is blocked. Local provider profiles are not independent sandbox attestation.
- Cost enforcement is post-execution, timeouts are not hard process deadlines, and direct reservation recovery remains manual. Audit projections, external checkpoints, test authenticity, authenticated approval and full mutation coordination remain incomplete.
- Controlled pilots only: `specjam assurance` reports known production blockers and never grants production authorization. Live-provider acceptance has not been established.

## 0.6.0 — 2026-12-11

- Introduced a problem-centric Discovery flow: understand, investigate, decide, with stop, investigate or deliver outcomes and fingerprinted Delivery handoff.
- Unified Delivery governance for small and large changes, with conditional design and non-destructive scaffolding.
- Added deterministic specification validation, registered baselines, controlled revision, requirement traceability, evidence fingerprints, drift and test-outcome checks.
- Added configured signed-commit approval verification and fail-closed remote BUILD pending trusted binding.
- Injected upstream reasoning skills and declared stage-specific evaluation criteria into runtime sessions.
- Added six-case upstream benchmark, independent adjudication, paired prompt-level Codex/Claude experiment runner and regression gate.
- Added installed wheel and source-distribution acceptance checks covering Discovery-to-Delivery; fixed module CLI exit status propagation.
- Compatibility: legacy Discovery documents require explicit review/migration; use specjam update and verify, preserving authored work.
- Assurance limits: local governance is not authenticated enterprise isolation. Live-agent efficacy and remote execution attestation remain unverified.

## 0.5.0 — 2026-09-17

- Enabled semantic-memory autowiring by default in installed workspace configuration.
- Added automatic bounded hybrid recall and cited context injection to `execution run` while keeping reviewers unprimed.
- Made `memory prepare` initialize and bind the configured SQLite projection after the explicit model download.
- Added `specjam doctor` for installation, model, database, FTS5 and vector-backend readiness.
- Added graceful offline degradation with an auditable reason when the local embedding extra or model is unavailable.
- Added discoverable filesystem and read-only Git skill providers with bounded immutable caches.
- Added reproducible `skills.lock.json` resolution with tag, commit, source and SHA-256 provenance.
- Added task-aware Delivery skill selection over the Ligeiro Mindware catalog with a three-skill context limit.
- Added cited resolved-skill content and provenance to implementation and reviewer session requests.
- Added `skills list`, `sync`, `inspect`, and `verify`, including explicit updates and offline verification.
- Added protections against path traversal, archive links, oversized skill content, Git prompts, hooks, and submodules.

## 0.4.0 — 2026-09-16

- Added normalized execution outcomes and adapters for Codex CLI, Claude Code, and Devin v3 organization sessions.
- Added deterministic failure diagnosis with evidence-linked recovery recommendations and governed reflection candidates.
- Added append-only, secret-checked trajectory capture with exact request, outcome, metrics, diagnosis, and replay lineage.
- Added replay through alternate harnesses and comparative benchmark reports with missing-case and regression detection.
- Added `execution run`, `diagnose`, `replay capture`, `replay run`, and `benchmark compare` CLI commands.
- Connected execution and automatic diagnosis to the meta-runtime without allowing observations to bypass the evolution gate.

## 0.3.0 — 2026-09-13

- Added deterministic, task-aware `HarnessPlanner` composition from graph, task level, skills, tools, and memory policy.
- Added proportional memory routing: off for L0, bounded for L1/L2, and expanded governed recall for L3.
- Added content-addressed, serializable harness versions with lineage and tamper detection.
- Added runtime provenance for the generated harness version, full config, selected memories, and reviewer parent.
- Added bounded `HarnessOptimizer` proposals with immutable flow/task identity and mandatory evidence.
- Added `EvolutionGate` checks for task success, artifact quality, constraints, regression, generalization, component degradation, cost, latency, human intervention, and change scope.
- Added `specjam harness compose`, `propose`, and `gate`; rejected candidates return a CI-friendly non-zero exit code.

## 0.2.0 — 2026-09-03

- Added explicit SQLite schema migrations with safe v2-to-v3 upgrades and future-version rejection.
- Added memory lifecycle states (`candidate`, `validated`, `trusted`, `deprecated`, `rejected`).
- Added project/repository isolation and hard context-character budgets.
- Added explainable hybrid ranking across semantic, lexical, recency, outcome, and confidence signals.
- Added retrieval-event telemetry with selected-context provenance, latency, usage, and outcome feedback.
- Added guarded automatic trust/deprecation based only on memories reported as consumed.
- Connected runtime evaluation feedback to the retrieval event that supplied session context.
- Added pre-persistence secret detection that reports marker types without echoing values.
- Added a typed, provenance-aware SQLite memory store using float32 vector BLOBs.
- Added exact cosine, optional FTS5 lexical recall, and graph/stage/role/run/kind filters.
- Added selective memory injection into implementation sessions while keeping reviewers independent.
- Added a vendor-neutral `EmbeddingProvider` contract and memory policy.
- Added `specjam memory init`, `add`, and `search` commands.
- Added labelled offline calibration for `top_k` and `min_score`, including negative cases where abstention is correct.
- Added `specjam memory calibrate` with precision, recall, reciprocal-rank, abstention, and context-cost metrics.
- Added the governed experience-to-memory learning loop with explicit evaluation and reflection contracts.
- Added a validated session lifecycle from execution through evaluation, learning, and closure.
- Added append-only lifecycle events with evidence and promoted-memory provenance.
- Restricted semantic-memory promotion to high-confidence, evidenced Postmortem learning by default.
- Added offline multilingual ONNX embeddings with automatic 384-dimension discovery.
- Added `sqlite-vec` cosine retrieval behind a stable vector-index boundary and exact fallback.
- Added `memory prepare` so model download is explicit and normal execution stays offline.
- Made memory init, add, and search automatic while preserving manual vectors for debugging.
- Documented the rebuildable-projection boundary and research basis for hybrid memory.

## 0.1.1 — 2026-09-02

- Generalized the shared-system-of-record contract so the core no longer embeds a Jira taxonomy.
- Removed workspace-specific paths, timesheet operations and model routing from the packaged bridge.
- Added a public-surface regression test for packaged instructions and skills.
- Adopted the Apache License 2.0 for the project and bundled skills.

## 0.1.0 — 2026-09-02

- Evolved SpecJam from flow workspace to harness-neutral engineering meta-harness.
- Added increment-scoped session management and explicit lifecycle states.
- Added the `ExecutionHarness` adapter contract for Devin, Codex, Claude Code and local runners.
- Added versioned skill references, provider resolution and SHA-256 execution provenance.
- Added Ligeiro Mindware as a configured external skill provider.
- Expanded Postmortem into triage, evidence, root cause, actions, exclusive synthesis and follow-up.
- Added isolated read-only reviewer sessions and declarative session policies to flow nodes.
- Added tests for session isolation, skill resolution, meta-runtime planning and Postmortem gates.

## 0.0.1 — 2026-08-29

- First PyPI-ready release of the SpecJam CLI.
- Added `uvx specjam` and `uv tool install specjam` usage.
- Added wheel and source distribution builds through `uv build`.
- Added tag-driven PyPI publishing through GitHub Actions Trusted Publishing.
- Preserved the canonical Discovery, Delivery/SDD, and Postmortem graphs.
