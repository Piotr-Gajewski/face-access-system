"""Summary of recognition methods compared on the same pairs, with confidence intervals.

The intervals come from a bootstrap over people, not over pairs, because pairs that share a person
are not independent. In each replicate, people are drawn with replacement within each fold; a pair
of one person is weighted with the number of times that person was drawn, a pair of two people with
the product of both numbers. Thresholds are chosen again in each replicate. All methods get the
same draws, so the differences between them have intervals too.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from face_experiments.lfw import Pair
from face_experiments.metrics import (
    Floats,
    Scores,
    accuracy_per_fold,
    cross_validated_thresholds,
    equal_error_rate,
    rates_at,
)

type Estimates = dict[str, float]
type Json = dict[str, object]

CONFIDENCE = 0.95


@dataclass(frozen=True)
class Settings:
    target_fmrs: tuple[float, ...]
    replicates: int
    seed: int


def make_scores(pairs: Sequence[Pair], distances: Sequence[float]) -> Scores:
    return Scores(
        distance=np.array(distances, dtype=np.float64),
        same=np.array([pair.same_person for pair in pairs], dtype=np.bool_),
        fold=np.array([pair.fold for pair in pairs], dtype=np.int64),
    )


def estimate(scores: Scores, weight: Floats, target_fmrs: Sequence[float]) -> Estimates:
    """EER, and for each target FMR the error rates with cross-validated thresholds."""
    result = {"eer": equal_error_rate(scores, weight)}
    for target in target_fmrs:
        rates = rates_at(scores, cross_validated_thresholds(scores, target, weight), weight)
        result[f"fnmr_at_fmr_{target:g}"] = rates.fnmr
        result[f"measured_fmr_at_fmr_{target:g}"] = rates.fmr
    return result


def person_weights(pairs: Sequence[Pair], generator: np.random.Generator) -> Callable[[], Floats]:
    """Return a function that draws the weights of all pairs for one bootstrap replicate."""
    fold_of = {image.person: pair.fold for pair in pairs for image in (pair.first, pair.second)}
    people = sorted(fold_of)
    index = {person: number for number, person in enumerate(people)}
    first = np.array([index[pair.first.person] for pair in pairs])
    second = np.array([index[pair.second.person] for pair in pairs])
    folds = np.array([fold_of[person] for person in people])
    members = [np.flatnonzero(folds == fold) for fold in np.unique(folds)]

    def draw() -> Floats:
        count = np.empty(len(people))
        for group in members:
            count[group] = generator.multinomial(group.size, np.full(group.size, 1 / group.size))
        weight: Floats = np.where(first == second, count[first], count[first] * count[second])
        return weight

    return draw


def summarize(
    pairs: Sequence[Pair], methods: dict[str, Scores], settings: Settings
) -> dict[str, Json]:
    """Evaluate each method twice: on completed comparisons, and with missing ones as rejections."""
    variants: dict[tuple[str, str], tuple[Scores, npt.NDArray[np.bool_]]] = {}
    for name, scores in methods.items():
        variants[name, "completed_comparisons"] = scores.completed()
        everything = np.ones(len(pairs), dtype=np.bool_)
        variants[name, "missing_as_rejected"] = (scores.missing_as_rejected(), everything)

    ones = np.ones(len(pairs))
    estimates = {
        key: estimate(scores, ones[kept], settings.target_fmrs)
        for key, (scores, kept) in variants.items()
    }
    draw = person_weights(pairs, np.random.default_rng(settings.seed))
    replicates: dict[tuple[str, str], list[Estimates]] = {key: [] for key in variants}
    for _ in range(settings.replicates):
        weight = draw()
        for key, (scores, kept) in variants.items():
            replicates[key].append(estimate(scores, weight[kept], settings.target_fmrs))

    summary: dict[str, Json] = {}
    for name in methods:
        summary[name] = {}
        for treatment in ("completed_comparisons", "missing_as_rejected"):
            key = (name, treatment)
            scores, _ = variants[key]
            accuracy = accuracy_per_fold(scores)
            summary[name][treatment] = {
                "pairs_same_person": int(scores.same.sum()),
                "pairs_different_people": int((~scores.same).sum()),
                **_with_intervals(estimates[key], replicates[key]),
                "accuracy": {
                    "mean": float(accuracy.mean()),
                    "standard_error": float(accuracy.std(ddof=1) / np.sqrt(accuracy.size)),
                },
            }
    return summary | {"differences": _differences(list(methods), estimates, replicates)}


def _differences(
    names: list[str],
    estimates: dict[tuple[str, str], Estimates],
    replicates: dict[tuple[str, str], list[Estimates]],
) -> Json:
    """Each method minus the first one, on the same draws."""
    baseline, *others = names
    result: Json = {}
    for name in others:
        by_treatment: Json = {}
        for treatment in ("completed_comparisons", "missing_as_rejected"):
            a, b = (name, treatment), (baseline, treatment)
            by_treatment[treatment] = _with_intervals(
                _subtract(estimates[a], estimates[b]),
                [_subtract(x, y) for x, y in zip(replicates[a], replicates[b], strict=True)],
            )
        result[f"{name} - {baseline}"] = by_treatment
    return result


def _subtract(a: Estimates, b: Estimates) -> Estimates:
    return {metric: a[metric] - b[metric] for metric in a}


def _with_intervals(values: Estimates, replicates: list[Estimates]) -> Json:
    """Add percentile intervals to the estimates."""
    tail = (1 - CONFIDENCE) / 2
    result: Json = {}
    for metric, value in values.items():
        low, high = np.quantile([replicate[metric] for replicate in replicates], [tail, 1 - tail])
        result[metric] = {"value": value, "ci95": [float(low), float(high)]}
    return result
