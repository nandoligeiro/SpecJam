# Continuous workspace learning

Use from any authorized coding agent, including a directly operated Devin CLI, without a provider API. Run commands from the consuming repository.

Prepare the local profile once with `specjam memory prepare`. At the beginning of a task:

```bash
specjam learning recall --run-id delivery-42 --objective "Investigate Kafka consumer retries"
```

Keep the retrieval event ID and actually used IDs. Memory is context, not authority. Inspect evidence and respect the flow gates.

At closure, the agent proposes small, generalizable lessons from reviewed outcomes. Fingerprint supporting files, e.g.:

```bash
specjam learning evidence .specjam/work/kafka-retry/05-validate.md
```

After the human reviews the actual result and candidates, pipe a JSON receipt to `specjam learning complete`. Example only (substitute actual SHA-256 and reviewed timestamp):

```json
{
  "run_id": "delivery-42",
  "increment_id": "validation",
  "graph": "delivery",
  "stage": "validate",
  "objective": "Investigate Kafka consumer retries",
  "verdict": "accepted",
  "evaluator": "workspace operator",
  "summary": "Contract tests and retry behavior reviewed",
  "reviewed_at": "2026-12-21T18:00:00-03:00",
  "evidence": [{"path": ".specjam/work/kafka-retry/05-validate.md", "sha256": "REPLACE_WITH_OBSERVED_SHA256"}],
  "candidates": [{"kind": "procedure", "content": "Validate retry limits and idempotency before enabling consumer retries.", "confidence": 0.9, "layer": "episodic"}]
}
```

Optional fields: `retrieval_event_id` and `used_memory_ids` (only IDs actually consumed). A rejected result may score previous memories but must have an empty candidates array. Inconclusive records must omit feedback. The existing LearningLoop thresholds apply; semantic generalizations are restricted to Postmortem by default. Do not fabricate an evaluator, evidence, verdict or confidence. Nothing is promoted until review is explicitly declared.

The receipt is stored in the ignored local `.specjam/memory/learning.sqlite3`; the vector projection uses the configured memory database. Evidence bytes are not copied. List reviewed receipts with `specjam learning receipts`; recover an interrupted projection with `specjam learning retry RECEIPT_ID`. Duplicate submission of the same receipt is retry-safe while the evidence remains unchanged; receipt provenance and confidence are carried into memory. Recall uses a hashed local workspace path scope, so moving a checkout or sharing memory between repositories does not automatically migrate experience. Explicit project/repository scopes in native execution remain separate. Existing manually added unscoped memories remain accessible through `memory search` but are not automatically imported into the scoped path.

The human verdict is operator-declared, not cryptographically authenticated. Hashes prove only file-content correspondence at review time, not semantic truth. There is no automatic chat scraping, background surveillance, remote Devin dispatch, or live provider acceptance in this feature. A failed or unavailable memory operation must be reported, not represented as successful learning. Do not store confidential content or secrets; pattern detection is a secondary safeguard, not DLP.
