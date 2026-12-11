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
