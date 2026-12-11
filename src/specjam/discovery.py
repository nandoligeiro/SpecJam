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


def read_discovery(root, source):
    from pathlib import Path
    root, source = Path(root).resolve(), Path(source).resolve()
    if not source.is_relative_to(root) or not source.is_dir():
        raise ValueError("Discovery must be inside repository")
    artifacts = {}
    for name in SECTIONS:
        path = source / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"missing or unsafe Discovery artifact: {name}")
        artifacts[name] = path.read_text(encoding="utf-8")
    return artifacts


def handoff(root, source, slug: str):
    """Create a Delivery context from a recorded, current DELIVER decision."""
    from pathlib import Path
    from .installer import scaffold_flow, FLOW_TEMPLATES
    from .graph_engine import TrailStore
    root, source = Path(root).resolve(), Path(source).resolve()
    artifacts = read_discovery(root, source)
    result = assess_discovery("decide", artifacts)
    if result["decision"] != "deliver":
        raise ValueError("only DELIVER decisions permit handoff")
    digest = result["discovery_sha256"]
    entries = TrailStore(root / ".specjam" / "runs" / "discovery.jsonl").read()
    if not any(e.get("stage") == "decide" and e.get("decision", {}).get("may_advance") is True
               and e.get("decision", {}).get("discovery_sha256") == digest
               and e.get("decision", {}).get("discovery_decision") == "deliver" for e in entries):
        raise ValueError("record the current DELIVER decision before handoff")
    target = scaffold_flow(root, "delivery", slug)
    if target == source:
        raise ValueError("Delivery requires a distinct slug")
    context = target / "01-context.md"
    relative = source.relative_to(root).as_posix()
    if "\n" in relative or "\r" in relative:
        raise ValueError("invalid Discovery path")
    body = (f"# Context\n\nDiscovery source: {relative}\nDiscovery SHA256: {digest}\n\n"
            + "\n\n".join(artifacts.values()) + "\n")
    existing = context.read_text(encoding="utf-8")
    if existing == body:
        return target
    if existing != FLOW_TEMPLATES["delivery"]["01-context.md"]:
        raise ValueError("existing Delivery context preserved; use a new slug")
    context.write_text(body, encoding="utf-8")
    return target


def verify_handoff(root, feature):
    """Validate linked upstream content at Delivery gates; direct Delivery remains valid."""
    from pathlib import Path
    root, feature = Path(root).resolve(), Path(feature).resolve()
    if not feature.is_relative_to(root):
        raise ValueError("Delivery must be inside repository")
    path = feature / "01-context.md"
    if not path.is_file() or path.is_symlink():
        raise ValueError("missing or unsafe Delivery context")
    text = path.read_text(encoding="utf-8")
    sources = [line.partition(": ")[2] for line in text.splitlines() if line.startswith("Discovery source:")]
    digests = [line.partition(": ")[2] for line in text.splitlines() if line.startswith("Discovery SHA256:")]
    if not sources and not digests:
        return
    if len(sources) != 1 or len(digests) != 1 or not sources[0]:
        raise ValueError("invalid Discovery handoff metadata")
    source = Path(sources[0])
    if source.is_absolute() or ".." in source.parts:
        raise ValueError("invalid Discovery source path")
    result = assess_discovery("decide", read_discovery(root, root / source))
    if result["decision"] != "deliver" or result["discovery_sha256"] != digests[0]:
        raise ValueError("Discovery decision changed; re-evaluate handoff")
