# LFW recognition baseline

How well do variants K (Haar cascade, LBP histograms) and S (YuNet, SFace) tell people apart, without attacks and without defence layers? This is the test of hypothesis H1: S separates people better than K.

The protocol below was committed before the first run on the data. Later changes are listed under [Deviations](#deviations).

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

## Running it

From the repository root, on a clean working tree:

```sh
uv run python -m face_experiments.lfw_baseline prepare      # download LFW and the models to ~/data
uv run python -m face_experiments.lfw_baseline development  # choose the distance for K
uv run python -m face_experiments.lfw_baseline ten-folds    # the result
```

Each run writes a JSON file to [`results/`](results/) with the commit, the checksums of the models and the data, the library versions, the processor and the seed. The commit is on the branch of the pull request, not on `main`, because of the squash merge; the tree hashes in `sources` identify the same code on `main` (`git rev-parse HEAD:libs/face-analysis`). Templates are never written to disk, and the list of images without a detected face stays in `~/data`, because file names in LFW are names of people.

## Deviations

None so far.
