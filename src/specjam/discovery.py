"""Problem-centric discovery: deterministic structural checks, not semantic proof."""
from __future__ import annotations

import hashlib
import json
from typing import Mapping

SECTIONS = {
    "01-problem.md": ("Purpose", "Problem", "Affected parties", "Expected outcome"),
    "02-investigation.md": ("Evidence", "Hypotheses", "Constraints", "Uncertainties"),
    "03-decision.md": ("Alternatives", "Trade-offs", "Decision", "Rationale", "Next steps"),
}
STAGES = ("understand", "investigate", "decide")


def sections(text: str, required: tuple[str, ...]) -> dict[str, str]:
    result: dict[str, str] = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            current = line[3:].strip()
            if current in result:
                raise ValueError(f"duplicate section: {current}")
            result[current] = ""
        elif line.startswith("# "):
            current = None
        elif current is not None and line:
            result[current] += ("\n" if result[current] else "") + line
    for name in required:
        if not result.get(name, "").strip():
            raise ValueError(f"missing content: {name}")
    return result


def assess_discovery(stage: str, artifacts: Mapping[str, str]) -> dict:
    if stage not in STAGES:
        raise ValueError("unknown discovery stage")
    parsed = {}
    for name in tuple(SECTIONS)[:STAGES.index(stage) + 1]:
        if name not in artifacts:
            raise ValueError(f"missing actual discovery artifact: {name}")
        parsed[name] = sections(artifacts[name], SECTIONS[name])
    result = {"discovery_sha256": hashlib.sha256(json.dumps(
        parsed, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")).hexdigest()}
    if stage == "decide":
        decision = parsed["03-decision.md"]["Decision"].strip().lower()
        if decision not in {"stop", "investigate", "deliver"}:
            raise ValueError("Decision must be stop, investigate, or deliver")
        result["decision"] = decision
    return result
