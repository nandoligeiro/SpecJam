---
name: specjam-flow
description: Select and execute a SpecJam Discovery, Delivery, or Postmortem flow with deterministic artifact gates, bounded reviews, and an append-only run trail. Use when an agent is asked to begin or continue engineering work in a SpecJam repository.
license: Apache-2.0
metadata:
  specjam_version: "0.8.0"
  reasoning_contract: upstream-v1
  contract: RWSA
---

# SpecJam flow

## Routing

Activate for engineering requests that must be staged, audited, or resumed. Do not use this skill for casual conversation that has no repository impact.

## Workflow

1. Classify the request as L0, L1, L2, or L3.
2. Keep read-only L0 in Daily; route L1/L2 changes through Delivery, and L3 uncertainty through Discovery before any Delivery. Use Postmortem for incident learning.
3. Read the current stage and all required artifacts. For the coordinating/implementation agent, retrieve relevant workspace experience using `specjam learning recall` with the stable run ID. Do not seed independent reviewers.
4. Evaluate the route. For Discovery and Delivery, invoke the CLI with --feature-dir and --repository-root so actual content and assurance gates are evaluated and audited. If blocked, name the cause and stop.
5. Dispatch declared reviewers with `read` and `search` only.
6. Preserve every result, including failures and blocked dispatches.
7. Re-evaluate the gate against the synthesized artifact and preserve the audited transition. Do not advance from a failed review.
8. At a reviewed outcome, follow the continuous-learning contract in WORKSPACE.md: propose evidence-backed lessons for human review, then record the reviewed receipt and actual memory-use feedback. Never self-approve a reflection.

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


## Upstream reasoning contract

Use the existing three artifacts. Do not turn the following questions into
mandatory additional files, workshops or fixed-length questionnaires. Ask only
questions whose answers could change the decision. Use repository evidence first.

### Understand — problem-agent

- Start from the purpose and affected people or capabilities. Separate the
  requested solution from the observed problem; preserve the request as a hypothesis.
- Describe current versus desired behavior, scope, impact, and a measurable
  outcome or observable success criterion. Identify who can confirm the problem.
- Challenge premature technology commitments and distinguish symptoms from causes.
- Keep unknown baselines explicitly unknown; never invent metrics or stakeholders.
- Use the domain reviewer to challenge the framing, not to design the solution.

### Investigate — investigation-agent

- In Evidence, distinguish observed facts (with source and date where available),
  reported claims and inferences. Mark unavailable evidence explicitly.
- In Hypotheses, identify plausible competing explanations, predicted observations,
  and the cheapest discriminating test. Record contradictory evidence as well.
- In Constraints and Uncertainties, distinguish hard limits from preferences;
  identify assumptions whose failure would invalidate the decision.
- Investigate only as far as needed for a defensible decision; do not require a
  research report for every bounded problem. Do not fabricate test results.

### Decide — decision-agent

- Compare feasible alternatives against the expected outcome, including no change
  or a non-software intervention. Explain why rejected options lose.
- Consider value, feasibility, cost, risk, reversibility and operational impact;
  prioritize dimensions that actually differ between alternatives.
- Record one decision: stop, investigate, or deliver. For investigate, specify
  the next discriminating experiment; for stop, explain why investment is not
  justified; for deliver, identify the smallest valuable increment, outcome
  measure and remaining risks in Next steps.
- Present the recommendation and material uncertainty for human review. A
  structural gate passing is not proof of truth or human approval.
- Use the governed route with actual files and a stable run ID. Only a recorded
  deliver decision can use specjam handoff. Do not bypass it by creating a
  direct Delivery to avoid unresolved upstream questions.
