"""Conservative evidence policy derived from traced implementation paths."""
from pathlib import Path

_DOC_SUFFIXES = {".md", ".rst", ".txt"}
_DOC_NAMES = {"readme", "changelog", "license", "notice"}


def documentation_only(paths: set[str]) -> bool:
    """Only recognize explicit documentation paths, never configuration or code."""
    if not paths:
        return False
    for value in paths:
        path = Path(value)
        if path.is_absolute() or ".." in path.parts:
            return False
        if not ((path.parts[0] == "docs" and path.suffix.lower() in _DOC_SUFFIXES)
                or (len(path.parts) == 1 and path.stem.lower() in _DOC_NAMES
                    and path.suffix.lower() in _DOC_SUFFIXES)):
            return False
    return True


def verify_document(path: Path) -> None:
    with path.open("rb") as handle:
        raw = handle.read(2_000_001)
    if len(raw) > 2_000_000 or not raw.decode("utf-8").strip() or b"\x00" in raw:
        raise ValueError("documentation evidence must be nonempty UTF-8 text")
