# SpecJam

**From problem understanding to governed delivery.**

SpecJam is an installable, harness-neutral engineering meta-harness. It turns a natural-language request into a durable, auditable flow and coordinates isolated execution sessions instead of allowing an agent to jump directly from ambiguity to implementation.

Its core capabilities are:

- **Flow graphs**: declarative stages, artifact gates, conditional routing, bounded reviewers, and a pure routing function.
- **RWSA skills**: Routing, Workflow, Semantics, and Attachments as an executable contract for reusable agent capabilities.
- **A local workspace**: a standard-library-only CLI that installs, verifies, inspects, updates, and scaffolds the method in any repository.
- **A meta-harness runtime**: increment-scoped sessions, harness adapters, versioned skill resolution, independent reviewer sessions, and auditable execution plans.
- **Governed memory**: migratable SQLite records, vector and lexical recall, explainable ranking, lifecycle feedback, bounded context, and mandatory provenance.
- **Governed learning**: evaluated experience, explicit reflection candidates, and deterministic promotion into episodic or semantic memory.
- **Adaptive harness composition**: task-aware memory routing, versioned runtime policies, bounded optimization, and regression-gated evolution.
- **Governed execution**: built-in Codex and Claude Code profiles with explicit capability restrictions, durable session coordination, and a Devin v3 adapter whose remote dispatch is blocked pending verified enforcement.
- **Diagnosis and replay**: evidenced failure attribution, immutable trajectories, exact-request replay, and comparative harness benchmarks.

## 0.8.0 — Continuous Engineering Learning

This release connects the existing governed memory to ordinary workspace engineering sessions: recall before work, operator-reviewed evidence and reflection at closure, and feedback for actually consumed memories. It includes receipt retry and workspace-scoped cross-flow recall. The trusted engineering controls introduced in 0.7.0 remain in place.

The learning receipt is operator-declared, not authenticated human approval. No conversation scraping or automatic ingestion occurs, and live Devin and embedding-model acceptance remain pending.

**Readiness:** intended for controlled evaluation and pilots. Codex writable BUILD requires signed specification approval; Claude is advisory-only with tools disabled; Devin Cloud dispatch remains blocked. Live provider isolation, authenticated evidence, complete mutation coordination, and independent enterprise acceptance are not established. Run `specjam assurance` to inspect known blockers; `NO_GO` is expected for unrestricted production use. See [enterprise SDD](docs/enterprise-sdd.md) and the [threat model](docs/threat-model.md).

## Quick start

Install the complete local-first runtime persistently with `uv tool`:

```bash
uv tool install 'specjam[local]'
specjam install
specjam memory prepare
specjam doctor
```

The core-only `uvx specjam install` path remains available for graph routing,
documentation and environments that deliberately do not use semantic memory.

To pin the current release explicitly:

```bash
uvx --from 'specjam==0.8.0' specjam --help
```

For a source checkout, `uv run` keeps the package isolated and reproducible:

```bash
uv run specjam install
uv run specjam verify
uv run specjam inspect
uv run specjam doctor
uv run specjam classify "Add a new payment capability"
uv run specjam flow scaffold --flow delivery --slug payment-capability
uv run specjam memory init --db .specjam/memory/specjam.db --dimensions 3
uv run specjam memory calibrate --db .specjam/memory/specjam.db --dimensions 3 --cases examples/memory-calibration.json
```

For automatic, fully local embeddings and `sqlite-vec` acceleration:

```bash
uv tool install 'specjam[local]'
specjam memory prepare
specjam memory add --kind procedure --content "Validate contracts before migration" \
  --source-ref trail://delivery-42/inc-4
specjam memory search --text "How should I migrate this API?"
```

`memory prepare` is the only step allowed to download the ONNX model and now
initializes the configured SQLite projection. Normal indexing, retrieval and
execution use cached model files and do not access the network. `execution run`
automatically opens the configured projection, embeds the objective, retrieves a
bounded hybrid context pack and injects cited memories into eligible
implementation sessions. Reviewers remain unprimed, an explicit harness policy
can disable recall, and a missing optional dependency or model is reported in
execution metadata without triggering a hidden download.

The installer creates `.specjam/` and a minimal root `AGENTS.md` bridge. Existing bridge files are preserved unless `--force` is supplied. Runtime state is ignored; the lockfile and managed definitions remain inspectable.

## Architecture

```text
  natural language -----> discovery graph
       |
       +-----------------> delivery graph
       |
       +-----------------> postmortem graph

graph + state --> pure route --> decision --> append-only trail
                                      |
                                      +--> bounded read-only reviewers
                                      |
                                      +--> one synthesis writer

increment --> session manager --> execution harness
                   |                    |
                   +--> isolated reviews
                   +--> versioned skills

task + graph + experience --> harness planner --> versioned runtime harness
                                      |
                                      +--> candidate --> evolution gate

session request --> execution adapter --> normalized outcome --> diagnosis
      |                                      |
      +---------- immutable trajectory <-----+
                         |
                         +--> replay --> comparative benchmark
```

The route function never writes files, invokes tools, or calls a model. Persistence belongs to the trail adapter. This split makes the highest-risk policy easy to test.

## First-class flows

SpecJam keeps each flow explicit and data-driven:

- **Discovery** investigates purpose, problem, evidence, hypotheses and alternatives before deciding whether to stop, investigate further or deliver.
- **Delivery** runs SDD: `CONTEXT → SPEC → DESIGN? → BUILD → VALIDATE`.
- **Postmortem** turns an incident record into root cause, actions, and follow-up.

The daily engineering loop is a supporting classification mechanism, not a fourth flow graph. Only read-only L0 requests stay outside Delivery; L1/L2 changes use the same gates and L3 starts with Discovery. Scaffold is non-destructive; use `--design-required` to materialize the conditional design artifact.

The three graphs are `graphs/discovery-graph.json`, `graphs/delivery-graph.json`, and `graphs/postmortem-graph.json`; organizations can add or replace graphs without changing the routing engine.

## Start with intent, not paperwork

In an installed repository, ask your coding agent:

> Use SpecJam to investigate why requests are slow. Establish the problem and
> evidence, challenge the proposed solutions, and recommend whether to stop,
> investigate further, or deliver. Do not implement until the decision is reviewed.

Discovery uses three Markdown artifacts: problem, investigation and decision.
The agent runs the installed graph gates against their actual content. A
recorded deliver decision enables `specjam handoff` to create a fingerprinted
Delivery context. Direct Delivery remains appropriate for bounded changes.
Delivery uses four artifacts, with a fifth only when design is needed.
The engineer reviews decisions; the agent handles scaffolding, routing and
evidence collection. Existing work is preserved by scaffolding.

For an existing installation, run `specjam update` and `specjam verify`.
Resolve locally modified managed files explicitly; do not overwrite authored
work. Legacy Epic/Story/Mapping artifacts are not automatically converted:
review their contents against the new problem-centric contract before resuming.

See [Enterprise SDD](docs/enterprise-sdd.md) and
[Harness evolution and upstream experiments](docs/harness-evolution.md).

### Assurance boundaries

Structural gates, local fingerprints and evidence links help detect drift.
They do not prove semantic correctness, authenticated human approval, or
provider-attested execution. Signed approval is enforced when configured.
Remote governed BUILD remains blocked pending trusted remote binding.
The upstream experiment measures prompt-level effects; live comparative
results and full workflow efficacy have not yet been established.

## Meta-harness runtime

Every verifiable increment may create one implementation session, zero or more isolated reviewer sessions, and one controlled synthesis decision. Session policy is declared in the graph:

```json
{
  "session_policy": {
    "strategy": "new_per_increment",
    "harness": "default",
    "max_retries": 2
  },
  "skills": [
    "ligeiro-mindware/learning-domain-driven-design@latest"
  ]
}
```

The core exposes an `ExecutionHarness` protocol rather than depending on a
vendor SDK. `CommandExecutionHarness` invokes Codex or Claude Code with explicit
argv and no shell interpolation. `DevinExecutionHarness` uses the Devin v3
organization-session API with an injected token provider, so credentials are
never stored in a trajectory. Every adapter returns the same `ExecutionOutcome`
contract with status, evidence, usage, duration, and summary.

Before creating a session, `HarnessPlanner` classifies the task, routes memory
proportionally, then composes a content-addressed runtime configuration. The
session records the exact harness version and policy. Proposed changes are
bounded and must pass `EvolutionGate`; no execution may rewrite the accepted
harness merely because it produced a plausible reflection. See
[Harness evolution](docs/harness-evolution.md).

Supported session strategies are `reuse`, `new`, `new_per_increment`, `isolated`, `parallel`, and `exclusive`.

## Execution, diagnosis, and replay

`specjam execution run` accepts a serialized `SessionRequest` and runs it with
`--provider codex`, `claude`, or `devin`. The generated prompt preserves the
objective, role, policy, resolved skills, required artifacts, and cited memory
without copying arbitrary environment variables or credentials into the result.

Failed outcomes pass through `DiagnosisEngine`. Its typed classes distinguish
context, tool, planning, implementation, validation, constraint, transient, and
harness failures. A diagnosis is explicitly a confidence-scored hypothesis; it
can create a reflection candidate but cannot write memory directly.

Evaluated executions can be captured in an append-only `TrajectoryStore` and
replayed through a different adapter. Candidate trajectories retain `replay_of`
lineage. `specjam benchmark compare` matches this lineage and reports quality,
constraint, regression, generalization, cost, latency, and human-intervention
deltas. See [Execution, diagnosis, and replay](docs/execution-replay.md).

## Selective SQLite vector memory

SpecJam can recall a small number of cited decisions, failures, recoveries, procedures, and outcomes before planning an implementation session. It combines SQLite FTS5, `sqlite-vec` cosine KNN when the local extra is installed, and graph/stage/role filters. A portable exact-cosine backend remains available as fallback. Reviewer sessions remain unprimed by default.

Installed workspaces set `memory.enabled=true` and `memory.auto_wire=true`.
After the one-time `specjam memory prepare`, semantic recall is automatically
connected to `specjam execution run`. Use `--disable-semantic` for a single run
or set `memory.enabled=false` in `.specjam/config.json` for a workspace. Run
`specjam doctor` to see dependency, model, database, FTS5 and vector-backend
readiness.

Every recall is traced with its candidates, selected IDs, score signals, latency,
and context budget. Evaluation may report exactly which memories were consumed;
repeated success promotes `validated` memory to `trusted`, while repeated failure
deprecates it and removes it from default recall. Project and repository filters
keep local experience from leaking across unrelated workspaces.

Credential-shaped content is rejected before persistence; detection errors expose
only the marker type and never echo the suspected secret.

The database is a rebuildable projection; accepted artifacts and append-only trails remain the source of truth. Embedding providers are adapters, so the dependency-free core sends no data to a model vendor. See [SQLite vector memory](docs/vector-memory.md) for the lifecycle, CLI, integration contract, and research basis.

Recall defaults are starting points, not production claims. `specjam memory calibrate` evaluates labelled positive and abstention cases and recommends `top_k` and `min_score` using precision, recall, ranking quality, abstention, and context cost.

## Closed learning loop

SpecJam treats execution history and reusable memory as different things:

```text
experience -> evaluation -> reflection candidates -> promotion policy -> memory
     ^                                                               |
     +--------- retrieval -> session -> execution --------------------+
```

Raw experience remains in append-only trails. A reflection candidate reaches
episodic memory only after an accepted evaluation with evidence and a minimum
confidence. Semantic memory has a stricter threshold because it generalizes an
episode into reusable guidance. Reflection produces candidates but cannot write
memory directly; `LearningLoop` owns the deterministic single-writer gate.

An accepted increment follows a validated lifecycle:

```text
RUNNING -> EVALUATING -> REFLECTING -> ACCEPTED -> LEARNED -> CLOSED
```

Every status change may be written to an append-only `SessionTrailStore` with
its run, increment, prior status, timestamp, evidence, and learning result.
Rejected evaluations become `BLOCKED`; inconclusive evaluations become
`WAITING`. Illegal transitions fail before an external harness is called.

This keeps the SQLite database rebuildable and prevents failed executions,
unsupported conclusions, and low-confidence model output from becoming future
context merely because they were generated.

## Versioned skill providers

Graph nodes may invoke workspace or external skills through `provider/name@version`
references. Filesystem and read-only Git providers expose a common catalog;
`SkillResolver` records the resolved version, immutable Git revision and SHA-256
content hash so a run can explain exactly which capability was loaded. Git
snapshots are cached under `.specjam/cache/skills`, while the reproducible
resolution is stored in `.specjam/skills.lock.json`.

The Delivery build stage uses a bounded task-aware policy over the configured
[Ligeiro Mindware](https://github.com/nandoligeiro/ligeiro-mindware) catalog. It
matches RWSA routing metadata, selects at most three relevant skills and falls
back to domain-driven design only when no candidate matches. Resolved skill
content is delivered to execution as cited session context; its provenance is
also recorded in session metadata for replay.

```bash
specjam skills list
specjam skills sync
specjam skills inspect ligeiro-mindware/observability-engineering@latest
specjam skills verify --offline
```

`sync` is the explicit network boundary. Normal execution can use the lockfile
and immutable cache offline. `--update` deliberately re-resolves moving
references such as `@latest`; updates never happen silently during replay. Git
hooks and submodules are not executed, archive paths and links are rejected,
and per-file and total archive sizes are bounded.

## Postmortem as a governed loop

The Postmortem graph now separates `triage → evidence → root-cause → actions → synthesis → follow-up`. Evidence collection and reviewers are read-only; only the synthesis session writes the shared postmortem. This preserves the distinction between evidence, hypothesis, cause, and corrective action.

Post-mortem is the default privileged producer of semantic memory. Its accepted,
evidenced reflections may be promoted when confidence is at least `0.90`;
ordinary Delivery and Discovery executions produce episodic memory by default.
The allowlist and thresholds are explicit `PromotionPolicy` configuration, not
model discretion.

## RWSA contract

The skill representation follows the routing-aware decomposition described in [Workflow-to-Skill: Skill Creation via Routing-Workflow-Semantics-Attachments Decomposition](https://arxiv.org/abs/2606.06893):

```text
Skill = Routing + (Workflow + Semantics + Attachments)
```

`src/specjam/rws.py` validates this contract without requiring a YAML or AI dependency. The bundled authoring skills render the contract into the portable `SKILL.md` format described by [Agent Skills](https://agentskills.io/specification).

## Development

```bash
PYTHONPATH=src uv run --no-sync python -m unittest discover -s tests -v
uv run specjam graph validate src/specjam/payload/workspace/graphs/delivery-graph.json
uv build --no-sources
```

The release workflow builds both wheel and source distribution on a `v*` tag and publishes them through PyPI Trusted Publishing. Configure the `pypi` GitHub environment and the matching PyPI trusted publisher before pushing a release tag.

```bash
uv version 0.8.0
uv build --no-sources
uv publish
```

The project intentionally keeps the engine dependency-free. Packaging helpers may use the Python standard library only; third-party model, agent, tracker, and cloud integrations are extension points.

## Status

Version 0.8.0 adds reviewed continuous workspace learning on top of problem-centric Discovery, governed SDD, Postmortem and trusted execution controls. Installed distribution acceptance is exercised in CI; live provider and comparative efficacy are not yet established. Organization-specific
credentials, domain packs, evaluators, and tracker adapters stay outside the core.

## License

Licensed under the [Apache License 2.0](LICENSE).

## Continuous learning from the developer workspace

The provider-neutral `specjam learning recall` and `specjam learning complete` commands connect workspace sessions to reviewed experience and feedback. An agent retrieves bounded local context before working and submits a reviewed learning receipt after an outcome; it does not scrape conversation history. See [workspace learning](src/specjam/payload/workspace/references/workspace-learning.md) for the receipt schema and trust boundaries.
