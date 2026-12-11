# SpecJam workspace

SpecJam is a harness-neutral engineering method. Use natural language at the entry point, but make stage transitions deterministic and durable.

## Operating contract

- Select a graph: `discovery`, `delivery`, or `postmortem`.
- Load the current stage and required artifacts before taking action.
- If an artifact is missing, report it and stop at the gate.
- Keep graph routing pure; Delivery CLI must persist decisions and verify actual artifact content.
- Reviewers may read and search only. They never edit, execute, or write shared artifacts.
- Collect every reviewer result, including failed and blocked outcomes.
- Exactly one synthesis writer may update the shared artifact after review.
- Keep run trails local and opt-in aggregation only.
- Normalize provider execution into status, evidence, usage, duration, and summary.
- Treat automatic diagnosis as a confidence-scored hypothesis, never as root cause without evidence.
- Capture only evaluated executions as immutable trajectories; replays point to their baseline.
- Reject incomplete comparative benchmark suites before harness promotion.
- Synchronize external skills explicitly, pin their commit and content hash in `skills.lock.json`, and use the immutable cache during execution and replay.
- Select task-aware skills from routing metadata with a bounded context; do not load an entire provider pack into every session.
- Keep semantic memory autowiring enabled for implementation sessions after local model preparation; reviewers and exact-request replays remain unprimed.

## Flow vocabulary

- **Discovery**: understand the problem, investigate evidence, and decide whether to stop, investigate further or deliver.
- **Delivery**: execute `CONTEXT → SPEC → DESIGN? → BUILD → VALIDATE`; the design stage is conditional.
- **Postmortem**: triage, establish root cause, define actions, and follow up.
- **Daily** is a supporting classification loop, not a graph. Only read-only L0 stays outside Delivery. L1/L2 changes use the same Delivery gates; L3 starts with Discovery.

## RWSA vocabulary

Each reusable skill is described by four layers:

- **Routing**: when it activates and when it must not.
- **Workflow**: ordered steps and edges.
- **Semantics**: invariants, decisions, safety, verification, and rollback.
- **Attachments**: tools, references, scripts, assets, state, and output commitments.

See `skills/` and each skill's `rws.json` for the machine-readable contract.
