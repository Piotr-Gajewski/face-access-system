# YuNet score threshold

Which score threshold should YuNet, the detector of variant S, use? The system has used 0.9 so far. It is the default of OpenCV's `FaceDetectorYN`, not a value chosen for this system. In the [LFW baseline](lfw-baseline.md#results), counting a missing face as a rejection more than doubles the errors of S (EER 2.87% instead of 1.19%). So most errors of S on LFW come from the detector, and a lower threshold may find faces that 0.9 misses. This experiment chooses the threshold on development data, with a rule fixed before the first run, and then measures S at that threshold on the ten folds.

This protocol is merged to `main` in a pull request of its own before the first run; the results come in a later pull request. Changes after the first run go under [Deviations](#deviations).

## Protocol

**Data.** [LFW](https://people.cs.umass.edu/~elm/papers/lfw.pdf), the original images, with the same views as the [baseline](lfw-baseline.md#protocol):

| View of LFW | Pairs | Used for |
|---|---|---|
| Development (`pairsDevTrain`, `pairsDevTest`) | 1100 + 500 of one person, as many of different people | Choosing the threshold |
| Ten folds (`pairs.txt`) | 3000 of one person, 3000 of different people | S at the chosen threshold |

The threshold is chosen on the development view only. The ten folds are not used for any choice.

**Fixed.** Everything except the score threshold is variant S of the baseline: YuNet with a non-maximum suppression threshold of 0.3, the face nearest to the centre when several faces are found, alignment on five landmarks, SFace, cosine distance. Each candidate threshold gets a detector of its own on all images, so its result is what the system does with that threshold.

**Candidates.** 0.30 to 0.90 in steps of 0.05, 13 thresholds. 0.90 is the baseline and OpenCV's default. 0.30 is the threshold at which the training repository of YuNet reports its WIDER Face result ([model card](../docs/models/yunet.md#evaluation)). Higher thresholds than 0.90 are not tried: on LFW, where every image shows a face, they can only lose faces.

**Measures.** For each candidate, on the development view:

- images without a detected face, and images with several detected faces
- FNMR at an FMR of 1%, with a missing face counted as a rejection: the measure of the rule
- the same FNMR and the EER on completed comparisons only, and the EER with a missing face counted as a rejection

The FNMR and the EER are computed as in the baseline. The threshold of the distance for one part of the development view comes from the other part, and errors are counted over both. Intervals are 95%, from a percentile bootstrap with 2000 replicates over people within each part, with the seed of the baseline. All candidates get the same draws, so the difference between each candidate and 0.90 has an interval too.

The measure of the rule counts a missing face as a rejection, because it puts both effects of the threshold into one number. A lower threshold finds more faces, but it may also pick a false detection as the central face, and then the pair is not matched. On completed comparisons only, a threshold that drops hard images would look better.

**Rule.** The candidate with the lowest FNMR wins; of equal ones, the highest threshold, which lets the fewest false detections through. It replaces 0.90 only when the 95% interval of its difference from 0.90 lies below zero; otherwise 0.90 stays. The best of 13 candidates is compared with 0.90 without a correction for the choice, so its interval is optimistic. That is why only a change that is clear on the development view replaces the default. For the same reason, the FNMR of the best candidate on the development view is too good: it serves the choice only. When the rule replaces 0.90, the result reported for the chosen threshold is its measurement on the ten folds, which played no part in the choice.

**Ten folds.** Only when the rule replaces 0.90: variant S at the chosen threshold and at 0.90, with FNMR at an FMR of 1% (main) and 0.1% (secondary), the EER and the accuracy, as in the baseline. Both thresholds get the draws of the baseline, so the numbers at 0.90 should repeat those of S in the baseline, and the difference has an interval. The result goes into a file of its own. The baseline, its result file and its test of H1 do not change; its Limitations point to this result.

When 0.90 stays, there is no ten-fold run: the result is the development view, which shows that 0.90 needs no change on LFW. The FNMR of the best candidate there only explains why 0.90 stays; it is not reported as what a lower threshold achieves.

**What follows.** The chosen threshold becomes the default of `YuNetDetector` in [`face-analysis`](../libs/face-analysis/README.md), in the pull request with the results. The baseline keeps 0.90, which its protocol fixes.

**Known limitations.** Every LFW image shows a face, and LFW consists of [detections of a Viola-Jones detector](https://people.cs.umass.edu/~elm/papers/lfw.pdf). So the experiment measures faces found and lost, but not false detections in frames without a face, which a lower threshold may add at the door. Press photos are not door photos either: a near-infrared camera may need another threshold.

## Results

Not run yet.

## Running it

From the repository root, on a clean working tree, after `prepare` of the [baseline](lfw-baseline.md#running-it):

```sh
uv run python -m face_experiments.yunet_threshold development  # choose the threshold
uv run python -m face_experiments.yunet_threshold ten-folds    # only when it is not 0.90
```

Each run writes a JSON file to [`results/`](results/) with the commit, the checksums of the models and the data, the library versions, the processor and the seed. The development file records the choice; the ten-fold step reads it from there and refuses to run when 0.90 stayed. As in the baseline, templates are never written to disk, and the list of images without a detected face stays in `~/data`.

## Deviations

None so far.
