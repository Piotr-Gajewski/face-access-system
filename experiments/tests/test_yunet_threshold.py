import json
import math
from pathlib import Path
from typing import ClassVar

import numpy as np
import pytest

from face_analysis import models, sface
from face_analysis.detection import Face
from face_analysis.images import BgrImage, Template
from face_experiments import lfw, lfw_baseline, yunet_threshold
from face_experiments.evaluation import Settings
from face_experiments.lfw import ImageId, Pair
from face_experiments.yunet_threshold import Candidate, choose

SETTINGS = Settings(target_fmrs=(0.01,), replicates=50, seed=1)
FOLDS = 2
PEOPLE_PER_FOLD = 12
# Some faces get this score, so higher thresholds miss them
LOW_SCORE = 0.5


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


def read_synthetic(image: ImageId) -> BgrImage:
    """The first channel stands for the person, the second for the number of the image."""
    fold, number = image.person[1:].split("_")
    pixels = np.full((10, 10, 3), int(fold) * PEOPLE_PER_FOLD + int(number), dtype=np.uint8)
    pixels[:, :, 1] = image.number
    return pixels


class FakeYuNet:
    """One face in each image; in the second image of every fourth person it has a low score."""

    # The threshold of each detector created, in order; the fixture empties it
    created: ClassVar[list[float]] = []

    def __init__(self, directory: Path, *, score_threshold: float) -> None:
        self._threshold = score_threshold
        FakeYuNet.created.append(score_threshold)

    def detect(self, image: BgrImage) -> list[Face]:
        person, number = int(image[0, 0, 0]), int(image[0, 0, 1])
        low = person % PEOPLE_PER_FOLD % 4 == 0 and number == 2
        score = LOW_SCORE if low else 0.95
        face = Face(3, 3, 4, 4, np.zeros((5, 2), dtype=np.float32), score)
        return [face] if score >= self._threshold else []


def fake_template(image: BgrImage, face: Face) -> Template:
    """A unit vector whose angle stands for the person."""
    angle = int(image[0, 0, 0]) * 0.1
    return np.array([math.cos(angle), math.sin(angle)], dtype=np.float32)


@pytest.fixture
def experiment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Replace the data, the models and the clean-tree check; return the results directory."""
    FakeYuNet.created = []
    results = tmp_path / "results"
    monkeypatch.setattr(yunet_threshold, "RESULTS", results)
    monkeypatch.setattr(yunet_threshold, "DEVELOPMENT_SETTINGS", SETTINGS)
    monkeypatch.setattr(yunet_threshold, "TEN_FOLDS_SETTINGS", SETTINGS)
    monkeypatch.setattr(yunet_threshold, "describe_code", lambda repository: {"commit": "abc"})
    monkeypatch.setattr(yunet_threshold, "YuNetDetector", FakeYuNet)
    monkeypatch.setattr(sface, "load_sface", lambda directory: None)
    monkeypatch.setattr(lfw_baseline, "s_template", lambda model: fake_template)
    monkeypatch.setattr(lfw, "load_pairs", lambda root, view: synthetic_pairs())
    monkeypatch.setattr(lfw, "read_image", lambda root, image: read_synthetic(image))
    monkeypatch.setattr(lfw, "images_checksum", lambda root: "0" * 64)
    return results


def run(view: lfw.View, tmp_path: Path) -> Path:
    return yunet_threshold.run(view, tmp_path, tmp_path, tmp_path / "work")


def write_development(results: Path, **changes: object) -> None:
    document = {"experiment": "yunet-threshold", "view": "development"} | {
        "choice": {"threshold": LOW_SCORE}
    }
    results.mkdir(parents=True, exist_ok=True)
    (results / "yunet-threshold-development.json").write_text(json.dumps(document | changes))


def test_candidates_are_the_grid_of_the_protocol() -> None:
    assert yunet_threshold.CANDIDATES[0] == 0.3
    assert yunet_threshold.CANDIDATES[-1] == yunet_threshold.DEFAULT == 0.9
    assert len(yunet_threshold.CANDIDATES) == 13
    steps = np.diff(yunet_threshold.CANDIDATES)
    assert np.allclose(steps, 0.05)


@pytest.mark.parametrize(
    ("candidates", "chosen"),
    [
        # Lower FNMR, and the interval of the difference lies below zero
        ([Candidate(0.9, 0.05, (0, 0)), Candidate(0.5, 0.02, (-0.04, -0.01))], 0.5),
        # Lower FNMR, but the interval includes zero
        ([Candidate(0.9, 0.05, (0, 0)), Candidate(0.5, 0.04, (-0.03, 0.01))], 0.9),
        # The default is best
        ([Candidate(0.9, 0.02, (0, 0)), Candidate(0.5, 0.04, (0.01, 0.03))], 0.9),
        # Equal FNMR: the higher threshold
        (
            [
                Candidate(0.9, 0.05, (0, 0)),
                Candidate(0.4, 0.02, (-0.04, -0.01)),
                Candidate(0.6, 0.02, (-0.04, -0.01)),
            ],
            0.6,
        ),
        # The best one decides, even when another one is significantly better than the default
        (
            [
                Candidate(0.9, 0.05, (0, 0)),
                Candidate(0.7, 0.03, (-0.03, -0.01)),
                Candidate(0.5, 0.02, (-0.04, 0.001)),
            ],
            0.9,
        ),
    ],
)
def test_rule_of_the_protocol(candidates: list[Candidate], chosen: float) -> None:
    assert choose(candidates, default=0.9) == chosen


@pytest.mark.parametrize(
    ("candidates", "message"),
    [
        ([], "default"),
        ([Candidate(0.5, 0.02, (-0.04, -0.01))], "default"),
        ([Candidate(0.9, 0.05, (0, 0)), Candidate(0.9, 0.05, (0, 0))], "once"),
        ([Candidate(0.9, math.nan, (0, 0))], "finite"),
        ([Candidate(0.9, 0.05, (0, 0)), Candidate(0.5, 0.02, (-0.04, math.inf))], "finite"),
    ],
)
def test_rule_refuses_invalid_candidates(candidates: list[Candidate], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        choose(candidates, default=0.9)


def test_candidates_are_read_from_the_summary() -> None:
    measure = {"fnmr_at_fmr_0.01": {"value": 0.02, "ci95": [-0.04, -0.01]}}
    recognition = {
        "S 0.90 cosine": {"missing_as_rejected": {"fnmr_at_fmr_0.01": {"value": 0.05}}},
        "S 0.50 cosine": {"missing_as_rejected": measure},
        "differences": {"S 0.50 cosine - S 0.90 cosine": {"missing_as_rejected": measure}},
    }

    candidates = yunet_threshold.candidates_from(recognition, (0.9, 0.5), default=0.9)

    assert candidates == [Candidate(0.9, 0.05, (0, 0)), Candidate(0.5, 0.02, (-0.04, -0.01))]


def test_development_evaluates_every_candidate_and_chooses_one(
    experiment: Path, tmp_path: Path
) -> None:
    path = run("development", tmp_path)

    document = json.loads(path.read_text())
    assert path == experiment / "yunet-threshold-development.json"
    # The default first, so that the differences are taken against it
    assert FakeYuNet.created == [0.9, *yunet_threshold.CANDIDATES[:-1]]
    assert document["thresholds"]["evaluated"] == FakeYuNet.created
    assert document["code"] == {"commit": "abc"}
    assert set(document["models"]) == {models.YUNET.filename, models.SFACE.filename}
    detection = document["results"]["detection"]
    assert detection["S 0.90"]["no_face_detected"] == 6
    assert detection["S 0.50"]["no_face_detected"] == 0
    # Every threshold up to the low score finds all faces; the highest of them wins
    assert document["choice"] == {
        "measure": "fnmr_at_fmr_0.01",
        "treatment": "missing_as_rejected",
        "threshold": LOW_SCORE,
    }
    assert (tmp_path / "work" / "development-not-detected.csv").exists()


def test_ten_folds_compare_the_chosen_threshold_with_the_default(
    experiment: Path, tmp_path: Path
) -> None:
    write_development(experiment)

    document = json.loads(run("ten-folds", tmp_path).read_text())

    assert FakeYuNet.created == [0.9, LOW_SCORE]
    assert document["view"] == "ten-folds"
    assert "choice" not in document
    assert list(document["results"]["recognition"]["differences"]) == [
        "S 0.50 cosine - S 0.90 cosine"
    ]


def test_no_ten_fold_run_when_the_default_stays(experiment: Path, tmp_path: Path) -> None:
    write_development(experiment, choice={"threshold": 0.9})

    with pytest.raises(SystemExit, match=r"kept 0\.9"):
        run("ten-folds", tmp_path)
    assert FakeYuNet.created == []


def test_ten_folds_need_the_development_result(experiment: Path, tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="development step first"):
        run("ten-folds", tmp_path)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"experiment": "lfw-baseline"}, "not a development result"),
        ({"view": "ten-folds"}, "not a development result"),
        ({"choice": {"threshold": 0.42}}, "not a candidate"),
    ],
)
def test_ten_folds_refuse_another_result(
    changes: dict[str, object], message: str, experiment: Path, tmp_path: Path
) -> None:
    write_development(experiment, **changes)

    with pytest.raises(ValueError, match=message):
        run("ten-folds", tmp_path)


def test_command_line_runs_the_step(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, Path, Path, Path]] = []

    def fake_run(view: str, lfw_root: Path, model_directory: Path, work: Path) -> Path:
        calls.append((view, lfw_root, model_directory, work))
        return tmp_path

    monkeypatch.setattr(yunet_threshold, "run", fake_run)

    yunet_threshold.main(["development", "--lfw", "a", "--models", "b", "--work", "c"])

    assert calls == [("development", Path("a"), Path("b"), Path("c"))]
