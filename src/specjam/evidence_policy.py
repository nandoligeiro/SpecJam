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
        if not path.parts or path.is_absolute() or ".." in path.parts or "\\" in value:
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


def changed_paths(root: Path, base: str) -> set[str]:
    """Compare current workspace against a full Git commit, including untracked paths."""
    import re
    import subprocess
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("base commit must be a full Git SHA")
    def git(*args):
        result = subprocess.run(["git", "-C", str(root), *args], check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        return result.stdout
    if Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() != root.resolve():
        raise ValueError("repository root must be the Git worktree root")
    git("cat-file", "-e", base + "^{commit}")
    raw = git("diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", base, "--")
    raw += git("ls-files", "--others", "--exclude-standard", "-z")
    return {item.decode("utf-8") for item in raw.split(b"\x00") if item}


def evidence_policy(root: Path, base: str | None, linked: set[str]) -> str:
    """Fail conservative when change scope cannot be established."""
    if base is None:
        return "test"
    import subprocess
    try:
        changes = changed_paths(root, base)
    except (OSError, ValueError, subprocess.SubprocessError):
        return "test"
    # Ignore only known SpecJam-managed workflow artifacts, never arbitrary source.
    managed = {"01-context.md", "02-spec.md", "03-design.md", "04-build.md", "05-validate.md"}
    changes = {name for name in changes if not (
        len(Path(name).parts) == 4 and Path(name).parts[:2] == (".specjam", "work")
        and Path(name).name in managed
    )}
    if documentation_only(changes) and documentation_only(linked) and changes <= linked:
        return "documentation"
    return "test"
