"""Inspect JUnit XML outcomes without executing commands or trusting prose."""
from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET


def verify_junit(path: Path) -> dict[str, int]:
    with path.open("rb") as handle:
        raw = handle.read(8_000_001)
    if len(raw) > 8_000_000:
        raise ValueError("JUnit report exceeds size limit")
    # Accept UTF-8 only so the DTD rejection cannot be bypassed with UTF-16.
    text = raw.decode("utf-8")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("DTD/entity declarations are not permitted")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("invalid JUnit XML") from exc
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("not a JUnit report")
    cases = list(root.iter("testcase"))
    failed = sum(any(child.tag in {"failure", "error"} for child in case) for case in cases)
    skipped = sum(any(child.tag == "skipped" for child in case) for case in cases)
    for suite in root.iter():
        if suite.tag in {"testsuite", "testsuites"}:
            for key in ("failures", "errors"):
                value = int(suite.get(key, "0"))
                if value != 0:
                    raise ValueError("JUnit report declares failed tests")
    if not cases or failed or skipped == len(cases):
        raise ValueError("JUnit report has failures or no executed passing cases")
    return {"tests": len(cases), "passed": len(cases) - failed - skipped,
            "failed": failed, "skipped": skipped}
