"""Deterministic requirement-level change impact analysis."""
from __future__ import annotations

from .specification import parse_markdown_spec, specification_digest


def analyze_impact(before: str, after: str) -> dict:
    old, new = parse_markdown_spec(before), parse_markdown_spec(after)
    old_digest, new_digest = specification_digest(old), specification_digest(new)
    if old["feature_id"] != new["feature_id"]:
        raise ValueError("cannot compare different feature identities")
    a = {r["id"]: r for r in old["requirements"]}
    b = {r["id"]: r for r in new["requirements"]}
    added = sorted(b.keys() - a.keys())
    removed = sorted(a.keys() - b.keys())
    changed = sorted(key for key in a.keys() & b.keys() if a[key] != b[key])
    objective_changed = old["objective"] != new["objective"]
    revalidate = sorted(b if objective_changed else set(added + changed))
    return {"before_sha256": old_digest, "after_sha256": new_digest,
            "added": added, "removed": removed, "changed": changed,
            "objective_changed": objective_changed, "revalidate": revalidate,
            "review_required": bool(removed or changed or objective_changed)}
