"""What a result was computed from: commit, library versions and machine."""

import platform
import subprocess
from importlib.metadata import version
from pathlib import Path

# The tree hashes stay the same after a squash merge, when the commit itself is not on main.
# Code only: a change to documentation next to it must not make the same code look different.
_SOURCES = ("libs/face-analysis/src", "experiments/src", "uv.lock")
_RESULTS = "experiments/results"
_LIBRARIES = ("numpy", "onnxruntime", "opencv-python-headless")


class DirtyTreeError(Exception):
    """The working tree has changes, so no commit describes the code that runs."""


def describe_code(repository: Path) -> dict[str, object]:
    """Return the commit of a clean working tree; changed result files are allowed."""
    changes = _git(repository, "status", "--porcelain", "--", ".", f":(exclude){_RESULTS}")
    if changes:
        raise DirtyTreeError(f"commit the changes before a run:\n{changes}")
    return {
        "commit": _git(repository, "rev-parse", "HEAD"),
        "sources": {path: _git(repository, "rev-parse", f"HEAD:{path}") for path in _SOURCES},
    }


def describe_environment() -> dict[str, object]:
    return {
        "python": platform.python_version(),
        "libraries": {name: version(name) for name in _LIBRARIES},
        "system": f"{platform.system()} {platform.machine()}",
        "processor": _processor(Path("/proc/cpuinfo")),
    }


def _processor(cpuinfo: Path) -> str:
    """Different processors may use different instructions and so round differently."""
    if cpuinfo.exists():
        for line in cpuinfo.read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()
    return platform.processor() or "unknown"


def _git(repository: Path, *arguments: str) -> str:
    result = subprocess.run(  # noqa: S603
        ["git", *arguments],  # noqa: S607
        cwd=repository,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()
