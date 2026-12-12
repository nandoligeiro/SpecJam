"""Preflight checks for governed Delivery execution.

This is an application-level guard, not an operating-system sandbox.
"""
from __future__ import annotations

from pathlib import Path

from .specification import parse_markdown_spec, specification_digest


def authorize_delivery_build(metadata: dict, repository_root: Path) -> str | None:
    """Validate the current feature before a declared Delivery BUILD session."""
    if metadata.get("graph") != "delivery" or metadata.get("stage") != "build":
        return None
    root = repository_root.resolve()
    feature = metadata.get("feature_dir")
    if not isinstance(feature, str) or not feature.strip():
        raise ValueError("Delivery BUILD requires feature_dir")
    directory = (root / feature).resolve()
    if not directory.is_relative_to(root) or not directory.is_dir():
        raise ValueError("feature directory must be inside repository")
    for name in ("01-context.md", "02-spec.md"):
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"missing required artifact: {name}")
    if not (directory / "01-context.md").read_text(encoding="utf-8").strip():
        raise ValueError("context must not be empty")
    digest = specification_digest(parse_markdown_spec((directory / "02-spec.md").read_text(encoding="utf-8")))
    expected = metadata.get("specification_sha256")
    if not isinstance(expected, str) or expected != digest:
        raise ValueError("BUILD requires the current specification fingerprint")
    design_required = metadata.get("design_required")
    if type(design_required) is not bool:
        raise ValueError("BUILD requires an explicit design decision")
    if design_required:
        path = directory / "03-design.md"
        if path.is_symlink() or not path.is_file() or not path.read_text(encoding="utf-8").strip():
            raise ValueError("required design artifact is unavailable")
    return digest


def authorize_registered_build(metadata: dict, repository_root: Path) -> str | None:
    """Require a locally registered baseline at governed dispatch boundaries."""
    digest = authorize_delivery_build(metadata, repository_root)
    if digest is not None:
        from .baseline import baseline
        feature = repository_root / metadata["feature_dir"]
        if baseline(repository_root, feature) != digest:
            raise ValueError("specification changed during authorization")
        from .discovery import verify_handoff
        verify_handoff(repository_root, feature)
        from .approval import enforce_operator_approval
        enforce_operator_approval(repository_root, feature)
    return digest


def authorize_session(request, repository_root: Path) -> dict:
    """Fail closed for writable managed sessions, regardless of declared metadata.

    Unmanaged writable sessions are rejected as well: callers must explicitly
    use a read-only request or register a governed Delivery build. This is
    dispatch policy, not isolation from a hostile local process.
    """
    from .classification import classify_request
    from .execution import request_to_dict
    import hashlib
    import json
    metadata = dict(request.metadata)
    root = Path(repository_root).resolve()
    if type(request.policy.read_only) is not bool:
        raise ValueError("read_only must be boolean")
    graph, stage = metadata.get("graph"), metadata.get("stage")
    if (graph is not None and not isinstance(graph, str)) or (stage is not None and not isinstance(stage, str)):
        raise ValueError("graph and stage must be strings")
    if (graph is None) != (stage is None):
        raise ValueError("incomplete graph/stage identity")
    if graph is None and request.role.startswith("review:"):
        raise ValueError("reviewer requires canonical graph identity")
    if graph is not None:
        from importlib.resources import files
        from .graph_engine import load_graph
        if graph not in {"delivery", "discovery", "postmortem"}:
            raise ValueError("unknown governed graph")
        canonical = load_graph(files("specjam.payload").joinpath("workspace/graphs", graph + "-graph.json"))
        if stage not in canonical.nodes or stage in canonical.terminal_stages:
            raise ValueError("unknown or terminal execution stage")
        node = canonical.nodes[stage]
        if request.role.startswith("review:"):
            if not request.policy.read_only or not any(
                request.role == "review:" + reviewer.role and request.agent == reviewer.agent
                for reviewer in node.subagents
            ):
                raise ValueError("invalid reviewer scope")
        elif request.agent != node.agent:
            raise ValueError("agent does not match canonical stage")
    risk = None
    approval = None
    digest = None
    if not request.policy.read_only:
        if (graph, stage) != ("delivery", "build") or request.role != "implementation":
            raise ValueError("writable execution requires governed Delivery BUILD")
        digest = authorize_registered_build(metadata, root)
        from .approval import enforce_operator_approval
        feature = root / metadata["feature_dir"]
        spec = (feature / "02-spec.md").read_text(encoding="utf-8")
        risk = classify_request(request.objective + "\n" + spec).level
        # All writable dispatches require a signed approval until a trusted
        # scope enforcement mechanism can distinguish low-risk writes.
        approval = enforce_operator_approval(root, feature, required=True)
    payload = request_to_dict(request)
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                            separators=(",", ":")).encode("utf-8")).hexdigest()
    return {"request_sha256": fingerprint, "specification_sha256": digest,
            "read_only": request.policy.read_only, "risk_level": risk, "approval": approval}
