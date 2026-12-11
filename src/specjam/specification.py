"""Deterministic structural specification validation (no model or network)."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

_ID = re.compile(r"REQ-[0-9]{3,}$")


def validate_spec(document: Any) -> list[str]:
    """Return actionable violations; an empty list denotes structural validity only."""
    if not isinstance(document, dict):
        return ["specification must be an object"]
    errors: list[str] = []
    if type(document.get("schema_version")) is not int or document["schema_version"] != 1:
        errors.append("schema_version must be 1")
    for key in ("feature_id", "objective"):
        if not isinstance(document.get(key), str) or not document[key].strip():
            errors.append(f"{key} must be non-empty text")
    requirements = document.get("requirements")
    if not isinstance(requirements, list) or not requirements:
        return errors + ["requirements must be a non-empty array"]
    seen: set[str] = set()
    for index, requirement in enumerate(requirements):
        prefix = f"requirements[{index}]"
        if not isinstance(requirement, dict):
            errors.append(f"{prefix} must be an object")
            continue
        identifier = requirement.get("id")
        if not isinstance(identifier, str) or not _ID.fullmatch(identifier):
            errors.append(f"{prefix}.id must match REQ-NNN")
        elif identifier in seen:
            errors.append(f"{prefix}.id duplicates {identifier}")
        else:
            seen.add(identifier)
        if requirement.get("kind") not in ("functional", "quality", "constraint"):
            errors.append(f"{prefix}.kind is invalid")
        for key in ("statement", "source"):
            if not isinstance(requirement.get(key), str) or not requirement[key].strip():
                errors.append(f"{prefix}.{key} must be non-empty text")
        criteria = requirement.get("acceptance_criteria")
        if not isinstance(criteria, list) or not criteria or any(
            not isinstance(item, str) or not item.strip() for item in criteria
        ):
            errors.append(f"{prefix}.acceptance_criteria must contain non-empty text")
    return errors


def specification_digest(document: Any) -> str:
    """Hash a structurally valid specification using canonical JSON serialization."""
    errors = validate_spec(document)
    if errors:
        raise ValueError("; ".join(errors))
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def main(argv: list[str] | None = None) -> int:
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        document = json.loads(args.path.read_text(encoding="utf-8"))
        errors = validate_spec(document)
        digest = None if errors else specification_digest(document)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        errors = [str(exc)]
        digest = None
    print(json.dumps({"valid": not errors, "errors": errors, "sha256": digest}))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
