import math

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from face_experiments.metrics import (
    Floats,
    Scores,
    accuracy_per_fold,
    cross_validated_thresholds,
    equal_error_rate,
    rates_at,
    threshold_at_fmr,
)


def scores(same: list[float], different: list[float], folds: int = 1) -> Scores:
    """Scores with the pairs of each kind spread evenly over the folds."""
    return Scores(
        distance=np.array(same + different, dtype=np.float64),
        same=np.array([True] * len(same) + [False] * len(different)),
        fold=np.array(
            [i % folds for i in range(len(same))] + [i % folds for i in range(len(different))]
        ),
    )


def ones(value: Scores) -> Floats:
    return np.ones(value.distance.size)


# Few distinct values, so that equal distances are common
distances = st.lists(st.integers(0, 12).map(float), min_size=1, max_size=40)


@given(same=distances, different=distances, target=st.floats(0, 1))
def test_threshold_is_the_highest_that_keeps_the_fmr_within_the_target(
    same: list[float], different: list[float], target: float
) -> None:
    value = scores(same, different)

    threshold = threshold_at_fmr(value, target, ones(value))

    assert rates_at(value, threshold, ones(value)).fmr <= target + 1e-9
    if math.isfinite(threshold):
        higher = np.nextafter(threshold, np.inf)
        assert rates_at(value, float(higher), ones(value)).fmr > target


@given(same=distances, different=distances, target=st.floats(0, 1), data=st.data())
def test_weight_of_a_pair_means_the_same_as_repeating_it(
    same: list[float], different: list[float], target: float, data: st.DataObject
) -> None:
    value = scores(same, different)
    size = value.distance.size
    times = np.array(data.draw(st.lists(st.integers(1, 3), min_size=size, max_size=size)))
    repeated = Scores(
        np.repeat(value.distance, times), np.repeat(value.same, times), np.repeat(value.fold, times)
    )
    weight = times.astype(np.float64)

    threshold = threshold_at_fmr(value, target, weight)

    assert threshold == threshold_at_fmr(repeated, target, ones(repeated))
    weighted, plain = (
        rates_at(value, threshold, weight),
        rates_at(repeated, threshold, ones(repeated)),
    )
    assert weighted.fmr == pytest.approx(plain.fmr)
    assert weighted.fnmr == pytest.approx(plain.fnmr)
    assert equal_error_rate(value, weight) == pytest.approx(
        equal_error_rate(repeated, ones(repeated))
    )


@given(same=distances, different=distances)
def test_error_rates_depend_only_on_the_order_of_distances(
    same: list[float], different: list[float]
) -> None:
    value = scores(same, different)
    other = scores([math.exp(x) for x in same], [math.exp(x) for x in different])

    assert equal_error_rate(value, ones(value)) == equal_error_rate(other, ones(other))
    fnmr, other_fnmr = (
        rates_at(v, threshold_at_fmr(v, 0.1, ones(v)), ones(v)).fnmr for v in (value, other)
    )
    assert fnmr == other_fnmr


@given(same=distances, different=distances)
def test_equal_error_rate_lies_between_both_rates_around_the_crossing(
    same: list[float], different: list[float]
) -> None:
    value = scores(same, different)

    rate = equal_error_rate(value, ones(value))

    rates = [rates_at(value, t, ones(value)) for t in [*sorted(set(same + different)), np.inf]]
    # No threshold makes both errors smaller, and some threshold makes neither larger by itself
    assert all(max(r.fmr, r.fnmr) >= rate - 1e-9 for r in rates)
    assert any(min(r.fmr, r.fnmr) <= rate + 1e-9 for r in rates)


def test_equal_error_rate_of_known_cases() -> None:
    separated, reversed_ = scores([1, 2], [3, 4]), scores([3, 4], [1, 2])
    one_of_four = scores([1, 2, 3, 10], [4, 11, 12, 13])
    identical = scores([5, 5], [5, 5])

    assert equal_error_rate(separated, ones(separated)) == 0
    assert equal_error_rate(reversed_, ones(reversed_)) == 1
    assert equal_error_rate(one_of_four, ones(one_of_four)) == 0.25
    assert equal_error_rate(identical, ones(identical)) == 0.5


def test_pairs_with_equal_distance_are_accepted_or_rejected_together() -> None:
    value = scores([1], [2, 2, 2, 3])

    # One false match in four is allowed, but the three pairs at 2 cannot be told apart
    assert threshold_at_fmr(value, 0.25, ones(value)) == 2


def test_rounding_does_not_drop_an_allowed_pair() -> None:
    # In binary, 100 * 0.29 is 28.999999999999996
    for count, target, allowed in [(100, 0.29, 29), (2700, 0.01, 27), (2700, 0.001, 2)]:
        value = scores([0], [float(i) for i in range(count)])
        assert threshold_at_fmr(value, target, ones(value)) == allowed


def test_threshold_of_a_fold_ignores_its_own_pairs() -> None:
    value = Scores(
        distance=np.array([1.0, 5, 1, 7, 1, 9]),
        same=np.array([True, False] * 3),
        fold=np.array([0, 0, 1, 1, 2, 2]),
    )

    assert cross_validated_thresholds(value, 0, ones(value)).tolist() == [7, 7, 5, 5, 5, 5]
    changed = Scores(np.array([1.0, 0, 1, 7, 1, 9]), value.same, value.fold)
    assert cross_validated_thresholds(changed, 0, ones(value))[0] == 7


def test_accuracy_uses_the_threshold_from_the_other_folds() -> None:
    value = Scores(
        distance=np.array([1.0, 2, 8, 9, 1, 6, 5, 9]),
        same=np.array([True, True, False, False] * 2),
        fold=np.array([0] * 4 + [1] * 4),
    )

    # Fold 1 gives a threshold of 5 or 9 for fold 0; fold 0 gives 8 for fold 1, where 5 < 8 matches
    assert accuracy_per_fold(value).tolist() == [1.0, 0.75]


def test_accuracy_does_not_use_the_tested_fold() -> None:
    value = Scores(
        distance=np.array([1.0, 4, 6, 9]),
        same=np.array([True, False] * 2),
        fold=np.array([0, 0, 1, 1]),
    )

    # Each fold could be separated without an error, but not with the threshold of the other one
    assert accuracy_per_fold(value).tolist() == [0.5, 0.5]


def test_pair_with_zero_weight_does_not_count() -> None:
    value = scores([1], [2, 3, 4])
    weight = np.array([1.0, 0, 1, 1])

    assert threshold_at_fmr(value, 0, weight) == 3
    assert rates_at(value, 4, weight).fmr == 0.5


def test_missing_comparison_is_removed_or_counted_as_a_rejection() -> None:
    value = scores([1, math.nan], [5, math.nan])

    completed, kept = value.completed()
    assert kept.tolist() == [True, False, True, False]
    assert rates_at(completed, 3, ones(completed)).fnmr == 0

    rejected = value.missing_as_rejected()
    rates = rates_at(rejected, np.inf, ones(rejected))
    assert (rates.fmr, rates.fnmr) == (0.5, 0.5)
    assert accuracy_per_fold(
        scores([1, 1, math.inf, 1], [5, 5, 5, math.inf], folds=2)
    ).tolist() == [
        0.75,
        1.0,
    ]


def test_missing_comparisons_must_be_handled_first() -> None:
    value = scores([1, math.nan], [5])

    for call in (
        lambda: rates_at(value, 1, ones(value)),
        lambda: threshold_at_fmr(value, 0.1, ones(value)),
        lambda: equal_error_rate(value, ones(value)),
        lambda: accuracy_per_fold(value),
    ):
        with pytest.raises(ValueError, match="without a comparison"):
            call()


def test_both_kinds_of_pairs_are_required() -> None:
    only_same, only_different = scores([1], []), scores([], [1])

    with pytest.raises(ValueError, match="no pairs of different people"):
        threshold_at_fmr(only_same, 0.1, ones(only_same))
    for value in (only_same, only_different):
        with pytest.raises(ValueError, match="both required"):
            equal_error_rate(value, ones(value))
        with pytest.raises(ValueError, match="both required"):
            rates_at(value, 1, ones(value))


def test_equal_error_rate_needs_enough_comparisons() -> None:
    value = scores([math.inf, math.inf], [math.inf, 1])

    with pytest.raises(ValueError, match="do not cross"):
        equal_error_rate(value, ones(value))


def test_invalid_scores_are_rejected() -> None:
    with pytest.raises(ValueError, match="same length"):
        Scores(np.ones(2), np.array([True]), np.zeros(2, dtype=np.int64))
    with pytest.raises(ValueError, match="minus infinity"):
        scores([-math.inf], [1])
    with pytest.raises(ValueError, match="between 0 and 1"):
        threshold_at_fmr(scores([1], [2]), 1.5, np.ones(2))
