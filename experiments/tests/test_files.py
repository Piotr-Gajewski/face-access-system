import hashlib
import io
import urllib.request
from pathlib import Path

import pytest

from face_experiments.files import ChecksumError, fetch

CONTENT = b"dataset"
SHA256 = hashlib.sha256(CONTENT).hexdigest()
URL = "https://example.org/file"


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Serve CONTENT at any URL, without the network. Returns the requested URLs."""
    requests: list[str] = []

    def urlopen(url: str, timeout: float) -> io.BytesIO:
        requests.append(url)
        return io.BytesIO(CONTENT)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return requests


def test_file_is_downloaded_once(tmp_path: Path, served: list[str]) -> None:
    path = tmp_path / "new" / "file"

    fetch(URL, SHA256, path)
    fetch(URL, SHA256, path)

    assert path.read_bytes() == CONTENT
    assert served == [URL]


def test_download_with_other_content_does_not_become_the_file(
    tmp_path: Path, served: list[str]
) -> None:
    with pytest.raises(ChecksumError):
        fetch(URL, "0" * 64, tmp_path / "file")

    assert served == [URL]
    assert not (tmp_path / "file").exists()


def test_existing_file_with_other_content_is_not_replaced(
    tmp_path: Path, served: list[str]
) -> None:
    (tmp_path / "file").write_bytes(b"changed")

    with pytest.raises(ChecksumError):
        fetch(URL, SHA256, tmp_path / "file")

    assert served == []
    assert (tmp_path / "file").read_bytes() == b"changed"


def test_only_https_is_allowed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="https"):
        fetch("http://example.org/file", SHA256, tmp_path / "file")
