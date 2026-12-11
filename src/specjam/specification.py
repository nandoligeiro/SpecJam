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


def parse_markdown_spec(text: str) -> dict[str, Any]:
    """Read the single authoritative contract from the existing Markdown artifact.

    The spec uses one level-two Objective heading and one level-two heading per
    requirement. Each requirement contains Kind, Source and Acceptance criteria.
    Unexpected sections are rejected instead of silently dropping requirements.
    """
    document: dict[str, Any] = {"schema_version": 1, "requirements": []}
    current: dict[str, Any] | None = None
    section = ""
    seen_fields: set[str] = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            if "feature_id" in document:
                raise ValueError("duplicate feature heading")
            document["feature_id"] = line[2:].strip()
        elif line.startswith("## "):
            current = None
            section = line[3:].strip()
            seen_fields = set()
            if section == "Objective":
                if "objective" in document:
                    raise ValueError("duplicate Objective")
                document["objective"] = ""
            elif section.startswith("REQ-"):
                identifier, separator, statement = section.partition(" — ")
                if not separator:
                    raise ValueError("requirement heading must be REQ-NNN — statement")
                current = {"id": identifier, "statement": statement, "acceptance_criteria": []}
                document["requirements"].append(current)
            else:
                raise ValueError(f"unsupported section: {section}")
        elif current is not None:
            if line.startswith("- "):
                if "acceptance_criteria" not in seen_fields:
                    raise ValueError("acceptance criterion must follow Acceptance criteria:")
                current["acceptance_criteria"].append(line[2:].strip())
            else:
                label, separator, value = line.partition(":")
                key = {"Kind": "kind", "Source": "source", "Acceptance criteria": "acceptance_criteria"}.get(label)
                if not separator or key is None or key in seen_fields:
                    raise ValueError(f"invalid or duplicate requirement field: {line}")
                seen_fields.add(key)
                if key == "acceptance_criteria":
                    if value.strip():
                        raise ValueError("Acceptance criteria: must be followed by bullets")
                else:
                    current[key] = value.strip()
        elif section == "Objective":
            document["objective"] = (document["objective"] + " " + line).strip()
        else:
            raise ValueError(f"unexpected content: {line}")
    return document


def main(argv: list[str] | None = None) -> int:
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        text = args.path.read_text(encoding="utf-8")
        document = parse_markdown_spec(text) if args.path.suffix.lower() == ".md" else json.loads(text)
        errors = validate_spec(document)
        digest = None if errors else specification_digest(document)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        errors = [str(exc)]
        digest = None
    print(json.dumps({"valid": not errors, "errors": errors, "sha256": digest}))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
