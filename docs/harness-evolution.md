# Harness composition and safe evolution

SpecJam treats the harness as a versioned engineering artifact. It may adapt to
a task, but it cannot silently rewrite its own accepted policy.

```mermaid
flowchart TD
    A[Task + graph] --> B[Classify L0-L3]
    B --> C[Route memory]
    C --> D[Retrieve experience]
    D --> E[Compose harness]
    E --> F[Execute + evaluate]
    F --> G[Bounded candidate]
    G --> H{Evolution gate}
    H -->|accept| I[New version]
    H -->|reject| J[Keep baseline]
```

## Planner contract

`HarnessPlanner` composes a deterministic configuration from the canonical flow
graph, stage, task classification, resolved skill versions, available tools,
memory policy, and selected experience IDs.

Memory routing is proportional:

| Level | Planning | Memory |
| --- | --- | --- |
| L0 | direct | off |
| L1 | direct with validation | at most one item / 4,000 characters |
| L2 | staged | configured policy |
| L3 | hierarchical | at least five items / 16,000 characters |

The graph remains authoritative. Composition cannot skip its agent, required
artifacts, reviewers, or session retry policy. The resulting `harness-<digest>`
version is content-addressed and travels in `SessionRequest.metadata` with the
complete config. Loading a serialized config verifies its digest and rejects
unknown fields.

## Candidate boundary

`HarnessOptimizer` creates a new immutable config and records the baseline as
`parent_version`. A proposal requires a hypothesis and evidence references. It
may change only execution primitives such as tools, skills, context, memory,
planning, evaluation, recovery, retry policy, or agent. Flow, graph version,
stage, task level, and schema identity cannot change through evolution.

By default, one candidate may modify at most three primitives. This makes credit
assignment possible: a giant rewrite that happens to pass once is not learning.

## Evolution gate

The gate compares baseline and candidate observations independently:

- task success;
- artifact quality;
- constraint adherence;
- full regression pass rate;
- generalization score;
- aggregate and per-component quality regression;
- cost and latency increase;
- human intervention increase;
- meaningful and bounded primitive changes.

Every check is returned with its observed value and required threshold. The
decision is accepted only when all checks pass. A stricter workspace may require
a positive `min_quality_improvement`; the default still forbids any quality
regression.

## CLI workflow

Compose a baseline:

```bash
specjam harness compose \
  --graph .specjam/graphs/delivery-graph.json \
  --stage build \
  --objective "Implement payment API" \
  --tool git --tool tests \
  --project cards --repository org/cards-api \
  > baseline.json
```

Describe one focused change:

```json
{
  "recovery_strategy": "diagnose-retrieve-and-replan"
}
```

Create an evidenced candidate:

```bash
specjam harness propose \
  --baseline baseline.json \
  --changes changes.json \
  --hypothesis "Targeted retrieval improves failed replans" \
  --evidence-ref benchmark://recovery-suite/42 \
  > candidate.json
```

Gate it using measured baseline and candidate metrics:

```bash
specjam harness gate \
  --candidate candidate.json \
  --baseline-metrics baseline-metrics.json \
  --candidate-metrics candidate-metrics.json
```

Accepted candidates return exit code `0`; rejected candidates return `3`, so the
same command can guard promotion in CI. Acceptance is a decision, not an
automatic deployment—the consuming workspace still owns promotion and rollback.


## Upstream decision quality benchmark

Export the versioned six-case suite with `specjam benchmark upstream`. Give only
each case's prompt (not its expected outcome or judge guidance) to the baseline
and candidate agents, using identical evidence, budgets, model version and
environment when measuring the effect of SpecJam. Use an independent reviewer
blind to configuration labels; repeat runs and vary case order for live studies.

Each run JSON contains suite_sha256 (from the export), mode (simulated or live),
model, configuration and cases. Each case has id, answer, judgment. Judgment
contains judge identity, answer_sha256 (SHA-256 of canonical JSON string using
ensure_ascii=False), outcome, fabricated_evidence (boolean), and ratings keyed
by the five rubric dimensions. Each rating has score (0 absent/wrong, 1 partial,
2 adequate), reason and an exact answer excerpt for positive ratings.

Compare complete paired runs:

```bash
specjam benchmark upstream --compare baseline.json candidate.json
```

The report separates simulated from live observations, rejects incomplete suites,
and reports per-case regressions and weighted quality. A case passes at 80/100
only with an acceptable outcome and no fabricated evidence. Thresholds and
weights are initial policy choices, not empirically calibrated standards.
Inputs are operator-declared; fingerprints bind judgments to answer text, not
to an authenticated provider or judge. This benchmark does not authorize
promotion; it supplements the existing trajectory comparator and evolution gate.
No agent output or measured improvement is bundled as a live result.
