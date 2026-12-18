import subprocess
from pathlib import Path

import pytest

from face_experiments import provenance


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    for name in ("libs/face-analysis/src/a.py", "experiments/src/b.py", "uv.lock"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    git(tmp_path, "init", "--quiet")
    commit(tmp_path)
    return tmp_path


def git(directory: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=directory, check=True, capture_output=True)  # noqa: S607


def commit(directory: Path) -> None:
    git(directory, "add", "--all")
    git(
        directory,
        *("-c", "user.name=Test", "-c", "user.email=test@example.org"),
        *("-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"),
        *("commit", "--quiet", "--message", "test"),
    )


def test_code_is_described_by_the_commit_and_its_sources(repository: Path) -> None:
    before = provenance.describe_code(repository)
    (repository / "README.md").write_text("new")
    commit(repository)
    after = provenance.describe_code(repository)

    assert before["commit"] != after["commit"]
    assert before["sources"] == after["sources"]


def test_documentation_next_to_the_code_does_not_change_its_sources(repository: Path) -> None:
    before = provenance.describe_code(repository)
    (repository / "libs" / "face-analysis" / "README.md").write_text("new")
    commit(repository)

    assert provenance.describe_code(repository)["sources"] == before["sources"]


def test_a_change_to_the_code_changes_its_sources(repository: Path) -> None:
    before = provenance.describe_code(repository)
    (repository / "libs" / "face-analysis" / "src" / "a.py").write_text("changed")
    commit(repository)

    after = provenance.describe_code(repository)["sources"]
    assert isinstance(after, dict)
    assert isinstance(before["sources"], dict)
    assert after["libs/face-analysis/src"] != before["sources"]["libs/face-analysis/src"]
    assert after["experiments/src"] == before["sources"]["experiments/src"]


def test_run_needs_a_clean_working_tree(repository: Path) -> None:
    (repository / "uv.lock").write_text("changed")

    with pytest.raises(provenance.DirtyTreeError, match=r"uv\.lock"):
        provenance.describe_code(repository)


def test_new_result_files_do_not_block_a_run(repository: Path) -> None:
    results = repository / "experiments" / "results"
    results.mkdir()
    (results / "result.json").write_text("{}")

    assert provenance.describe_code(repository)


def test_environment_names_libraries_and_processor(tmp_path: Path) -> None:
    environment = provenance.describe_environment()

    assert isinstance(environment["libraries"], dict)
    assert set(environment["libraries"]) == {"numpy", "onnxruntime", "opencv-python-headless"}
    (tmp_path / "cpuinfo").write_text("processor\t: 0\nmodel name\t: Test CPU: 3 GHz\n")
    assert provenance._processor(tmp_path / "cpuinfo") == "Test CPU: 3 GHz"
    assert provenance._processor(tmp_path / "missing")
