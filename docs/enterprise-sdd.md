# Enterprise SDD: trust roadmap

Status: initial foundation, not an enterprise certification.

The existing Markdown workflow remains compatible. The optional machine-readable
specification contract provides stable requirement IDs, requirement type, source,
statement, acceptance criteria and a canonical SHA-256 fingerprint.

```json
{
  "schema_version": 1,
  "feature_id": "FEATURE-1",
  "objective": "Prevent duplicate processing",
  "requirements": [
    {
      "id": "REQ-001",
      "kind": "functional",
      "source": "STORY-1",
      "statement": "Reject duplicate transaction identifiers",
      "acceptance_criteria": ["Repeated identifier produces no second transaction"]
    }
  ]
}
```

Run `python -m specjam.specification path/to/spec.json`.
Exit 0 indicates structural validity; exit 1 indicates errors.
The fingerprint identifies content, not author identity or approval.
Structural validity does not establish business correctness or test coverage.
The existing router is not yet enforcing this contract.

## Planned increments

1. Canonical specification model and structural validator (this PR).
2. Opt-in strict policy with fail-closed gates at all delivery entry points,
   validated against actual content rather than agent assertions.
3. Requirement-to-code/test traceability and verified evidence.
4. Versioned specification registry and drift/impact checks.
5. Authenticated human approvals bound to specification and commit digests.
6. CI enforcement, threat model, least privilege and exception policy.
7. Regression and adversarial benchmarks, audit export and operational guidance.

Keep the pure routing engine independent of filesystem and model access.
Do not treat untrusted agent output or arbitrary flags as approval.
Preserve legacy behavior until an explicit migration policy is adopted.
An enterprise readiness claim requires demonstrated enforcement, independent
review, integration testing and organization-specific compliance assessment.
