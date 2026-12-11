# Enterprise SDD: trust roadmap

Status: initial foundation, not an enterprise certification.

SpecJam has one enterprise-first operating model, not standard and enterprise
profiles. Markdown remains a human-readable representation; the canonical
machine-readable specification contract provides stable requirement IDs, requirement type, source,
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
2. Mandatory fail-closed gates at all delivery entry points,
   validated against actual content rather than agent assertions.
3. Requirement-to-code/test traceability and verified evidence.
4. Versioned specification registry and drift/impact checks.
5. Authenticated human approvals bound to specification and commit digests.
6. CI enforcement, threat model, least privilege and exception policy.
7. Regression and adversarial benchmarks, audit export and operational guidance.

Keep the pure routing engine independent of filesystem and model access.
Do not treat untrusted agent output or arbitrary flags as approval.
Do not introduce a permissive profile, strict-mode toggle, or bypass for mandatory controls.
L0–L3 determines the depth of applicable engineering activities, never whether
mandatory controls apply. Human approval requirements vary with risk and ownership.
Existing workspaces must migrate their artifacts before entering governed delivery;
missing or invalid required evidence blocks progression with actionable diagnostics.
The initial foundation is a staged implementation, not a supported alternative mode.
An enterprise readiness claim requires demonstrated enforcement, independent
review, integration testing and organization-specific compliance assessment.
