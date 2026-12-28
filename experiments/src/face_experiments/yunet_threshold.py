"""YuNet score threshold for variant S, chosen on the LFW development view.

Protocol and commands: experiments/yunet-threshold.md.
"""

import argparse
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, cast

import cv2

from face_analysis import sface
from face_analysis.detection import YuNetDetector
from face_analysis.models import SFACE, YUNET
from face_experiments import lfw, lfw_baseline
from face_experiments.evaluation import Settings
from face_experiments.lfw_baseline import Distance, Variant
from face_experiments.provenance import describe_code, describe_environment

EXPERIMENT = "yunet-threshold"
REPOSITORY = lfw_baseline.REPOSITORY
RESULTS = lfw_baseline.RESULTS
DATA = lfw_baseline.DATA

# The threshold of the LFW baseline; it stays unless the rule finds a better one
DEFAULT = lfw_baseline.YUNET_SCORE_THRESHOLD
CANDIDATES = tuple(round(0.30 + 0.05 * step, 2) for step in range(13))

# The rule: FNMR at an FMR of 1%, a missing face counted as a rejection
MEASURE = "fnmr_at_fmr_0.01"
TREATMENT = "missing_as_rejected"

# The seed of the baseline: on the ten folds, the default then gets the draws of the baseline
DEVELOPMENT_SETTINGS = Settings(
    target_fmrs=(0.01,), replicates=2000, seed=lfw_baseline.SETTINGS.seed
)
TEN_FOLDS_SETTINGS = lfw_baseline.SETTINGS


@dataclass(frozen=True)
class Candidate:
    """A threshold, its FNMR, and the interval of the FNMR minus that of the default."""

    threshold: float
    fnmr: float
    difference_ci95: tuple[float, float]


def choose(candidates: Sequence[Candidate], default: float = DEFAULT) -> float:
    """Apply the rule of the protocol and return the chosen threshold.

    The lowest FNMR wins; of equal ones the highest threshold, which lets the fewest false
    detections through. The default is replaced only when the interval of the difference lies
    below zero.
    """
    thresholds = [candidate.threshold for candidate in candidates]
    if default not in thresholds:
        raise ValueError("the default threshold must be one of the candidates")
    if len(set(thresholds)) != len(thresholds):
        raise ValueError("each threshold may be a candidate only once")
    numbers = [value for c in candidates for value in (c.fnmr, *c.difference_ci95)]
    if not all(math.isfinite(value) for value in numbers):
        raise ValueError("the FNMR and its interval must be finite numbers")
    best = min(candidates, key=lambda candidate: (candidate.fnmr, -candidate.threshold))
    return best.threshold if best.difference_ci95[1] < 0 else default


def method_name(threshold: float) -> str:
    return f"S {threshold:.2f} cosine"


def candidates_from(
    recognition: Mapping[str, Any], thresholds: Sequence[float], default: float = DEFAULT
) -> list[Candidate]:
    """Read the candidates from the summary, whose first method is the default."""
    result = []
    for threshold in thresholds:
        name = method_name(threshold)
        if threshold == default:
            interval = (0.0, 0.0)
        else:
            difference = recognition["differences"][f"{name} - {method_name(default)}"]
            low, high = difference[TREATMENT][MEASURE]["ci95"]
            interval = (float(low), float(high))
        value = float(recognition[name][TREATMENT][MEASURE]["value"])
        result.append(Candidate(threshold, value, interval))
    return result


def chosen_on_development(path: Path) -> float:
    """Return the threshold that the development step chose."""
    if not path.exists():
        raise SystemExit(f"run the development step first: {path} is missing")
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("experiment") != EXPERIMENT or document.get("view") != "development":
        raise ValueError(f"{path} is not a development result of {EXPERIMENT}")
    threshold = float(document["choice"]["threshold"])
    if threshold not in CANDIDATES:
        raise ValueError(f"{threshold} is not a candidate of the protocol")
    return threshold


def run(view: lfw.View, lfw_root: Path, model_directory: Path, work_directory: Path) -> Path:
    """Evaluate a view and write the result file. Returns its path."""
    code = describe_code(REPOSITORY)
    if view == "development":
        thresholds, settings = CANDIDATES, DEVELOPMENT_SETTINGS
    else:
        chosen = chosen_on_development(RESULTS / f"{EXPERIMENT}-development.json")
        if chosen == DEFAULT:
            raise SystemExit(f"the development view kept {DEFAULT}: no ten-fold run is needed")
        thresholds, settings = (chosen,), TEN_FOLDS_SETTINGS
    # The default first: the differences are each threshold minus the first method
    ordered = (DEFAULT, *(threshold for threshold in thresholds if threshold != DEFAULT))
    # Parallel detection may collect candidates in a different order, which changes their grouping
    cv2.setNumThreads(1)
    template = lfw_baseline.s_template(sface.load_sface(model_directory))
    cosine: Mapping[str, Distance] = {"cosine": sface.cosine_distance}
    variants = {
        f"S {threshold:.2f}": (
            Variant(
                f"S {threshold:.2f}",
                YuNetDetector(model_directory, score_threshold=threshold),
                template,
            ),
            cosine,
        )
        for threshold in ordered
    }
    pairs = lfw.load_pairs(lfw_root, view)
    results, not_detected = lfw_baseline.evaluate(
        pairs, lambda image: lfw.read_image(lfw_root, image), variants, settings
    )
    document: dict[str, object] = {
        "experiment": EXPERIMENT,
        "view": view,
        "code": code,
        "environment": describe_environment(),
        "models": {model.filename: asdict(model) for model in (YUNET, SFACE)},
        "dataset": lfw_baseline.describe_dataset(lfw_root, pairs),
        "settings": asdict(settings),
        "thresholds": {"default": DEFAULT, "evaluated": list(ordered)},
        "results": results,
    }
    if view == "development":
        candidates = candidates_from(cast(Mapping[str, Any], results["recognition"]), ordered)
        document["choice"] = {
            "measure": MEASURE,
            "treatment": TREATMENT,
            "threshold": choose(candidates),
        }
    lfw_baseline.write_not_detected(work_directory / f"{view}-not-detected.csv", not_detected)
    output = RESULTS / f"{EXPERIMENT}-{view}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(document, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return output


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["development", "ten-folds"])
    parser.add_argument("--lfw", type=Path, default=DATA / "datasets" / "lfw")
    parser.add_argument("--models", type=Path, default=DATA / "models")
    parser.add_argument("--work", type=Path, default=DATA / "experiments" / EXPERIMENT)
    options = parser.parse_args(arguments)
    print(run(options.step, options.lfw, options.models, options.work))


if __name__ == "__main__":
    main()
