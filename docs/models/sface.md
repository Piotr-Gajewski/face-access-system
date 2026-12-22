# Model card: SFace 2021dec

Card of one model file of the [model registry](README.md). Every fact comes from a primary source or from a result file of this repository; figures that others report are labelled as theirs.

Sources checked: 2026-12-22

## Model

| | |
|---|---|
| Name and version | SFace 2021dec, file `face_recognition_sface_2021dec.onnx` |
| Role | Face recognition: a 128-value embedding of an aligned face |
| Variant | S, no defence layer |
| Architecture | MobileFaceNet trained with the SFace loss, according to the [OpenCV Zoo README](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/README.md). Loss: [Zhong et al. (2021), "SFace: Sigmoid-Constrained Hypersphere Loss for Robust Face Recognition"](https://doi.org/10.1109/TIP.2020.3048632), *IEEE Transactions on Image Processing* 30, 2587–2598 ([arXiv:2205.12010](https://arxiv.org/abs/2205.12010)). The paper itself reports ResNet networks only and does not mention MobileFaceNet. |
| SHA-256 | `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79`, the same as in the [registry](README.md#registry) |

## Intended use

The second step of variant S: turn a detected face into a template that can be compared with the enrolled ones. [YuNet](yunet.md) gives five landmarks; the face is rotated, scaled and cut out to 112 × 112 pixels so that the landmarks lie where SFace expects them. This alignment is code of this project without trained weights, a similarity transform onto the reference points of OpenCV's `FaceRecognizerSF` ([`sface.py`](../../libs/face-analysis/src/face_analysis/sface.py)).

The network gets the aligned face as RGB values from 0 to 255, without normalisation, and runs in ONNX Runtime on the CPU with one thread, so that results do not depend on scheduling. Its 128 values are scaled to length 1 and compared by cosine distance; the threshold is chosen for a target FMR on data that is not the test data ([protocol](../../experiments/lfw-baseline.md#protocol)).

So far the [LFW baseline](../../experiments/lfw-baseline.md) uses the model. The biometric-service will return its embedding over HTTP (#27).

## Out-of-scope use

- Deciding about access on its own: a match says nothing about whether the face is live. The decision is made only on the server, after the defence layers of the variant.
- Identification, one face against many people, and search in public spaces or in recordings of people who did not agree to it. The project verifies a claimed person against the templates of the enrolled people.
- Estimating age, sex or other attributes from the embedding.
- Faces that were not aligned on five landmarks, or aligned differently.
- Storing or publishing embeddings of real people outside the system: they are biometric data ([AGENTS.md](../../AGENTS.md#never-commit)).

## Source and licence

- Source: [OpenCV Zoo at commit `48b10fa`](https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/face_recognition_sface_2021dec.onnx). The OpenCV Zoo README says that the ONNX file was converted from the [authors' code base](https://github.com/zhongyy/SFace) by Chengrui Wang and that the model was contributed by Yaoyao Zhong, the first author of the paper.
- Licence: [Apache-2.0](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/LICENSE). The README there says that all files in the directory are under it.
- Redistribution: allowed, also in a container image, if the licence text comes with the weights (D102).
- Conditions or restrictions: those of Apache-2.0, such as keeping the licence and stating changes to the files; no non-commercial clause.

## Training data

- Data set: unknown.
- Where it was looked for: the [OpenCV Zoo README](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/README.md), the [authors' README](https://github.com/zhongyy/SFace/blob/main/README.md) and the [paper](https://arxiv.org/abs/2205.12010). The paper trains ResNet networks on CASIA-WebFace, VGGFace2 and MS1MV2; its abstract names MS-Celeb-1M for the last. It does not mention MobileFaceNet, so none of these can be assigned to this file.
- Overlap with evaluation data: unknown. If the training data shares people with LFW, our LFW result is too good ([limitations of the baseline](../../experiments/lfw-baseline.md#limitations)).
- Licence of the data set: unknown, because the data set is unknown.

## Evaluation

| Data | Metric | Result | Source |
|---|---|---|---|
| LFW, ten folds, 5885 pairs with a completed comparison | EER | 1.19% [0.77, 1.56] | [result file](../../experiments/results/lfw-baseline-ten-folds.json), `results.recognition["S cosine"]` |
| LFW, the same pairs | FNMR at an FMR of 1% | 1.22% [0.71, 1.71] | the same |
| LFW, the same pairs | FNMR at an FMR of 0.1% | 1.84% [1.01, 2.90] | the same |
| LFW, the same pairs | Accuracy, mean over folds ± standard error | 99.10% ± 0.16 | the same |
| LFW | Accuracy | 99.40% (OpenCV Zoo's figure for this file) | [OpenCV Zoo README](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/README.md) |

Our figures come with 95% bootstrap intervals over people ([protocol](../../experiments/lfw-baseline.md#protocol)). They are results of the whole variant S, YuNet with alignment and SFace. Pairs where YuNet found no face are left out here; counted as rejections, they give an EER of 2.87%, which is on the [YuNet card](yunet.md#evaluation).

The OpenCV Zoo figure was measured with its [evaluation tool](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/tools/eval/README.md#lfw), which reads a box with landmarks saved in advance for the main face of every image, found with YuNet, instead of running the detector, so no pair is left out. That may explain why it is higher than ours; this was not checked. The paper's LFW figures are for ResNet networks, not for this file, so they are not listed.

## Limitations and risks

- Near-infrared images: the door reader has a NoIR camera without an infrared filter, so its colours are distorted, and an 850 nm illuminator is planned for layer D. The training data is unknown, but the network takes colour images, and the data sets of the paper are photographs in visible light. Behaviour on near-infrared images is unknown until it is measured.
- Small and turned faces: the face is scaled to 112 × 112 pixels, so a small face gives a blurred input. Turned faces depend on landmarks that may be wrong. Neither was measured; LFW holds mostly frontal press photos.
- Differences between demographic groups: not measured. Neither the OpenCV Zoo README, the authors' README nor the paper reports them for this file.
- Attacks: SFace matches a printed photo, a screen or an injected frame of an enrolled person just as the live face: nothing in it tells them apart. Defence layers P and W are there for that; how often such attacks pass without them is what hypothesis H2 measures.
- Other: the embedding depends on the alignment. Our own code reproduces the transform of OpenCV's `FaceRecognizerSF`; a change of it or of the landmarks changes the templates, so enrolled templates have to be made again. The LFW result was measured with ONNX Runtime 1.32.0 on one processor; another processor or version may change the last digits ([results](../../experiments/lfw-baseline.md#results)).
