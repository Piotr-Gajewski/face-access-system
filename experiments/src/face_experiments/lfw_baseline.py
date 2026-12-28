"""Recognition baseline: variants K (LBP) and S (SFace) on LFW.

Protocol and commands: experiments/lfw-baseline.md.
"""

import argparse
import csv
import json
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2

from face_analysis import lbp, sface
from face_analysis import models as model_files
from face_analysis.detection import Face, FaceDetector, HaarDetector, YuNetDetector
from face_analysis.images import BgrImage, Template
from face_analysis.models import HAAR_FRONTAL_FACE, SFACE, YUNET
from face_experiments import lfw
from face_experiments.evaluation import Settings, make_scores, summarize
from face_experiments.provenance import describe_code, describe_environment

REPOSITORY = Path(__file__).resolve().parents[3]
RESULTS = REPOSITORY / "experiments" / "results"
DATA = Path.home() / "data"

SETTINGS = Settings(target_fmrs=(0.01, 0.001), replicates=2000, seed=20261215)
# OpenCV's default, fixed by the protocol; the default of face-analysis may change (#121)
YUNET_SCORE_THRESHOLD = 0.9

type Distance = Callable[[Template, Template], float]


@dataclass(frozen=True)
class Variant:
    """A detector and the template it leads to."""

    name: str
    detector: FaceDetector
    template: Callable[[BgrImage, Face], Template]


@dataclass(frozen=True)
class Extraction:
    templates: dict[lfw.ImageId, Template]
    not_detected: list[lfw.ImageId]
    several_faces: int


def central_face(faces: Sequence[Face], image: BgrImage) -> Face | None:
    """Return the face nearest to the centre, because the name in LFW belongs to that one."""
    height, width = image.shape[:2]

    def distance(face: Face) -> float:
        x, y = face.center
        return math.hypot(x - width / 2, y - height / 2)

    return min(faces, key=distance, default=None)


def extract(
    variant: Variant, images: Iterable[lfw.ImageId], read: Callable[[lfw.ImageId], BgrImage]
) -> Extraction:
    """Compute the templates. They stay in memory: a face template is biometric data."""
    templates: dict[lfw.ImageId, Template] = {}
    not_detected: list[lfw.ImageId] = []
    several = 0
    for image in images:
        pixels = read(image)
        faces = variant.detector.detect(pixels)
        several += len(faces) > 1
        face = central_face(faces, pixels)
        if face is None:
            not_detected.append(image)
        else:
            templates[image] = variant.template(pixels, face)
    return Extraction(templates, not_detected, several)


def pair_distances(
    pairs: Iterable[lfw.Pair], templates: Mapping[lfw.ImageId, Template], distance: Distance
) -> list[float]:
    """Return the distance of each pair, or NaN when a face was not detected in either image."""
    return [
        distance(templates[pair.first], templates[pair.second])
        if pair.first in templates and pair.second in templates
        else math.nan
        for pair in pairs
    ]


def variant_k() -> Variant:
    return Variant(
        "K",
        HaarDetector(),
        lambda image, face: lbp.lbp_template(lbp.crop_face(image, face)),
    )


def s_template(model: sface.EmbeddingModel) -> Callable[[BgrImage, Face], Template]:
    """Return the template of variant S: alignment on the landmarks, then SFace."""

    def template(image: BgrImage, face: Face) -> Template:
        if face.landmarks is None:
            raise ValueError("SFace needs landmarks")
        return sface.sface_template(model, sface.align_face(image, face.landmarks))

    return template


def variant_s(model_directory: Path) -> Variant:
    return Variant(
        "S",
        YuNetDetector(model_directory, score_threshold=YUNET_SCORE_THRESHOLD),
        s_template(sface.load_sface(model_directory)),
    )


def evaluate(
    pairs: Sequence[lfw.Pair],
    read: Callable[[lfw.ImageId], BgrImage],
    variants: Mapping[str, tuple[Variant, Mapping[str, Distance]]],
    settings: Settings,
) -> tuple[dict[str, object], dict[str, list[lfw.ImageId]]]:
    """Return the results, and for each variant the images without a detected face."""
    images = sorted({image for pair in pairs for image in (pair.first, pair.second)})
    detection: dict[str, object] = {}
    not_detected: dict[str, list[lfw.ImageId]] = {}
    methods = {}
    for name, (variant, distances) in variants.items():
        extraction = extract(variant, images, read)
        not_detected[name] = extraction.not_detected
        for distance_name, distance in distances.items():
            methods[f"{name} {distance_name}"] = make_scores(
                pairs, pair_distances(pairs, extraction.templates, distance)
            )
        missing = len(extraction.not_detected)
        detection[name] = {
            "images": len(images),
            "no_face_detected": missing,
            "no_face_detected_share": missing / len(images),
            "several_faces_detected": extraction.several_faces,
            "pairs_not_compared": sum(
                pair.first not in extraction.templates or pair.second not in extraction.templates
                for pair in pairs
            ),
        }
    return {"detection": detection, "recognition": summarize(pairs, methods, settings)}, (
        not_detected
    )


def run(view: lfw.View, lfw_root: Path, model_directory: Path, work_directory: Path) -> Path:
    """Evaluate a view and write the result file. Returns its path."""
    code = describe_code(REPOSITORY)
    # Parallel detection may collect candidates in a different order, which changes their grouping
    cv2.setNumThreads(1)
    measures: dict[str, Distance] = {
        "hellinger": lbp.hellinger_distance,
        "chi-square": lbp.chi_square_distance,
    }
    variants: dict[str, tuple[Variant, Mapping[str, Distance]]] = {"K": (variant_k(), measures)}
    if view == "ten-folds":
        variants["S"] = (variant_s(model_directory), {"cosine": sface.cosine_distance})
    pairs = lfw.load_pairs(lfw_root, view)
    results, not_detected = evaluate(
        pairs, lambda image: lfw.read_image(lfw_root, image), variants, SETTINGS
    )
    models: dict[str, object] = {"K": {HAAR_FRONTAL_FACE.filename: asdict(HAAR_FRONTAL_FACE)}}
    if "S" in variants:
        models["S"] = {model.filename: asdict(model) for model in (YUNET, SFACE)}
    document = {
        "experiment": "lfw-baseline",
        "view": view,
        "code": code,
        "environment": describe_environment(),
        "models": models,
        "dataset": describe_dataset(lfw_root, pairs),
        "settings": asdict(SETTINGS),
        "results": results,
    }
    write_not_detected(work_directory / f"{view}-not-detected.csv", not_detected)
    output = RESULTS / f"lfw-baseline-{view}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(document, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return output


def describe_dataset(lfw_root: Path, pairs: Sequence[lfw.Pair]) -> dict[str, object]:
    return {
        "name": "LFW, original images",
        "files": {file.filename: file.sha256 for file in lfw.FILES},
        "images_sha256": lfw.images_checksum(lfw_root),
        "pairs": len(pairs),
        "folds": len({pair.fold for pair in pairs}),
    }


def write_not_detected(path: Path, images: Mapping[str, list[lfw.ImageId]]) -> None:
    """List the images without a detected face, outside the repository: file names are names."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["variant", "image"])
        for variant, missing in images.items():
            writer.writerows([variant, image.relative_path.as_posix()] for image in missing)


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["prepare", "development", "ten-folds"])
    parser.add_argument("--lfw", type=Path, default=DATA / "datasets" / "lfw")
    parser.add_argument("--models", type=Path, default=DATA / "models")
    parser.add_argument("--work", type=Path, default=DATA / "experiments" / "lfw-baseline")
    options = parser.parse_args(arguments)
    if options.step == "prepare":
        lfw.prepare(options.lfw)
        model_files.download(options.models)
        print(f"LFW images: {lfw.images_checksum(options.lfw)}")
    else:
        print(run(options.step, options.lfw, options.models, options.work))


if __name__ == "__main__":
    main()
