"""Error rates of a comparison of face pairs.

Two faces match when their distance is below the threshold. FMR is the share of pairs of different
people that match, FNMR the share of pairs of one person that do not (ISO/IEC 2382-37). A pair
without a comparison, because a face was not detected, has the distance NaN; infinity means a pair
that never matches. Every function takes weights of the pairs, which the bootstrap uses.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

type Floats = npt.NDArray[np.float64]
type Bools = npt.NDArray[np.bool_]
type Ints = npt.NDArray[np.int64]


@dataclass(frozen=True, eq=False)
class Scores:
    """Distances of pairs, with the truth about each pair and its fold."""

    distance: Floats
    same: Bools
    fold: Ints

    def __post_init__(self) -> None:
        if not self.distance.shape == self.same.shape == self.fold.shape == (self.distance.size,):
            raise ValueError("distances, labels and folds must be vectors of the same length")
        if np.isneginf(self.distance).any():
            raise ValueError("a distance cannot be minus infinity")

    def completed(self) -> tuple["Scores", Bools]:
        """Return the pairs that were compared, and which ones they are."""
        kept = ~np.isnan(self.distance)
        return Scores(self.distance[kept], self.same[kept], self.fold[kept]), kept

    def missing_as_rejected(self) -> "Scores":
        """Treat a pair without a comparison as one that does not match."""
        return Scores(
            np.where(np.isnan(self.distance), np.inf, self.distance), self.same, self.fold
        )


@dataclass(frozen=True)
class Rates:
    fmr: float
    fnmr: float


def rates_at(scores: Scores, threshold: float | Floats, weight: Floats) -> Rates:
    """FMR and FNMR at a threshold, which may differ between pairs."""
    _require_comparable(scores)
    matched = scores.distance < threshold
    return Rates(
        fmr=_share(matched, weight * ~scores.same), fnmr=_share(~matched, weight * scores.same)
    )


def threshold_at_fmr(scores: Scores, target: float, weight: Floats) -> float:
    """Return the highest observed distance at which the FMR does not exceed the target.

    The result is infinity when the FMR stays within the target at any threshold.
    """
    if not 0 <= target <= 1:
        raise ValueError(f"the target FMR must be between 0 and 1, got {target}")
    _require_comparable(scores)
    different = ~scores.same
    order = np.argsort(scores.distance[different], kind="stable")
    distance = scores.distance[different][order]
    cumulative = np.cumsum(weight[different][order])
    if cumulative.size == 0 or cumulative[-1] <= 0:
        raise ValueError("there are no pairs of different people")
    # The first pair that must not match; a small tolerance keeps rounding from dropping a pair
    first = int(np.searchsorted(cumulative, target * cumulative[-1] * (1 + 1e-12), side="right"))
    return float(distance[first]) if first < distance.size else np.inf


def cross_validated_thresholds(scores: Scores, target: float, weight: Floats) -> Floats:
    """For each pair, return the threshold chosen on all folds except its own."""
    thresholds = np.empty(scores.distance.size)
    for fold in np.unique(scores.fold):
        tested = scores.fold == fold
        others = Scores(scores.distance[~tested], scores.same[~tested], scores.fold[~tested])
        thresholds[tested] = threshold_at_fmr(others, target, weight[~tested])
    return thresholds


def equal_error_rate(scores: Scores, weight: Floats) -> float:
    """Return the error rate at the threshold where FMR and FNMR are equal.

    Between two observed distances both rates are interpolated linearly.
    """
    _require_comparable(scores)
    order = np.argsort(scores.distance, kind="stable")
    distance, same, weight = scores.distance[order], scores.same[order], weight[order]
    genuine, impostor = np.cumsum(weight * same), np.cumsum(weight * ~same)
    if genuine.size == 0 or genuine[-1] <= 0 or impostor[-1] <= 0:
        raise ValueError("pairs of one person and of different people are both required")
    # Rates just above each distinct finite distance; pairs at infinity never match
    last = np.append(distance[1:] != distance[:-1], True) & np.isfinite(distance)
    fmr = np.concatenate([[0.0], impostor[last] / impostor[-1]])
    fnmr = np.concatenate([[1.0], 1 - genuine[last] / genuine[-1]])
    crossed = fmr >= fnmr
    if not crossed.any():
        raise ValueError("FMR and FNMR do not cross: too many pairs were not compared")
    after = int(np.argmax(crossed))
    before = after - 1
    gap_before, gap_after = fnmr[before] - fmr[before], fmr[after] - fnmr[after]
    share = gap_before / (gap_before + gap_after)
    return float(fmr[before] + share * (fmr[after] - fmr[before]))


def accuracy_per_fold(scores: Scores) -> Floats:
    """Return the accuracy on each fold, at the threshold with the best accuracy on the others.

    This is the result that the LFW protocol asks for.
    """
    _require_comparable(scores)
    accuracies = []
    for fold in np.unique(scores.fold):
        tested = scores.fold == fold
        threshold = _most_accurate_threshold(scores.distance[~tested], scores.same[~tested])
        matched = scores.distance[tested] < threshold
        accuracies.append(float(np.mean(matched == scores.same[tested])))
    return np.array(accuracies)


def _most_accurate_threshold(distance: Floats, same: Bools) -> float:
    order = np.argsort(distance, kind="stable")
    distance, same = distance[order], same[order]
    # Correct decisions when the first k pairs match, for k = 0 ... n
    correct = np.concatenate([[0], np.cumsum(same)]) + np.concatenate(
        [np.cumsum(~same[::-1])[::-1], [0]]
    )
    # The threshold can only separate pairs with different distances
    allowed = np.concatenate([[True], distance[1:] != distance[:-1], [np.isfinite(distance[-1])]])
    best = int(np.argmax(np.where(allowed, correct, -1)))
    return float(distance[best]) if best < distance.size else np.inf


def _share(selected: Bools, weight: Floats) -> float:
    total = float(weight.sum())
    if total <= 0:
        raise ValueError("pairs of one person and of different people are both required")
    return float((weight * selected).sum()) / total


def _require_comparable(scores: Scores) -> None:
    if np.isnan(scores.distance).any():
        raise ValueError("pairs without a comparison must be removed or rejected first")
