import hashlib
import tarfile
from pathlib import Path

import cv2
import numpy as np
import pytest

from face_experiments import lfw
from face_experiments.files import ChecksumError

TEN_FOLDS = """2\t1
Anna_A\t1\t2
Anna_A\t1\tBen_B\t3
Carl_C\t4\t5
Carl_C\t4\tDora_D\t1
"""
DEVELOPMENT = "1\nAnna_A\t1\t2\nAnna_A\t1\tBen_B\t3\n"


def write_dataset(root: Path) -> None:
    """A dataset of noise images with the layout of LFW, packed like the original."""
    source = root / "source" / "lfw"
    rng = np.random.default_rng(0)
    for person, number in [("Anna_A", 1), ("Anna_A", 2), ("Ben_B", 3)]:
        path = source / lfw.ImageId(person, number).relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), rng.integers(0, 256, (20, 20, 3), dtype=np.uint8))
    with tarfile.open(root / "lfw.tgz", "w:gz") as archive:
        archive.add(source, arcname="lfw")


def test_ten_folds() -> None:
    pairs = lfw.parse_ten_folds(TEN_FOLDS)

    assert [(pair.fold, pair.same_person) for pair in pairs] == [
        (0, True),
        (0, False),
        (1, True),
        (1, False),
    ]
    assert pairs[1].second == lfw.ImageId("Ben_B", 3)


def test_image_path_has_a_four_digit_number() -> None:
    assert lfw.ImageId("Anna_A", 12).relative_path == Path("Anna_A/Anna_A_0012.jpg")


def test_person_in_two_folds_is_rejected() -> None:
    with pytest.raises(ValueError, match="more than one fold"):
        lfw.parse_ten_folds(TEN_FOLDS.replace("Dora_D", "Ben_B"))


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("2\t1\nAnna_A\t1\t2\n", "expected 4 pairs, got 1"),
        (TEN_FOLDS.replace("Anna_A\t1\t2", "Anna_A\t1"), "invalid same pair"),
        (TEN_FOLDS.replace("Anna_A\t1\tBen_B\t3", "Anna_A\t1\t2"), "invalid different pair"),
        (TEN_FOLDS.replace("Ben_B", "Anna_A"), "invalid different pair"),
    ],
)
def test_invalid_pair_list_is_rejected(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        lfw.parse_ten_folds(text)


def test_development_view_has_the_training_and_the_test_part(tmp_path: Path) -> None:
    (tmp_path / "pairsDevTrain.txt").write_text(DEVELOPMENT)
    (tmp_path / "pairsDevTest.txt").write_text(DEVELOPMENT.replace("Anna_A", "Carl_C"))
    (tmp_path / "pairs.txt").write_text(TEN_FOLDS)

    development = lfw.load_pairs(tmp_path, "development")

    assert [(pair.fold, pair.first.person) for pair in development] == [
        (0, "Anna_A"),
        (0, "Anna_A"),
        (1, "Carl_C"),
        (1, "Carl_C"),
    ]
    assert len(lfw.load_pairs(tmp_path, "ten-folds")) == 4
    with pytest.raises(ValueError, match="expected 2 pairs"):
        lfw.parse_development("1\nAnna_A\t1\t2\n", fold=0)


def test_prepare_unpacks_once_and_keeps_the_archive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_dataset(tmp_path)
    checksum = hashlib.sha256((tmp_path / "lfw.tgz").read_bytes()).hexdigest()
    archive = lfw.DatasetFile("lfw.tgz", "https://example.org/lfw.tgz", checksum)
    monkeypatch.setattr(lfw, "ARCHIVE", archive)
    monkeypatch.setattr(lfw, "FILES", (archive,))
    monkeypatch.setattr(lfw, "IMAGE_COUNT", 3)

    lfw.prepare(tmp_path)
    lfw.prepare(tmp_path)

    assert (tmp_path / "lfw.tgz").exists()
    assert not (tmp_path / "unpacking").exists()
    assert lfw.read_image(tmp_path, lfw.ImageId("Ben_B", 3)).shape == (20, 20, 3)
    before = lfw.images_checksum(tmp_path)
    path = tmp_path / "lfw" / lfw.ImageId("Ben_B", 3).relative_path
    path.write_bytes(path.read_bytes() + b"!")
    assert lfw.images_checksum(tmp_path) != before

    (tmp_path / "lfw.tgz").write_bytes(b"other")
    with pytest.raises(ChecksumError):
        lfw.prepare(tmp_path)


def test_missing_images_are_reported(tmp_path: Path) -> None:
    (tmp_path / "lfw").mkdir()

    with pytest.raises(ValueError, match="cannot read"):
        lfw.read_image(tmp_path, lfw.ImageId("Anna_A", 1))
    with pytest.raises(ValueError, match="expected 13233 images"):
        lfw.images_checksum(tmp_path)
