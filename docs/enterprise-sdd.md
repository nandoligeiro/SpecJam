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
The delivery router now checks the structural contract from SPEC through VALIDATE.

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

## Architectural constraint: proportional delivery without document proliferation

Use one canonical delivery flow for small and large features. Scale the depth of
analysis, applicable reviewers, implementation increments and validation evidence
by risk, uncertainty, scope and blast radius, not by a separate product profile.
Retain the existing context/spec/design/build/validate artifact convention and
conditional design. Do not introduce mandatory user-authored files for each
quality gate, requirement, traceability link, approval, evidence item or increment.
Prefer structured sections in existing artifacts and automatically derived metadata
in existing managed runtime persistence. The canonical machine-readable contract is
a logical model; JSON serialization is an interchange format, not a mandatory extra
user-authored sidecar. Select and document a single source of truth before enforcing
it; avoid independently editable duplicate specifications.

Small low-risk changes must be able to complete the same flow with concise artifacts,
a single build increment and targeted validation. Large or high-risk changes may
require deeper analysis, applicable specialist review and multiple increments without
changing the flow or proliferating mandatory document types. Risk may be high even
for a one-line change. Mandatory integrity and evidence controls apply throughout.
Do not require humans to copy data already available in Git, test reports or runtime
state. Include acceptance tests for low-risk and high-risk features, unchanged
mandatory artifact count, and failure of missing mandatory evidence.

## Canonical Markdown representation

Use the existing `02-spec.md` as the requirement contract; no JSON sidecar is required.

```markdown
# FEATURE-1

## Objective
Prevent duplicate processing.

## REQ-001 — Reject duplicate transaction identifiers
Kind: functional
Source: STORY-1
Acceptance criteria:
- A repeated identifier produces no second transaction.
```

Run `python -m specjam.specification path/to/02-spec.md` to validate and fingerprint it.
Repeat requirement sections for larger features. The router enforces structural validity; semantic approval remains future work. Existing
Markdown specifications need explicit migration before mandatory enforcement.

## Mandatory routing gate

Delivery routing reads artifacts from the actual feature directory:

```sh
specjam route --graph .specjam/graphs/delivery-graph.json --stage spec --feature-dir .specjam/work/my-feature
```

A missing directory, missing specification or invalid requirement contract blocks
progression. The existing --artifact presence claims do not authorize Delivery.
Discovery and Postmortem retain their current routing behavior. Valid transitions
from SPEC through VALIDATE expose the canonical SHA-256 digest, also recorded if
using the existing trail option. No new per-feature files are required.

This protects routing, not direct execution of arbitrary external coding agents.
Execution authorization, mandatory audit persistence, authenticated approvals,
semantic checks and commit-bound evidence are separate follow-up work.

## Traceability, evidence integrity and drift

The CLI checks BUILD and VALIDATE transitions using existing Markdown files.
In 04-build.md include a Specification SHA256 line with the canonical spec hash,
then a section named Traceability (level two) with one bullet per link:

    - REQ-001 | src/example.py | <64 lowercase hex SHA256>

In 05-validate.md use the same specification fingerprint and a level-two
Verification evidence section with requirement ID, repository-relative evidence
file and SHA256 in the same format. All requirements must be linked. The CLI
recomputes file hashes; missing or changed evidence blocks the transition.
Use --repository-root to select the repository root (defaults to current directory).
No additional SpecJam-authored feature artifacts are required. Existing test reports
may be referenced. This verifies declared link coverage and byte integrity only;
it does not independently verify test execution, outcomes, semantic coverage or
commit identity. Direct routing API and executor authorization are not yet complete
assurance boundaries. Automated generation of links/hashes, mandatory audit storage
and authenticated baselines remain follow-up work.

## Change impact and CI foundations

Run `specjam impact old-spec.md new-spec.md` to report added, removed and
changed requirement IDs and the proposed revalidation scope. The old version
may be retrieved from Git; no additional permanent feature artifact is required.
This is requirement-level impact, not a source dependency graph or an approval.
Delivery CLI routing defaults to the repository's .specjam/runs/delivery.jsonl
trail when no explicit trail is provided. This local trail is not tamper-proof.
Engineering checks run the regression suite and build distributions on PRs.
Repository administrators must require the check in branch protection separately.
Authenticated approvals, execution authorization, independent test outcome checks,
trusted baselines and consumer CI enforcement remain outstanding.

## Execution preflight and evidence collection

Declared Delivery BUILD requests submitted through execution run must include
metadata graph=delivery, stage=build, feature_dir, specification_sha256 and a
boolean design_required. The CLI reads current local artifacts before dispatch.
This is a preflight, not an authenticated authorization token or a sandbox;
undeclared requests, direct adapters, replay and SessionManager entry points
are not covered. Remote execution also needs independent commit binding.

Use `specjam collect-evidence --spec path/to/02-spec.md --link REQ-001=src/code.py`
to generate the existing BUILD section with fingerprints. Use --validation for
VALIDATE evidence. The caller supplies requirement-to-file associations and
incorporates the generated section into the existing Markdown. No extra feature
files are required. Test outcome authenticity is not established by hashing.
Adversarial regression cases cover malformed paths, stale fingerprints, missing
design and changed evidence; comparative enterprise benchmarks remain pending.

## Local baseline and test outcome inspection

The successful SPEC CLI route registers the first canonical digest in shared
managed SQLite state at .specjam/runs/baselines.sqlite3. Subsequent Delivery
transitions and declared local BUILD adapter dispatches require a matching digest.
The built-in remote Devin adapter rejects declared BUILD until a trusted remote
binding exists. This covers built-in local dispatch including replay, but not
custom adapters or undeclared requests. Baselines are local, not authenticated;
a controlled re-baseline workflow is not yet implemented. Changed specifications
therefore block, rather than silently overwrite the baseline.

Run `specjam verify-junit path/to/report.xml` to inspect test outcomes without
trusting agent prose. The command rejects failures, empty/all-skipped reports,
DTD/entity declarations and oversized files. It is a standalone check, not yet
required by the VALIDATE gate, and cannot prove the report was produced by a
trusted test runner or corresponds to a particular commit.
No new human-authored feature artifacts are introduced.

## Controlled evolution and runtime checks

Use `specjam revise-spec --feature-dir <feature> --expected <old-sha256> --reason <reason>`
after editing the canonical Markdown. The revision uses an atomic compare-and-swap,
retains the previous document and requires revalidation. This is a local revision
operation, not authenticated human approval. Stale BUILD/VALIDATE fingerprints block.
Delivery CLI VALIDATE requires passing JUnit XML evidence linked to each requirement.
Reports may be shared between requirements; the links do not prove semantic coverage
or independently establish report provenance. JUnit is the initial supported format;
other evidence formats and non-code validation require a future generalized verifier.
SessionManager checks declared BUILD requests before dispatch. Runtime callers can
provide feature_dir and design_required when planning an increment; repository_root
is configured on SessionManager. Undeclared requests and adapters invoked outside
managed boundaries are not covered. Remote BUILD remains blocked pending binding.
No new mandatory human-authored artifacts are introduced.

## Adaptive evidence and signed specification provenance

For newly registered baselines, record the initial local Git HEAD. At validation,
compare the actual tracked and non-ignored untracked changes against that origin.
Only narrowly recognized documentation changes, fully linked in BUILD, may use
nonempty UTF-8 documentation evidence instead of JUnit. Unknown, mixed, and code
scope defaults to test evidence. Existing baselines without an origin also default
to test evidence. Known managed feature artifact paths are excluded from scope.
This is a conservative path heuristic, not semantic risk classification; ignored
files, Git trust and repository-specific executable documentation need additional
controls. Infrastructure/configuration still uses JUnit as the supported format.

Use `specjam verify-approval --feature-dir <feature> --commit <sha> --signer <fingerprint>`
to verify a signed Git commit containing the current canonical specification.
The operator must obtain the trusted GPG fingerprint and Git verification setup
independently. This is standalone provenance verification, not a mandatory approval
gate, identity registry or protection from a compromised local Git configuration.
No new mandatory human-authored feature artifacts or product profiles are added.

## Release assurance checkpoint

Operator-configured SPECJAM_TRUSTED_SIGNER and SPECJAM_APPROVAL_COMMIT are checked
at CLI SPEC/DESIGN/BUILD/VALIDATE, CLI revision, and registered BUILD dispatch.
Incomplete configuration fails closed; without either variable no cryptographic
approval is claimed. These are deployment trust inputs, not alternate product
profiles. They must be protected from agent mutation. Mandatory independent
identity policy across all installations remains unresolved.

RemoteBinding and require_remote_binding define a verifier contract for trusted
remote infrastructure. verify_local_checkout checks Git origin, HEAD and committed
specification digest locally; it does not attest the remote provider's checkout.
Devin BUILD remains blocked until a provider-side enforced checkout and trusted
attestation are available. Do not substitute a prompt instruction for that control.

DeliveryAcceptanceTests exercises context, spec, build, validate and tampered
report rejection through the real CLI. This is an automated acceptance fixture,
not certification of live agent execution, semantic requirement satisfaction or
enterprise production readiness.

Before release: verify CI, run actual small documentation and multi-increment
code features, assess elapsed time and manual steps, exercise real agent dispatch,
review threat model and approval trust boundaries, support consumer CI and
non-JUnit infrastructure evidence. Keep the existing artifact count unchanged.

## Unified Delivery consolidation

L0 is reserved for recognizable read-only intent; bounded changes use L1 Delivery,
ordinary features L2 Delivery, and critical or ambiguous work L3 Discovery then
Delivery. Classification is heuristic and not an authorization boundary. An explicit
Delivery graph always uses staged planning for L1/L2 and hierarchical planning for L3.
The scaffold uses exclusive creation and never rewrites existing feature artifacts.
The conditional design artifact is materialized with --design-required, giving
four initial Markdown files for ordinary work and five for design-required work.
Acceptance fixtures exercise a real local Git documentation change and the
conditional design gate. They are not live agent benchmarks. Remote dispatch,
trusted approval provisioning and authenticated test evidence remain release risks.


## Trusted dispatch boundary

Writable managed sessions require canonical Delivery BUILD identity, the registered
specification fingerprint, context and design preflight, and a trusted signed
specification commit. Configure SPECJAM_TRUSTED_SIGNER and SPECJAM_APPROVAL_COMMIT
outside agent-controlled requests. Missing configuration denies writable dispatch.
Read-only sessions need no signature. Risk classification is recorded but does
not yet waive signed approval for small writes: scope enforcement must precede
such a relaxation. Discovery, non-build Delivery and Postmortem runtime sessions
are advisory/read-only; authoring their artifacts requires a separate trusted
writer or operator. Existing arbitrary writable execution requests must migrate.

This is an application-level authorization check, not an OS security boundary.
The fingerprint identifies the request inspected at dispatch; the signature
approves the specification, not every command or repository change. Local state
and environment must be protected by the operator. Provider read-only enforcement,
restricted artifact authorship, remote attestation and trusted scope grants remain
future work. Devin writable dispatch remains blocked.


## Provider capability boundary

Built-in local dispatch accepts only the allowlisted Codex argv profile
(read-only or workspace-write after signed BUILD approval), and the Claude
profile with tools disabled for advisory sessions. Unknown profiles, extra
arguments and environment overrides fail before process creation. Devin
dispatch is temporarily blocked pending verified remote capability enforcement.
Custom adapters must be integrated through a separately trusted host boundary.
These checks validate configuration, not the installed binary, global provider
settings, network policy or actual OS confinement.

Prompt context is serialized as untrusted reference data; this reduces
instruction confusion but does not guarantee resistance to prompt injection.
Do not pass secrets to agents. Scoped artifact authorship and per-tool
authorization remain unresolved; read-only stages return proposals.


## Local integrity and audit

Route and session events are mirrored into adjacent hash-chained SQLite ledgers
while preserving the JSONL compatibility format. AuditLedger.verify accepts a
checkpoint (sequence and SHA-256) retained outside the workspace. A trusted
checkpoint detects history rewriting and truncation before that checkpoint.
Without external retention, a local attacker can recompute the chain.
Legacy JSONL history is not retroactively authenticated. The two stores are
not transactional as a pair; reconciliation and crash recovery remain pending.
Local execution outcomes include request/specification-bound stdout and stderr
fingerprints. These do not prove that requirement tests executed, bind a source
tree snapshot, or replace provider attestations. Skill resolution checks returned
identity, content hash and locked source/revision; signed publisher verification
and full attachment manifests are future work.


## Durable session coordination

SessionManager stores requests and lifecycle state in the repository-local
.specjam/state/sessions.sqlite3. SQLite transactions reserve dispatch before
calling the provider, serialize state updates and exclude concurrent writable
sessions managed by the same repository database. A lost provider response
leaves a durable uncertain reservation; automatic redispatch is prohibited.
The operator can inspect uncertain_dispatches() and reconcile_dispatch()
after independently verifying the provider identity. Reconciliation records
the external identity and reason. Local subprocess handles cannot yet be
reattached after restart. CLI direct execution and independent adapters do not
participate in the manager's writer reservation. State, external side effects
and audit projections are not one atomic transaction; exactly-once execution
is not guaranteed. The database includes request context, so protect it with
filesystem permissions; secret-pattern filtering is best effort.


## Operational controls

The optional telemetry extra installs the OpenTelemetry API. A configured host
SDK/exporter is required to export execution spans, counters and durations.
The instrumentation does not attach prompts, paths, credentials or agent output.
No collector or network service is required by default.

Execution duration is bounded by the smaller of the requested wait timeout and
the session policy duration. Provider startup/status/cancellation calls may
themselves block; this is not a hard wall-clock process deadline. Managed session
dispatch checks retry count before starting. Cost limits are post-execution
gates using reported Claude cost, not pre-spend guarantees; missing cost
telemetry fails a successful result when a cost budget is configured. Codex
cost and global token budgets are not yet supported.

Doctor now reports read-only inspection of durable session state, uncertain
dispatches, audit chains, approval configuration and installed provider
commands. It does not authenticate the installed binaries or externally retained
audit checkpoints, or repair corrupted state. Missing approval configuration
does not prevent advisory operation.


## Enterprise acceptance

Run `specjam assurance --target .` for a read-only report of known product
gaps and local operational checks. Exit 3 indicates NO_GO. Even when all
blockers are removed, the command returns REVIEW_REQUIRED and never grants
production authorization. See [Threat model](threat-model.md) for residual
risks. This is a diagnostic, not a certified security assessment or proof
of effectiveness against live providers.


## Governed artifact authorship

An advisory agent can return Markdown as a proposal. A trusted operator or
host reviews the content and runs the writer, not the agent. For example,
after scaffolding Discovery with slug initiative:

```bash
specjam artifact prepare --slug initiative --flow discovery --stage understand --name 01-problem.md < proposal.md
specjam artifact apply --slug initiative --flow discovery --stage understand --name 01-problem.md --expected OLD_SHA --proposed NEW_SHA < proposal.md
```

Proposal input can be piped directly; proposal.md is only an example and is
not a required artifact. Prepare validates scope and structure and returns
current and proposed byte hashes without writing. Apply requires those exact
hashes, excludes cooperative writers using an exclusive workspace lock, and
atomically replaces the existing artifact. The trusted caller's explicit apply
is the review boundary for artifact-only writes; no signature is required for
this operation. Signed BUILD dispatch and controlled baseline revision remain
unchanged. A stale lock after interruption requires operator reconciliation.
No automatic agent output application, authenticated operator identity, global
writer coordination or hostile filesystem isolation is claimed.

Postmortem's existing scaffold and canonical graph differ; only already
existing canonical artifacts are supported by this writer. Migration and
full provider integration remain separate work.


## Unified repository write coordination

Direct built-in writable execution (including CLI and replay), managed writable
sessions, and artifact apply share the same SQLite reservation database.
Managed local adapters consume a matching persisted dispatch reservation once;
repository mismatches fail before reservation. Direct execution retains its
reservation until a terminal result is collected (or confirmed startup
failure). Artifact apply releases its reservation after the operation.
An interrupted direct operation may retain its reservation indefinitely;
doctor reports its owner and kind. Never clear a reservation without verifying
that the corresponding process and its side effects are quiescent.

This coordinates cooperative built-in entry points in the same repository.
It does not restrict ordinary file edits, arbitrary custom adapters, Git
worktrees with independent state databases, subprocess descendants, or a hostile
local process. Install/update, scaffold, handoff and baseline operations are
not yet all coordinated. Approval still binds the specification rather than
a full execution scope. Recovery of direct reservations requires further work.


## Provider compatibility and acceptance

The runtime can prepare a reviewed artifact proposal from a successful
advisory execution using prepare_artifact_proposal. It checks the persisted
session and the adapter's observed outcome, then invokes the scoped writer
validation. Applying the proposal remains an explicit trusted host action.
Postmortem's canonical graph now uses the existing four scaffold documents;
synthesis reviews rather than overwrites them. Existing legacy incident
documents are not automatically migrated or deleted.

The isolated Codex benchmark supports the non-Git workspace flag only in
read-only mode. This is a profile compatibility fix, not a live provider
validation. Devin remote dispatch remains blocked: no independently verified
capability enforcement is available in the built-in adapter. Acceptance tests
use a simulated provider and do not certify real provider isolation.
