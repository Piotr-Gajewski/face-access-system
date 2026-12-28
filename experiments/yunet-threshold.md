# YuNet score threshold

**Result:** 0.80 instead of 0.90. At 0.80 YuNet finds a face in every LFW image, and the EER of S with a missing face counted as a rejection falls from 2.87% to 0.80%. Details: [Results](#results).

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

Measured on 2026-12-28; the numbers come from the files in [`results/`](results/). Percentages with 95% confidence intervals.

**Development view: 0.80.** At 0.90, 50 of the 4992 images have no detected face (1.00%), and the FNMR at an FMR of 1% with a missing face counted as a rejection is 3.00 [2.20, 4.00]. From 0.80 down to 0.30, every image has a face, and every threshold gives the same 0.81 [0.38, 1.32]: the extra detections do not change the face nearest to the centre. At 0.85 one image has no face (0.88). The difference of 0.80 from 0.90 is -2.19 percentage points [-3.10, -1.48]; the interval lies below zero, so the rule replaces 0.90. Of the tied thresholds it takes the highest, 0.80. Images with several detected faces grow as the threshold falls: 352 at 0.90, 786 at 0.80, 1360 at 0.30. These numbers serve the choice only.

**Ten folds, the result:**

| Ten folds, 6000 pairs, a missing face counted as a rejection | S at 0.90 (baseline) | S at 0.80 | 0.80 minus 0.90, points |
|---|---|---|---|
| EER | 2.87 [2.16, 3.63] | **0.80** [0.46, 1.09] | -2.07 [-2.80, -1.45] |
| FNMR at an FMR of 1% | 3.17 [2.36, 3.93] | **0.77** [0.36, 1.11] | -2.40 [-3.13, -1.73] |
| FNMR at an FMR of 0.1% (secondary) | 3.77 [2.72, 4.96] | **1.43** [0.64, 2.44] | -2.33 [-3.07, -1.70] |
| Accuracy, mean ± standard error | 98.13 ± 0.29 | **99.32** ± 0.13 | |
| Images without a detected face, of 7701 | 70 (0.91) | 0 | |
| Images with several detected faces | 511 | 1175 | |
| Pairs without a comparison | 115 | 0 | |

The measured FMR is 1.07 at the target of 1% for both thresholds.

**At 0.80, S misses no face on LFW, and its errors fall to about a quarter.** With no missing faces, both treatments give the same numbers at 0.80. Recognition does not suffer: even against the completed comparisons of 0.90, which leave out the 115 hardest pairs, the EER at 0.80 is lower by 0.39 points [-0.75, -0.05] (1.19 at 0.90).

**Repeatability.** The numbers at 0.90 are identical to those of S in the [baseline](lfw-baseline.md#results), as the shared draws should make them. The accuracy of 99.32% is closer to the 99.40% that OpenCV Zoo reports for SFace on LFW than the 99.10% of the baseline; that fits the guess in the baseline that its detector explains part of the gap, but this was not checked further.

**What follows.** 0.80 is the default of `YuNetDetector` in `face-analysis`. The baseline and its test of H1 keep 0.90.

**Limitations.** Those listed in the protocol hold. Above all, LFW cannot show the cost of the lower threshold: false detections in frames without a face. The growth of images with several detections shows that there are more of them. At the door they need a check on frames without a person, and on the near-infrared camera the threshold may need to be chosen again.

## Running it

From the repository root, on a clean working tree, after `prepare` of the [baseline](lfw-baseline.md#running-it):

```sh
uv run python -m face_experiments.yunet_threshold development  # choose the threshold
uv run python -m face_experiments.yunet_threshold ten-folds    # only when it is not 0.90
```

Each run writes a JSON file to [`results/`](results/) with the commit, the checksums of the models and the data, the library versions, the processor and the seed. The development file records the choice; the ten-fold step reads it from there and refuses to run when 0.90 stayed. As in the baseline, templates are never written to disk, and the list of images without a detected face stays in `~/data`.

## Deviations

None so far.
