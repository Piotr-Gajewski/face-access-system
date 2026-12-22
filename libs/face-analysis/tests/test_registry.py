"""The model registry in docs/models agrees with the pins in models.py."""

import re
from pathlib import Path

import pytest

from face_analysis import models

REGISTRY = Path(__file__).resolve().parents[3] / "docs" / "models" / "README.md"
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")

type Entry = dict[str, str]


def read_registry(text: str) -> dict[str, Entry]:
    """Return the rows of the table under "## Registry", by model name.

    A cell with a link becomes its text, and the Source column its target.
    """
    found = re.search(r"^## Registry\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    if not found:
        raise ValueError("no section ## Registry")
    rows = [line for line in found.group(1).splitlines() if line.startswith("|")]
    if len(rows) < 3:
        raise ValueError("the registry has no table")
    header = _cells(rows[0])
    entries: dict[str, Entry] = {}
    for row in rows[2:]:
        cells = _cells(row)
        if len(cells) != len(header):
            raise ValueError(f"row with {len(cells)} cells, expected {len(header)}: {row}")
        entry = {column: _text(cell) for column, cell in zip(header, cells, strict=True)}
        source = LINK.search(dict(zip(header, cells, strict=True))["Source"])
        entry["Source"] = source.group(2) if source else ""
        entries[entry["Model"]] = entry
    return entries


def as_registered(model: models.Model) -> Entry:
    return {
        "Version": model.version,
        "SHA-256": model.sha256,
        "Licence": model.licence,
        "Source": model.url,
    }


def disagreements(entries: dict[str, Entry]) -> list[str]:
    in_code = {model.name: as_registered(model) for model in models.MODELS}
    problems = [f"{name}: in the registry, not in models.py" for name in entries.keys() - in_code]
    problems += [f"{name}: in models.py, not in the registry" for name in in_code.keys() - entries]
    for name in in_code.keys() & entries.keys():
        problems += [
            f"{name}: {column} is {entries[name][column]!r} in the registry, {value!r} in code"
            for column, value in in_code[name].items()
            if entries[name][column] != value
        ]
    return problems


def _cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def _text(cell: str) -> str:
    return LINK.sub(r"\1", cell).replace("`", "").strip()


def test_registry_and_models_py_agree() -> None:
    assert disagreements(read_registry(REGISTRY.read_text())) == []


def test_every_registry_row_records_licence_date_and_training_data() -> None:
    for name, entry in read_registry(REGISTRY.read_text()).items():
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", entry["Licence checked"]), name
        assert entry["Training data"], name


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("8f2383e4", "00000000", "YuNet: SHA-256"),
        ("| SFace | 2021dec |", "| SFace | 2022jan |", "SFace: Version"),
        ("[Apache-2.0]", "[MIT]", "SFace: Licence"),
        (
            "/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection",
            "/main/models/face_detection",
            "YuNet: Source",
        ),
        ("| Haar frontal face cascade |", "| Haar cascade |", "Haar cascade: in the registry"),
    ],
)
def test_a_change_on_one_side_only_is_found(old: str, new: str, problem: str) -> None:
    text = REGISTRY.read_text()
    assert old in text

    found = disagreements(read_registry(text.replace(old, new, 1)))

    assert any(line.startswith(problem) for line in found), found


def test_a_document_without_the_registry_section_is_an_error() -> None:
    with pytest.raises(ValueError, match="no section"):
        read_registry("# Model registry\n\nNothing yet.\n")


def test_a_registry_without_its_table_is_an_error() -> None:
    with pytest.raises(ValueError, match="no table"):
        read_registry("# Model registry\n\n## Registry\n\nNothing yet.\n")


def test_a_row_with_missing_cells_is_an_error() -> None:
    text = "## Registry\n\n| Model | Source |\n|---|---|\n| YuNet |\n"

    with pytest.raises(ValueError, match="1 cells, expected 2"):
        read_registry(text)
