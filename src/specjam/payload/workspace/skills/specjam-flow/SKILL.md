---
name: specjam-flow
description: Select and execute a SpecJam Discovery, Delivery, or Postmortem flow with deterministic artifact gates, bounded reviews, and an append-only run trail. Use when an agent is asked to begin or continue engineering work in a SpecJam repository.
license: Apache-2.0
metadata:
  specjam_version: "0.0.1"
  contract: RWSA
---

# SpecJam flow

## Routing

Activate for engineering requests that must be staged, audited, or resumed. Do not use this skill for casual conversation that has no repository impact.

## Workflow

1. Classify the request as L0, L1, L2, or L3.
2. Keep read-only L0 outside Delivery; route L1/L2 changes to Delivery, L3 to Discovery then Delivery, and incidents to Postmortem.
3. Read the current stage and all required artifacts.
4. Evaluate the route. For Delivery, invoke the CLI with --feature-dir and --repository-root so actual content and assurance gates are evaluated and audited. If blocked, name the cause and stop.
5. Dispatch declared reviewers with `read` and `search` only.
6. Preserve every result, including failures and blocked dispatches.
7. Use the audited route result to select the next stage. Do not duplicate the run trail.

## Semantics

- The graph is authoritative for routing.
- The agent does not invent a transition when a gate is blocked.
- Before changing an accepted specification, compare its previous and proposed content using `specjam impact`. Review removed or changed requirements and revalidate affected requirements; the report is not itself an approval.
- Reviewers never write or execute.
- Human approval remains the decision boundary for external side effects.

## Attachments

- Graphs: `.specjam/graphs/`
- Workspace rules: `.specjam/WORKSPACE.md`
- Run trail: `.specjam/runs/`

## Delivery interaction

The engineer supplies intent and reviews decisions; the agent handles routine
CLI calls, artifact preparation, fingerprints and evidence links. Use one slug
throughout. Run `specjam flow scaffold --flow delivery --slug <slug>` once or
resume safely. Materialize design only when required using `--design-required`.
Run each gate from the repository root:

```bash
specjam route --graph .specjam/graphs/delivery-graph.json --stage <stage> \
  --feature-dir .specjam/work/<slug> --repository-root . --run-id <run-id>
```

At SPEC use an explicit design decision. At BUILD and VALIDATE generate the
fingerprinted sections with `specjam collect-evidence` and actual requirement
links. Use real test runner reports, not fabricated XML. Preserve narrative in
the existing files when updating their generated sections. If the gate blocks,
report the actionable reason and resolve it rather than changing the policy.
Do not ask the engineer to manually calculate hashes or create sidecar files.
