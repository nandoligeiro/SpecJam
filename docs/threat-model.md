# SpecJam threat model

## Scope and security claims

SpecJam is a local-first engineering meta-harness. It coordinates engineering
work and validates declared contracts; it is not an operating-system security
boundary, an identity provider or a production deployment authorization system.
This model covers the built-in CLI, managed sessions, local execution adapters,
persisted state, artifact validation and external skill resolution.

## Assets and trust boundaries

| Asset | Boundary | Required protection |
|---|---|---|
| Developer intent and specifications | Human/operator to orchestrator | Explicit scope and reviewed baseline |
| Signing keys and approval configuration | Operator to deterministic policy | External custody; never supplied by agent context |
| Skills, retrieved memory, provider output | Untrusted content to agent | Treat as data, validate provenance, limit privileges |
| Repository and credentials | Agent process to host | Independently enforced sandbox and least privilege |
| Session state, audit records, evidence | Runtime to local storage | Transactional coordination, verified external checkpoints |
| Remote execution | Local policy to external provider | Trusted identity and independently verified capabilities |

Assume malicious retrieved content, malformed requests, compromised dependencies,
a provider behaving unexpectedly, crashes, concurrent operators and local
state tampering. A hostile local administrator, compromised provider binary or
attacker with the operator's credentials is outside the guarantees of the
current application-level controls. These actors must be addressed by the
deployment environment.

## Threat register (STRIDE-informed)

| ID | Threat | Current mitigation | Residual risk / acceptance evidence needed |
|---|---|---|---|
| T01 | Spoofed stage, agent or approval | Canonical graph, baseline and signed BUILD approval | Authenticate execution identity and bind approval to complete scope |
| T02 | Tampered audit or test evidence | Hash chain and evidence fingerprints | External checkpoint custody, atomic projection, independent test runner |
| T03 | Repudiated or duplicated side effects | Durable managed dispatch reservation | All entry points coordinated; provider reconciliation and restart tests |
| T04 | Disclosure through context, tools or logs | Best-effort secret detection and structured context | Host isolation, log retention/redaction, real exfiltration tests |
| T05 | Resource exhaustion | Wait and attempt limits, reported-cost gate | Hard process deadline and in-flight spending limits |
| T06 | Privilege escalation via tool or prompt | Built-in profile validation | Independently verify provider permissions, adversarial live evaluation |
| T07 | Compromised skill source | Locked revision, origin and content hash | Signed publisher trust and complete dependency manifest |
| T08 | Unverified remote execution | Devin dispatch blocked | Provider attestation and repository binding |
| T09 | Unsafe or unavailable artifact authoring | Advisory stages read-only; signed BUILD | Trusted scoped writer and proportional approval |
| T10 | False assurance from synthetic benchmarks | Explicit limitations; NO_GO diagnostic | Real workflow experiments and independent review |

## Acceptance policy

A passing unit suite is evidence about the tested behaviors, not evidence that
a production environment is safe. Each residual risk must have a reviewed
control and independently produced acceptance evidence before it is removed
from the production blocker register. No agent-generated declaration or local
configuration flag can grant production authorization. The assurance command
is diagnostic and intentionally conservative.

This threat model is a repository-level engineering document, not a required
per-feature artifact. It must be revised when trust boundaries change.
