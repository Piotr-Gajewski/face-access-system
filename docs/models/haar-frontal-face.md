# Model card: Haar frontal face cascade, OpenCV 4.14.0

Card of one model file of the [model registry](README.md). Every fact comes from a primary source or from a result file of this repository; figures that others report are labelled as theirs.

Sources checked: 2026-12-22

## Model

| | |
|---|---|
| Name and version | Haar frontal face cascade as shipped with OpenCV 4.14.0, file `haarcascade_frontalface_default.xml` |
| Role | Face detection: a square box for each face, without landmarks or a score |
| Variant | K, no defence layer |
| Architecture | Boosted cascade of Haar-like features ([Viola and Jones, 2001](https://doi.org/10.1109/CVPR.2001.990517)): 25 stages over a 24 × 24 window. The header of the file calls it a "stump-based 24x24 discrete(?) adaboost frontal face detector" created by Rainer Lienhart and names no paper. His paper on an extended set of Haar-like features is [Lienhart and Maydt (2002)](https://doi.org/10.1109/ICIP.2002.1038171); whether this file comes from it is not stated. |
| SHA-256 | `0f7d4527844eb514d4a4948e822da90fbb16a34a0bbbbc6adc6498747a5aafb0`, the same as in the [registry](README.md#registry) |

## Intended use

The first step of variant K, the plain baseline without a neural network: find the faces in a whole camera frame. The frame is turned grey, and OpenCV's `CascadeClassifier.detectMultiScale` runs with OpenCV's default scale factor 1.1 and three neighbours, and a minimum face of 60 pixels, which drops small false detections such as parts of a larger face ([`detection.py`](../../libs/face-analysis/src/face_analysis/detection.py)). OpenCV reads the cascade from the bytes whose checksum was verified, not from its path ([registry](README.md#checked-before-use)).

The output that is used: the box, to choose one face when there are several (the LFW baseline takes the one nearest to the centre). The box is cut out, turned grey and scaled to 130 × 130 pixels for the LBP histograms ([`lbp.py`](../../libs/face-analysis/src/face_analysis/lbp.py)). LBP has no trained weights, so it has no card. The cascade gives no landmarks, so variant K has no alignment.

So far the [LFW baseline](../../experiments/lfw-baseline.md) uses the cascade.

## Out-of-scope use

- Deciding about access on its own: a detected face says nothing about who the person is or whether the face is live. The decision is made only on the server.
- Finding or tracking people in public spaces or in recordings of people who did not agree to it.
- Faces that are not frontal: the file is a frontal face detector.
- A strong detector for comparison: variant K is a plain baseline, and the cascade is there to show what a method without neural networks achieves.

## Source and licence

- Source: [OpenCV at commit `0654a42`](https://raw.githubusercontent.com/opencv/opencv/0654a42e19215ef25b1d367d822f3c630447e7c7/data/haarcascades/haarcascade_frontalface_default.xml) (tag 4.14.0). It is not downloaded: the `opencv-python-headless` wheel ships it, and its checksum is the same as that of the file at the tag ([registry](README.md#registry)).
- Licence: [Intel License Agreement For Open Source Computer Vision Library](https://github.com/opencv/opencv/blob/0654a42e19215ef25b1d367d822f3c630447e7c7/data/haarcascades/haarcascade_frontalface_default.xml#L2-L44), copyright 2000 Intel Corporation, in the header of the file. [`data/readme.txt`](https://github.com/opencv/opencv/blob/0654a42e19215ef25b1d367d822f3c630447e7c7/data/readme.txt) of OpenCV says that some cascades have a special licence written in the file. It is a BSD-style licence with no SPDX identifier; SPDX `Intel` is a different text ([registry notes](README.md#registry)).
- Redistribution: allowed. In binary form, the copyright notice, the conditions and the disclaimer must be reproduced in the documentation or other materials that come with it. The header of the file carries them, and the file goes wherever the OpenCV wheel goes.
- Conditions or restrictions: the name of Intel may not be used to endorse or promote derived products; no non-commercial clause.

## Training data

- Data set: unknown.
- Where it was looked for: the header of the file, which names only its author, Rainer Lienhart; [`data/readme.txt`](https://github.com/opencv/opencv/blob/0654a42e19215ef25b1d367d822f3c630447e7c7/data/readme.txt) of OpenCV, which does not describe it. The paper of Lienhart and Maydt was not used as a source of training data, because nothing links it to this file.
- Overlap with evaluation data: unknown for the people. LFW itself was built from [detections of a Viola-Jones detector](https://people.cs.umass.edu/~elm/papers/lfw.pdf), the same family as this cascade, so LFW favours it (see [Evaluation](#evaluation)).
- Licence of the data set: unknown, because the data set is unknown.

## Evaluation

| Data | Metric | Result | Source |
|---|---|---|---|
| LFW, all 7701 images of the ten folds | Images without a detected face | 18 (0.23%) | [result file](../../experiments/results/lfw-baseline-ten-folds.json), `results.detection.K` |
| LFW, the same images | Images with several detected faces | 717 | the same |
| LFW, ten folds, 6000 pairs | Pairs without a comparison, because an image had no face | 40 | the same |
| LFW, ten folds, 5960 pairs with a completed comparison, variant K with Hellinger distance | EER | 34.67% [33.00, 36.54] | the same, `results.recognition["K hellinger"]` |
| LFW, the same pairs | FNMR at an FMR of 1% | 83.92% [81.04, 88.36] | the same |
| LFW, all 6000 pairs, a missing face counted as a rejection | EER | 34.73% [33.11, 36.61] | the same |

No figure of the authors for this file was found.

Our figures come with 95% bootstrap intervals over people ([protocol](../../experiments/lfw-baseline.md#protocol)). The error rates are results of the whole variant K, the cascade with LBP histograms; the detector hardly changes them, because counting a missing face as a rejection moves the EER by less than a tenth of a point. The low share of missed faces is not a measure of the cascade for door images: LFW was built with a detector of the same family, so faces that such a detector misses are hardly in it ([limitations of the baseline](../../experiments/lfw-baseline.md#limitations)). It does not show that the cascade detects better than [YuNet](yunet.md#evaluation).

## Limitations and risks

- Near-infrared images: the door reader has a NoIR camera without an infrared filter, so its colours are distorted, and an 850 nm illuminator is planned for layer D. The cascade works on grey images, but its training data is unknown, so behaviour on near-infrared images is unknown until it is measured.
- Small and turned faces: faces smaller than the minimum of 60 pixels are not detected with our setting, and the cascade is made for frontal faces. How much a turned head matters was not measured; LFW holds mostly frontal press photos.
- Several faces: 717 of 7701 LFW images gave more than one box. Whether these are other people in the photo or false detections was not examined, because the images are not looked at ([AGENTS.md](../../AGENTS.md#research-data)).
- Differences between demographic groups: not measured, and no source reports them for this file.
- Attacks: the cascade finds a face in a printed photo, on a screen or in an injected frame just as in a live face. Defence layers P and W are there for that; the cascade is not one of them.
- Other: OpenCV 5 moved `CascadeClassifier` to `opencv_contrib`, so the project keeps OpenCV below 5; moving to 5 is a separate decision, because it may change the result of K (D95). A new OpenCV version that changes the file fails its checksum and needs a new row in the registry. The LFW result was measured with `opencv-python-headless` 4.14.0.94 ([result file](../../experiments/results/lfw-baseline-ten-folds.json), `environment`).
