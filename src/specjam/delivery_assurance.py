"""Delivery assurance over existing Markdown artifacts and repository evidence."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .specification import parse_markdown_spec, specification_digest

_HASH = re.compile(r"[0-9a-f]{64}")
_ID = re.compile(r"REQ-[0-9]{3,}")


def _records(text: str, heading: str, width: int) -> tuple[str, list[list[str]]]:
    """Parse a single explicit machine-readable section; ignore narrative outside it."""
    digest = None
    active = False
    found = False
    rows: list[list[str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("Specification SHA256:"):
            if digest is not None:
                raise ValueError("duplicate specification fingerprint")
            digest = line.partition(":")[2].strip()
        if line.startswith("## "):
            active = line == heading
            if active:
                if found:
                    raise ValueError(f"duplicate {heading}")
                found = True
            continue
        if active and line:
            if not line.startswith("- "):
                raise ValueError(f"invalid record in {heading}")
            fields = [field.strip() for field in line[2:].split(" | ")]
            if len(fields) != width or not all(fields):
                raise ValueError(f"invalid record in {heading}")
            rows.append(fields)
    if digest is None or not _HASH.fullmatch(digest):
        raise ValueError("missing or invalid specification fingerprint")
    if not found or not rows:
        raise ValueError(f"missing records in {heading}")
    return digest, rows


def _file_digest(root: Path, relative: str) -> str:
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("evidence path must be repository-relative")
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError(f"evidence file unavailable: {relative}")
    with target.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def assess_delivery(spec: str, build: str, validation: str | None, root: Path, *, require_test_outcomes: bool = False, base_commit: str | None = None) -> dict:
    """Check trace coverage, specification drift and evidence file integrity.

    A pass proves declared links and byte-level integrity, not that tests ran,
    passed, or semantically satisfy the requirement.
    """
    root = root.resolve()
    document = parse_markdown_spec(spec)
    digest = specification_digest(document)
    required = {row["id"] for row in document["requirements"]}
    build_digest, links = _records(build, "## Traceability", 3)
    if build_digest != digest:
        raise ValueError("specification drift: BUILD references a different contract")
    linked: dict[str, set[str]] = {}
    for identifier, path, expected in links:
        if identifier not in required or not _ID.fullmatch(identifier):
            raise ValueError(f"unknown requirement: {identifier}")
        if not _HASH.fullmatch(expected) or _file_digest(root, path) != expected:
            raise ValueError(f"implementation evidence drift: {path}")
        linked.setdefault(identifier, set()).add(path)
    if required - linked.keys():
        raise ValueError("missing implementation links: " + ", ".join(sorted(required - linked.keys())))
    from .evidence_policy import evidence_policy, verify_document
    policy = evidence_policy(root, base_commit, set().union(*linked.values()))
    verified: set[str] = set()
    if validation is not None:
        validation_digest, evidence = _records(validation, "## Verification evidence", 3)
        if validation_digest != digest:
            raise ValueError("specification drift: VALIDATE references a different contract")
        passing: set[str] = set()
        for identifier, path, expected in evidence:
            if identifier not in required:
                raise ValueError(f"unknown requirement: {identifier}")
            if not _HASH.fullmatch(expected) or _file_digest(root, path) != expected:
                raise ValueError(f"validation evidence drift: {path}")
            verified.add(identifier)
            if require_test_outcomes and Path(path).suffix.lower() == ".xml":
                from .test_outcomes import verify_junit
                verify_junit((root / path).resolve())
                passing.add(identifier)
            elif require_test_outcomes and policy == "documentation" and path in linked[identifier]:
                verify_document((root / path).resolve())
                passing.add(identifier)
        if required - verified:
            raise ValueError("missing validation evidence: " + ", ".join(sorted(required - verified)))
        if require_test_outcomes and required - passing:
            raise ValueError("missing passing policy-compatible evidence: " + ", ".join(sorted(required - passing)))
    return {"specification_sha256": digest, "requirements": sorted(required),
            "linked_requirements": sorted(linked), "evidence_linked_requirements": sorted(verified), "evidence_policy": policy}


def collect_links(spec: str, links: dict[str, list[str]], root: Path, *, validation: bool = False) -> str:
    """Generate existing-artifact sections from explicit requirement/path links."""
    document = parse_markdown_spec(spec)
    digest = specification_digest(document)
    required = {row["id"] for row in document["requirements"]}
    if not isinstance(links, dict) or set(links) != required:
        raise ValueError("links must cover exactly the current requirement IDs")
    heading = "## Verification evidence" if validation else "## Traceability"
    rows = [f"Specification SHA256: {digest}", "", heading]
    for identifier in sorted(required):
        paths = links[identifier]
        if not isinstance(paths, list) or not paths or not all(isinstance(p, str) and p.strip() for p in paths):
            raise ValueError(f"missing file links for {identifier}")
        for path in sorted(set(paths)):
            if any(char in path for char in ("\n", "\r", "|")):
                raise ValueError("unsupported character in evidence path")
            rows.append(f"- {identifier} | {path} | {_file_digest(root.resolve(), path)}")
    return "\n".join(rows) + "\n"
