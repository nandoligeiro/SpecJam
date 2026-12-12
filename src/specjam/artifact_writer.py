"""Operator-mediated artifact authoring; agents never receive write authority here."""
from __future__ import annotations

import hashlib
import os
import re
import stat
import tempfile
from importlib.resources import files
from pathlib import Path

from .graph_engine import load_graph
from .discovery import assess_discovery, SECTIONS, STAGES
from .specification import parse_markdown_spec, specification_digest
from .sanitization import ensure_safe_to_persist

MAX_BYTES = 256 * 1024


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("artifact must be a regular unlinked workspace file")
    with path.open("rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("artifact too large")
    return data


def _scope(root, slug, graph, stage, name):
    if graph not in ("discovery", "delivery", "postmortem"):
        raise ValueError("unknown flow")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", slug):
        raise ValueError("invalid workspace slug")
    canonical = load_graph(files("specjam.payload").joinpath("workspace/graphs", graph + "-graph.json"))
    if stage not in canonical.nodes or stage in canonical.terminal_stages:
        raise ValueError("unknown or terminal stage")
    allowed = canonical.nodes[stage].required_artifacts
    if graph == "discovery":
        allowed = (tuple(SECTIONS)[STAGES.index(stage)],)
    if name not in allowed:
        raise ValueError("artifact outside stage scope")
    work = root / ".specjam/work" / slug
    if work.resolve() != work or not work.is_dir():
        raise ValueError("unsafe or missing workspace")
    return work


def _validate(root, work, graph, stage, name, content):
    if not isinstance(content, str) or not content.strip() or "\x00" in content:
        raise ValueError("nonempty Markdown required")
    data = content.encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("artifact too large")
    ensure_safe_to_persist(content)
    if graph == "discovery":
        artifacts = {item: (content if item == name else _read(work / item).decode("utf-8"))
                     for item in tuple(SECTIONS)[:STAGES.index(stage)+1]}
        assess_discovery(stage, artifacts)
    elif graph == "delivery":
        if stage == "spec":
            specification_digest(parse_markdown_spec(content))
        elif stage in ("build", "validate"):
            from .delivery_assurance import assess_delivery
            spec = _read(work / "02-spec.md").decode("utf-8")
            build = content if stage == "build" else _read(work / "04-build.md").decode("utf-8")
            assess_delivery(spec, build, content if stage == "validate" else None, root,
                            require_test_outcomes=stage == "validate")
        elif stage == "context":
            if any(line.startswith(("Discovery source:", "Discovery SHA256:")) for line in
                   (content + "\n" + _read(work / name).decode("utf-8")).splitlines()):
                raise ValueError("linked Discovery context must be managed by handoff")
    if not any(line.strip() and not line.lstrip().startswith("#") for line in content.splitlines()):
        raise ValueError("artifact has no body")
    return data


def prepare(root, slug, graph, stage, name, content):
    root = Path(root).resolve()
    work = _scope(root, slug, graph, stage, name)
    old = _read(work / name)
    new = _validate(root, work, graph, stage, name, content)
    return {"graph": graph, "stage": stage, "slug": slug, "artifact": name,
            "expected_sha256": _hash(old), "proposed_sha256": _hash(new)}


def apply(root, slug, graph, stage, name, content, *, expected_sha256, proposed_sha256):
    """Apply an explicitly reviewed proposal with optimistic concurrency.

    The trusted caller must invoke this operation, not the advisory agent.
    Concurrent cooperative writers are excluded with an exclusive lock.
    This is not protection against a hostile process with host filesystem access.
    """
    root = Path(root).resolve()
    work = _scope(root, slug, graph, stage, name)
    path = work / name
    lock = work / ".artifact-write.lock"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    temporary = None
    try:
        report = prepare(root, slug, graph, stage, name, content)
        if report["expected_sha256"] != expected_sha256 or report["proposed_sha256"] != proposed_sha256:
            raise ValueError("artifact proposal changed; review again")
        if graph == "delivery" and stage == "spec":
            from .baseline import baseline
            try:
                registered = baseline(root, work)
            except ValueError as exc:
                if "not registered" not in str(exc).lower():
                    raise
            else:
                if registered != specification_digest(parse_markdown_spec(content)):
                    raise ValueError("registered specification must use controlled revision")
        with tempfile.NamedTemporaryFile(dir=work, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(content.encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, stat.S_IMODE(path.stat().st_mode))
        if _hash(_read(path)) != expected_sha256:
            raise ValueError("artifact changed during apply")
        os.replace(temporary, path)
        return report
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
