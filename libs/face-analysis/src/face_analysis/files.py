"""Downloads checked against a known SHA-256 checksum."""

import hashlib
import shutil
import urllib.request
from pathlib import Path


class ChecksumError(Exception):
    """A file does not have the expected content."""


def sha256_of(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(url: str, sha256: str, path: Path) -> None:
    """Make sure that ``path`` has the expected content; download it if it does not exist.

    An existing file with other content is an error and is left as it is.
    """
    if not path.exists():
        if not url.startswith("https://"):
            raise ValueError(f"only https downloads are allowed: {url}")
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        with (
            urllib.request.urlopen(url, timeout=60) as response,  # noqa: S310
            partial.open("wb") as file,
        ):
            shutil.copyfileobj(response, file)
        _verify(partial, sha256)
        partial.replace(path)
    _verify(path, sha256)


def _verify(path: Path, expected: str) -> None:
    actual = sha256_of(path)
    if actual != expected:
        raise ChecksumError(f"checksum mismatch for {path}: expected {expected}, got {actual}")
