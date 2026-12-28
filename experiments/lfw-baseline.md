# LFW recognition baseline

**Result:** S separates people far better than K, and H1 is confirmed. At an FMR of 1%, S rejects 1.2% of the pairs that show one person, K 83.9%. Details: [Results](#results), [Limitations](#limitations).

How well do variants K (Haar cascade, LBP histograms) and S (YuNet, SFace) tell people apart, without attacks and without defence layers? This is the test of hypothesis H1: S separates people better than K.

The protocol below was [committed before the first run](https://github.com/Piotr-Gajewski/face-access-system/commit/91e8edabfc67f41df5751fab1165ded3e00810b8) on the data (`91e8eda` in #113; the squash merge folded it into one commit with the results, so the tag `protocol/lfw-baseline` keeps it). Later changes are listed under [Deviations](#deviations).

## Protocol

**Data.** [Labeled Faces in the Wild](https://people.cs.umass.edu/~elm/papers/lfw.pdf) (LFW), the original images, not the aligned ("funneled") ones: the door reader has no alignment step before the detector.

| View of LFW | Pairs | Used for |
|---|---|---|
| Development (`pairsDevTrain`, `pairsDevTest`) | 1100 + 500 of one person, as many of different people | Choosing the distance for K |
| Ten folds (`pairs.txt`) | 3000 of one person, 3000 of different people | The result |

No person appears in two folds. Nothing is trained, and no parameter except the thresholds and the distance for K is chosen on LFW.

**Parameters.** Fixed in advance:

- K: OpenCV's frontal face cascade with OpenCV's default parameters and a minimum face of 60 pixels; LBP as in [Ahonen et al. (2004)](https://doi.org/10.1007/978-3-540-24670-1_36): uniform patterns, 8 points, radius 2, 7 x 7 windows, not weighted.
- S: YuNet with OpenCV's default thresholds, alignment on five landmarks, SFace, cosine distance.

**Distance for K.** The paper uses the chi-square statistic, which pgvector does not have; the Hellinger distance is the Euclidean distance of square roots, which it has. Rule: Hellinger is used, unless on the development view the EER with chi-square is lower and the 95% interval of the difference excludes zero. Both are reported on the ten folds.

**Which face.** When several faces are found in an image, the one nearest to the centre is used, because the name in LFW belongs to that one.

**Metrics.**

- FNMR at an FMR of 1% (main) and 0.1% (secondary: only 3 of 3000 pairs). The threshold for a fold is the highest distance that keeps the FMR on the other nine within the target; errors are then counted over all folds. The FMR measured this way is reported too, because it can differ from the target.
- EER, over all pairs.
- Accuracy as the LFW report asks for: the mean over the folds and its standard error.

**Faces that are not detected.** The main FMR and FNMR use completed comparisons only. Images without a detected face are counted for each variant. A second set of numbers treats a missing face as a rejection; it shows whether a variant looks better only because it skipped hard images.

**Confidence intervals.** 95%, percentile bootstrap with 2000 replicates over people within folds, because pairs that share a person are not independent. Both variants get the same draws, so the interval of their difference is reported as well.

**H1 is confirmed** when the EER and the FNMR at an FMR of 1% are lower for S and the intervals of K and S do not overlap.

## Results

Measured on 2026-12-15; the numbers come from the files in [`results/`](results/). Percentages with 95% confidence intervals, completed comparisons only:

| Ten folds, 6000 pairs | K, Hellinger | K, chi-square | S, cosine |
|---|---|---|---|
| EER | 34.67 [33.00, 36.54] | 34.34 [32.61, 36.23] | **1.19** [0.77, 1.56] |
| FNMR at an FMR of 1% | 83.92 [81.04, 88.36] | 83.42 [80.32, 87.90] | **1.22** [0.71, 1.71] |
| FNMR at an FMR of 0.1% (secondary) | 93.17 [88.97, 95.60] | 91.86 [88.50, 94.87] | **1.84** [1.01, 2.90] |
| Accuracy, mean ± standard error | 66.09 ± 0.66 | 66.07 ± 0.66 | **99.10** ± 0.16 |
| Images without a detected face, of 7701 | 18 (0.23) | 18 (0.23) | 70 (0.91) |
| Pairs without a comparison | 40 | 40 | 115 |

The measured FMR is close to the target: 1.01 (K, Hellinger) and 1.05 (S) at 1%, 0.10 for both at 0.1%.

**H1 is confirmed.** S minus K (Hellinger) is -33.48 percentage points [-35.44, -31.84] for the EER and -82.70 [-87.22, -79.79] for the FNMR at an FMR of 1%.

**Distance for K: Hellinger.** On the development view the EER is 35.48 [33.17, 37.73] with Hellinger and 35.10 [32.66, 37.38] with chi-square. The difference, -0.38 points [-1.32, 0.51], includes zero, so the rule keeps Hellinger and pgvector needs no extra distance.

**A missing face counted as a rejection** does not change the conclusion. It hardly matters for K (EER 34.73), but more than doubles the errors of S: EER 2.87 [2.16, 3.63], FNMR at an FMR of 1% 3.17 [2.36, 3.93]. So most errors of S in this treatment come from the detector, not from recognition.

**Repeatability.** A second run of both views from the same commit on the same computer gave byte-identical files. Another processor or another version of a library may change the last digits.

## Limitations

- **LFW favours the detector of K.** Its images are [detections of a Viola-Jones detector](https://people.cs.umass.edu/~elm/papers/lfw.pdf), the same family as the Haar cascade, so faces that such a detector misses are hardly in it. The 0.23% of K is too low for other data, and the numbers do not show that the cascade detects better than YuNet.
- **The training data of SFace is not known.** [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) does not name it. If it shares people with LFW, the result of S is too good.
- **K is a plain baseline.** It has no alignment and no window weights, so part of the difference comes from the alignment in S, not from the network alone.
- **Press photos are not door photos.** A near-infrared camera, its light and people who cooperate may change both results.
- **The YuNet threshold of 0.9 was not chosen on data.** With 0.8, chosen on the development view in a [separate experiment](yunet-threshold.md#results), S finds a face in every image of the ten folds, and its EER with a missing face counted as a rejection falls from 2.87% to 0.80%. The numbers here stay those of 0.9, which this protocol fixed.
- **Nothing here is about attacks.** A photo of an enrolled person may pass either variant; that is hypothesis H2.

OpenCV Zoo reports an accuracy of 99.40% for SFace on LFW, and this run gives 99.10%. The evaluation there uses prepared face boxes instead of running the detector, which may explain the difference; this was not checked.

## Running it

From the repository root, on a clean working tree:

```sh
uv run python -m face_experiments.lfw_baseline prepare      # download LFW and the models to ~/data
uv run python -m face_experiments.lfw_baseline development  # choose the distance for K
uv run python -m face_experiments.lfw_baseline ten-folds    # the result
```

Each run writes a JSON file to [`results/`](results/) with the commit, the checksums of the models and the data, the library versions, the processor and the seed. The commit is on the branch of the pull request, not on `main`, because of the squash merge; the tree hashes in `sources` identify the same code on `main` (`git rev-parse HEAD:libs/face-analysis/src`); they cover code only, so a change to documentation does not change them. Templates are never written to disk, and the list of images without a detected face stays in `~/data`, because file names in LFW are names of people.

## Deviations

None so far.
