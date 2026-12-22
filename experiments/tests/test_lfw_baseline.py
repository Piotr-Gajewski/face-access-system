import json
import math
from pathlib import Path

import numpy as np
import pytest

from face_analysis import models, sface
from face_analysis.detection import Face
from face_analysis.images import BgrImage, Template
from face_experiments import lfw, lfw_baseline
from face_experiments.evaluation import Settings, make_scores, person_weights, summarize
from face_experiments.lfw import ImageId, Pair
from face_experiments.metrics import Scores

SETTINGS = Settings(target_fmrs=(0.1,), replicates=50, seed=1)
FOLDS = 2
PEOPLE_PER_FOLD = 12


def synthetic_pairs() -> list[Pair]:
    """In each fold: each person with themselves, and with the next two people."""
    pairs = []
    for fold in range(FOLDS):
        people = [f"P{fold}_{number}" for number in range(PEOPLE_PER_FOLD)]
        for number, person in enumerate(people):
            pairs.append(Pair(fold, ImageId(person, 1), ImageId(person, 2)))
            for step in (1, 2):
                other = people[(number + step) % PEOPLE_PER_FOLD]
                pairs.append(Pair(fold, ImageId(person, 1), ImageId(other, 2)))
    return pairs


def person_of(image: ImageId) -> int:
    fold, number = image.person[1:].split("_")
    return int(fold) * PEOPLE_PER_FOLD + int(number)


def read_synthetic(image: ImageId) -> BgrImage:
    """The pixel value stands for the person."""
    return np.full((10, 10, 3), person_of(image) * 10, dtype=np.uint8)


class FakeDetector:
    """Finds no face of one person, and two faces of another."""

    def __init__(self, missing: int | None = None) -> None:
        self._missing = missing

    def detect(self, image: BgrImage) -> list[Face]:
        person = int(image[0, 0, 0]) // 10
        if person == self._missing:
            return []
        faces = [Face(3, 3, 4, 4)]
        return [Face(0, 0, 2, 2), *faces] if person == 1 else faces


def fake_template(image: BgrImage, face: Face) -> Template:
    assert face.x == 3, "the central face is used"
    return np.array([image[0, 0, 0]], dtype=np.float32)


def absolute_difference(a: Template, b: Template) -> float:
    return abs(float(a[0]) - float(b[0]))


def scores_with_errors() -> tuple[list[Pair], dict[str, Scores]]:
    pairs = synthetic_pairs()
    rng = np.random.default_rng(3)
    good = [rng.normal(0 if pair.same_person else 3) for pair in pairs]
    poor = [rng.normal(0 if pair.same_person else 1) for pair in pairs]
    return pairs, {"poor": make_scores(pairs, poor), "good": make_scores(pairs, good)}


def test_face_nearest_to_the_centre_is_chosen() -> None:
    image = np.zeros((100, 200, 3), dtype=np.uint8)
    corner, middle = Face(0, 0, 90, 90), Face(95, 45, 10, 10)

    assert lfw_baseline.central_face([corner, middle], image) is middle
    assert lfw_baseline.central_face([], image) is None


def test_evaluation_counts_missing_faces_and_separates_people() -> None:
    variants = {
        name: (
            lfw_baseline.Variant(name, FakeDetector(missing), fake_template),
            {"difference": absolute_difference},
        )
        for name, missing in (("K", 5), ("S", None))
    }

    result, not_detected = lfw_baseline.evaluate(
        synthetic_pairs(), read_synthetic, variants, SETTINGS
    )

    assert not_detected == {"K": [ImageId("P0_5", 1), ImageId("P0_5", 2)], "S": []}
    assert isinstance(result["detection"], dict)
    assert result["detection"]["K"] == {
        "images": 48,
        "no_face_detected": 2,
        "no_face_detected_share": 2 / 48,
        "several_faces_detected": 2,
        # With themselves, with the next two people and the two people before
        "pairs_not_compared": 5,
    }
    recognition = result["recognition"]
    assert isinstance(recognition, dict)
    completed = recognition["K difference"]["completed_comparisons"]
    rejected = recognition["K difference"]["missing_as_rejected"]
    assert completed["pairs_same_person"] == 23
    assert completed["fnmr_at_fmr_0.1"]["value"] == 0
    assert rejected["pairs_same_person"] == 24
    assert rejected["fnmr_at_fmr_0.1"]["value"] == pytest.approx(1 / 24)
    assert "S difference - K difference" in recognition["differences"]


def test_pair_without_a_template_has_no_distance() -> None:
    pair = Pair(0, ImageId("A", 1), ImageId("B", 1))
    template = np.zeros(1, dtype=np.float32)

    distances = lfw_baseline.pair_distances([pair], {pair.first: template}, absolute_difference)

    assert len(distances) == 1
    assert math.isnan(distances[0])


def test_same_seed_gives_the_same_summary_and_another_seed_other_intervals() -> None:
    pairs, methods = scores_with_errors()

    first, again = (summarize(pairs, methods, SETTINGS) for _ in range(2))
    other = summarize(pairs, methods, Settings(target_fmrs=(0.1,), replicates=50, seed=2))

    assert first == again
    assert first["good"] != other["good"]


def test_intervals_contain_the_estimate_and_show_the_better_method() -> None:
    pairs, methods = scores_with_errors()

    summary = json.loads(json.dumps(summarize(pairs, methods, SETTINGS)))

    for name in methods:
        eer = summary[name]["completed_comparisons"]["eer"]
        assert eer["ci95"][0] <= eer["value"] <= eer["ci95"][1]
    difference = summary["differences"]["good - poor"]["completed_comparisons"]["eer"]
    assert difference["ci95"][1] < 0


def test_bootstrap_draws_people_within_folds() -> None:
    pairs = synthetic_pairs()
    draw = person_weights(pairs, np.random.default_rng(0))

    for _ in range(20):
        weight = draw()
        count = {
            pair.first.person: value
            for pair, value in zip(pairs, weight, strict=True)
            if pair.same_person
        }
        for fold in range(FOLDS):
            drawn = [value for person, value in count.items() if person.startswith(f"P{fold}_")]
            assert sum(drawn) == PEOPLE_PER_FOLD
        for pair, value in zip(pairs, weight, strict=True):
            if not pair.same_person:
                assert value == count[pair.first.person] * count[pair.second.person]


def test_list_of_images_without_a_face(tmp_path: Path) -> None:
    path = tmp_path / "new" / "missing.csv"

    lfw_baseline.write_not_detected(path, {"K": [ImageId("Anna_A", 1)], "S": []})

    assert path.read_text().splitlines() == ["variant,image", "K,Anna_A/Anna_A_0001.jpg"]


def test_variant_s_needs_landmarks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    thresholds: list[float] = []

    def detector(directory: Path, *, score_threshold: float) -> FakeDetector:
        thresholds.append(score_threshold)
        return FakeDetector()

    monkeypatch.setattr(sface, "load_sface", lambda directory: None)
    monkeypatch.setattr(lfw_baseline, "YuNetDetector", detector)

    variant = lfw_baseline.variant_s(tmp_path)

    # The protocol of the baseline fixes OpenCV's default, whatever the default of face-analysis
    assert thresholds == [0.9]
    with pytest.raises(ValueError, match="landmarks"):
        variant.template(np.zeros((10, 10, 3), dtype=np.uint8), Face(0, 0, 5, 5))


@pytest.mark.parametrize("view", ["development", "ten-folds"])
def test_run_writes_the_result_with_its_origin(
    view: lfw.View, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_s(directory: Path) -> lfw_baseline.Variant:
        return lfw_baseline.Variant(
            "S", FakeDetector(), lambda image, face: np.ones(128, dtype=np.float32)
        )

    def fake_k() -> lfw_baseline.Variant:
        return lfw_baseline.Variant("K", FakeDetector(), fake_template)

    monkeypatch.setattr(lfw_baseline, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(lfw_baseline, "SETTINGS", SETTINGS)
    monkeypatch.setattr(lfw_baseline, "describe_code", lambda repository: {"commit": "abc"})
    monkeypatch.setattr(lfw_baseline, "variant_k", fake_k)
    monkeypatch.setattr(lfw_baseline, "variant_s", fake_s)
    monkeypatch.setattr(lfw, "load_pairs", lambda root, view: synthetic_pairs())
    monkeypatch.setattr(lfw, "read_image", lambda root, image: read_synthetic(image))
    monkeypatch.setattr(lfw, "images_checksum", lambda root: "0" * 64)

    paths = [lfw_baseline.run(view, tmp_path, tmp_path, tmp_path / "work") for _ in range(2)]

    document = json.loads(paths[0].read_text())
    assert document["code"] == {"commit": "abc"}
    assert document["dataset"]["folds"] == FOLDS
    assert document["settings"]["seed"] == SETTINGS.seed
    assert set(document["models"]) == ({"K"} if view == "development" else {"K", "S"})
    assert "chi-square" in next(iter(document["results"]["recognition"]["differences"]))
    assert (tmp_path / "work" / f"{view}-not-detected.csv").exists()


def test_prepare_downloads_the_dataset_and_the_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fetched: list[Path] = []
    monkeypatch.setattr(lfw, "prepare", fetched.append)
    monkeypatch.setattr(lfw, "images_checksum", lambda root: "0" * 64)
    monkeypatch.setattr(models, "download", fetched.append)

    lfw_baseline.main(["prepare", "--lfw", str(tmp_path / "lfw"), "--models", str(tmp_path / "m")])

    assert fetched == [tmp_path / "lfw", tmp_path / "m"]
