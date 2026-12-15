"""Labeled Faces in the Wild (LFW): download, official pairs and images.

The original images are used, not the funneled (aligned) ones, because the door reader has no such
step. The files are the ones scikit-learn downloads, with the same checksums; its
``fetch_lfw_pairs`` is not used, because it loads all images at once and deletes the archive.
"""

import hashlib
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import cv2
import numpy as np

from face_analysis.images import BgrImage
from face_experiments.files import fetch

IMAGE_SIZE = 250
IMAGE_COUNT = 13233


@dataclass(frozen=True)
class DatasetFile:
    filename: str
    url: str
    sha256: str


# URLs and checksums: scikit-learn, sklearn/datasets/_lfw.py
ARCHIVE = DatasetFile(
    "lfw.tgz",
    "https://ndownloader.figshare.com/files/5976018",
    "055f7d9c632d7370e6fb4afc7468d40f970c34a80d4c6f50ffec63f5a8d536c0",
)
DEV_TRAIN = DatasetFile(
    "pairsDevTrain.txt",
    "https://ndownloader.figshare.com/files/5976012",
    "1d454dada7dfeca0e7eab6f65dc4e97a6312d44cf142207be28d688be92aabfa",
)
DEV_TEST = DatasetFile(
    "pairsDevTest.txt",
    "https://ndownloader.figshare.com/files/5976009",
    "7cb06600ea8b2814ac26e946201cdb304296262aad67d046a16a7ec85d0ff87c",
)
TEN_FOLDS = DatasetFile(
    "pairs.txt",
    "https://ndownloader.figshare.com/files/5976006",
    "ea42330c62c92989f9d7c03237ed5d591365e89b3e649747777b70e692dc1592",
)
FILES = (ARCHIVE, DEV_TRAIN, DEV_TEST, TEN_FOLDS)

# View 1 is for choosing a method, view 2 only for the final result (LFW report, section III)
type View = Literal["development", "ten-folds"]


@dataclass(frozen=True, order=True)
class ImageId:
    person: str
    number: int

    @property
    def relative_path(self) -> Path:
        return Path(self.person) / f"{self.person}_{self.number:04d}.jpg"


@dataclass(frozen=True)
class Pair:
    fold: int
    first: ImageId
    second: ImageId

    @property
    def same_person(self) -> bool:
        return self.first.person == self.second.person


def prepare(root: Path) -> None:
    """Download LFW into ``root``, verify the checksums and unpack the images.

    The archive is kept, because the official site is down.
    """
    for file in FILES:
        fetch(file.url, file.sha256, root / file.filename)
    images = root / "lfw"
    if not images.exists():
        unpacking = root / "unpacking"
        with tarfile.open(root / ARCHIVE.filename, "r:gz") as archive:
            archive.extractall(unpacking, filter="data")
        (unpacking / "lfw").replace(images)
        unpacking.rmdir()


def load_pairs(root: Path, view: View) -> list[Pair]:
    """Read the official pairs of a view.

    Folds of the ten-fold view are numbered 0-9. In the development view, fold 0 is the training
    part and fold 1 the test part.
    """
    if view == "ten-folds":
        return parse_ten_folds((root / TEN_FOLDS.filename).read_text(encoding="utf-8"))
    return [
        pair
        for fold, file in enumerate((DEV_TRAIN, DEV_TEST))
        for pair in parse_development((root / file.filename).read_text(encoding="utf-8"), fold=fold)
    ]


def parse_ten_folds(text: str) -> list[Pair]:
    """Parse ``pairs.txt``: the numbers of folds and pairs, then in each fold same before different."""
    header, *lines = text.splitlines()
    folds, per_class = (int(value) for value in header.split())
    if len(lines) != folds * 2 * per_class:
        raise ValueError(f"expected {folds * 2 * per_class} pairs, got {len(lines)}")
    pairs = [
        _parse_pair(line, fold=index // (2 * per_class), same=index % (2 * per_class) < per_class)
        for index, line in enumerate(lines)
    ]
    _require_disjoint_folds(pairs)
    return pairs


def parse_development(text: str, *, fold: int) -> list[Pair]:
    """Parse ``pairsDev*.txt``: the number of pairs of each kind, then same before different."""
    header, *lines = text.splitlines()
    per_class = int(header)
    if len(lines) != 2 * per_class:
        raise ValueError(f"expected {2 * per_class} pairs, got {len(lines)}")
    return [
        _parse_pair(line, fold=fold, same=index < per_class) for index, line in enumerate(lines)
    ]


def _parse_pair(line: str, *, fold: int, same: bool) -> Pair:
    fields = line.split("\t")
    if same and len(fields) == 3:
        person, first, second = fields
        return Pair(fold, ImageId(person, int(first)), ImageId(person, int(second)))
    if not same and len(fields) == 4:
        pair = Pair(fold, ImageId(fields[0], int(fields[1])), ImageId(fields[2], int(fields[3])))
        if not pair.same_person:
            return pair
    raise ValueError(f"invalid {'same' if same else 'different'} pair: {line!r}")


def _require_disjoint_folds(pairs: list[Pair]) -> None:
    """The threshold for a fold must not come from pairs with the same people."""
    fold_of: dict[str, int] = {}
    for pair in pairs:
        for image in (pair.first, pair.second):
            if fold_of.setdefault(image.person, pair.fold) != pair.fold:
                raise ValueError("a person appears in more than one fold")


def read_image(root: Path, image: ImageId) -> BgrImage:
    path = root / "lfw" / image.relative_path
    pixels = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if pixels is None:
        raise ValueError(f"cannot read {path}")
    return np.asarray(pixels, dtype=np.uint8)


def images_checksum(root: Path) -> str:
    """Return one checksum of all unpacked images: of their sorted paths and contents."""
    images = root / "lfw"
    paths = sorted(images.glob("*/*.jpg"))
    if len(paths) != IMAGE_COUNT:
        raise ValueError(f"expected {IMAGE_COUNT} images in {images}, got {len(paths)}")
    digest = hashlib.sha256()
    for path in paths:
        digest.update(f"{path.relative_to(images).as_posix()}\0".encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()
