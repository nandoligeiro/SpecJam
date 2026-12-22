---
name: specjam-daily-loop
description: Classify daily engineering work into L0-L3 and capture context, decisions, evidence, and blockers with proportional effort. Use for read-only lookups and triage before routing all implementation work to Delivery.
license: Apache-2.0
metadata:
  specjam_version: "0.0.1"
  contract: RWSA
---

# SpecJam daily loop

## Routing

Activate at the natural-language entry point. Use L0 for lookup and explanation, L1 for bounded local work, L2 for feature-sized work, and L3 for ambiguous or critical work.

## Workflow

1. Capture the request and available evidence.
2. Classify effort as L0–L3.
3. Keep only read-only L0 in the daily loop. Route L1/L2 changes to Delivery and L3 to Discovery followed by Delivery.
4. Record the result, decision, evidence, and blockers.
5. Ask before posting to an external worklog or tracker.

## Semantics

- Proportional effort is a quality control, not permission to skip a critical gate.
- L0 does not require a specification. All repository changes use Delivery gates; depth varies by risk.
- Work context remains local unless aggregation is explicitly opted in.

## Attachments

- Classification implementation: `src/specjam/classification.py`

## Workspace learning

The coordinating agent follows the continuous learning contract in WORKSPACE.md, including recall before engineering work and reviewed receipt completion for reusable evidenced lessons. Do not learn from casual conversation or seed independent reviewers.
