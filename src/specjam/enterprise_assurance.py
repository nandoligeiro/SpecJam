"""Conservative enterprise acceptance report; never grants production authorization."""
from __future__ import annotations

from .runtime_diagnostics import inspect_runtime


# These are known product-level gaps, not operator-overridable checkboxes.
# Remove a gap only when its implementation and adversarial acceptance evidence
# are reviewed in the codebase.
PRODUCTION_BLOCKERS = {
    "execution_boundary": "Built-in direct and managed writable dispatch share coordination; provider attestation, custom adapters and remaining mutation entry points are unresolved.",
    "artifact_authorship": "Operator-mediated artifact writes exist; automated integration, authenticated approval and proportional BUILD approval remain incomplete.",
    "remote_execution": "Devin dispatch remains blocked pending verified remote enforcement.",
    "audit_authenticity": "Local ledger and JSONL projection are not atomic; external checkpoint custody is required.",
    "evidence_authenticity": "Log fingerprints do not authenticate requirement test execution or source tree provenance.",
    "skill_trust": "Signed publisher verification and complete skill manifests are not enforced.",
    "recovery": "Local processes cannot be reattached after restart; uncertain side effects require reconciliation.",
    "resource_limits": "Hard process deadlines, live spending and global token limits are not guaranteed.",
    "empirical_validation": "Real provider adversarial tests and comparative workflow benchmarks are not established.",
}


def assess_enterprise(root):
    runtime = inspect_runtime(root)
    checks = {
        "local_state_integrity": runtime["healthy"],
        "no_uncertain_dispatch": runtime["sessions"]["uncertain"] == 0,
        "no_active_writer": runtime["sessions"]["writers"] == 0,
        "approval_configuration_present": runtime["approval_configured"],
        "local_provider_installed": any(runtime["providers"][name]["installed"]
                                        for name in ("codex", "claude")),
    }
    blockers = [{"id": key, "reason": reason} for key, reason in PRODUCTION_BLOCKERS.items()]
    blockers.extend({"id": key, "reason": "Local acceptance check not satisfied"}
                    for key, passed in checks.items() if not passed)
    return {"schema_version": 1, "production_decision": "NO_GO" if blockers else "REVIEW_REQUIRED",
            "production_authorized": False,
            "local_checks": checks, "blockers": blockers,
            "runtime": runtime, "scope": "local diagnostics and known product gaps"}
