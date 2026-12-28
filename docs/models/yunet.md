# Model card: YuNet 2023mar

Card of one model file of the [model registry](README.md). Every fact comes from a primary source or from a result file of this repository; figures that others report are labelled as theirs.

Sources checked: 2026-12-22

## Model

| | |
|---|---|
| Name and version | YuNet 2023mar, file `face_detection_yunet_2023mar.onnx` |
| Role | Face detection: a box, five landmarks and a score for each face |
| Variant | S, no defence layer |
| Architecture | Anchor-free convolutional detector for edge devices, about 76 thousand parameters according to the paper: [Wu, Peng and Yu (2023), "YuNet: A Tiny Millisecond-level Face Detector"](https://doi.org/10.1007/s11633-023-1423-y), *Machine Intelligence Research* 20(5), 656–665 |
| SHA-256 | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`, the same as in the [registry](README.md#registry) |

## Intended use

The first step of variant S: find the faces in a whole camera frame. The input is a BGR image of any size, and the input size of the network is set to the size of the frame. OpenCV's `FaceDetectorYN` runs the model from the bytes whose checksum was verified, with a score threshold of 0.8, chosen on LFW instead of OpenCV's default of 0.9 ([experiment](../../experiments/yunet-threshold.md)), and OpenCV's default non-maximum suppression threshold of 0.3 ([`detection.py`](../../libs/face-analysis/src/face_analysis/detection.py)).

The output that is used: the box, to choose one face when there are several (the LFW baseline takes the one nearest to the centre), and the five landmarks (eyes, nose tip, mouth corners), which align the face for [SFace](sface.md). Alignment is code of this project without trained weights, so it has no card of its own.

So far the [LFW baseline](../../experiments/lfw-baseline.md), which keeps the threshold of 0.9 fixed by its protocol, and the [threshold experiment](../../experiments/yunet-threshold.md) use the model. The biometric-service will use it for the verification flow (#27).

## Out-of-scope use

- Deciding about access on its own: a detected face says nothing about who the person is or whether the face is live. The decision is made only on the server.
- Finding or tracking people in public spaces or in recordings of people who did not agree to it.
- Counting people or estimating their age, sex or other attributes: the model was not trained or evaluated for that.
- Faces outside the size it was trained for (see [Limitations and risks](#limitations-and-risks)).

## Source and licence

- Source: [OpenCV Zoo at commit `48b10fa`](https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/face_detection_yunet_2023mar.onnx). The [OpenCV Zoo README](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/README.md) names the [training repository at `a61a428`](https://github.com/ShiqiYu/libfacedetection.train/tree/a61a428929148171b488f024b5d6774f93cdbc13) as the source of the model.
- Licence: [MIT](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/LICENSE), copyright 2020 Shiqi Yu. The README there says that all files in the directory are under it.
- Redistribution: allowed, also in a container image, if the copyright notice and the licence text come with the weights (D102).
- Conditions or restrictions: keep the notice; no non-commercial clause.

## Training data

- Data set: the training set of [WIDER Face](http://shuoyang1213.me/WIDERFACE/), relabelled by the authors with RetinaFace.
- Where it was looked for: the [README of the training repository](https://github.com/ShiqiYu/libfacedetection.train/blob/a61a428929148171b488f024b5d6774f93cdbc13/README.md#preparation), which the OpenCV Zoo README links for details on training. Neither says whether the 2023mar file was trained with exactly these settings.
- Overlap with evaluation data: none known with LFW. WIDER Face is a detection data set, and identities do not matter for detection.
- Licence of the data set: the WIDER Face homepage says "Creative Common License (cc by-nc-nd)". It does not say whether this covers the images, the annotations or the page. The authors release the weights under MIT. Whether the licence of the training images restricts the weights was not checked further; this project is non-commercial research.

## Evaluation

| Data | Metric | Result | Source |
|---|---|---|---|
| LFW, all 7701 images of the ten folds, score threshold 0.8 | Images without a detected face | 0 | [result file](../../experiments/results/yunet-threshold-ten-folds.json), `results.detection["S 0.80"]` |
| LFW, the same images, score threshold 0.8 | Images with several detected faces | 1175 | the same |
| LFW, ten folds, variant S at 0.8, a missing face counted as a rejection | EER | 0.80% [0.46, 1.09] | the same, `results.recognition["S 0.80 cosine"]` |
| LFW, all 7701 images of the ten folds, score threshold 0.9 | Images without a detected face | 70 (0.91%) | [result file](../../experiments/results/lfw-baseline-ten-folds.json), `results.detection.S` |
| LFW, the same images, score threshold 0.9 | Images with several detected faces | 511 | the same |
| LFW, ten folds, 6000 pairs | Pairs without a comparison, because an image had no face | 115 | the same |
| LFW, ten folds, variant S at 0.9, a missing face counted as a rejection | EER | 2.87% [2.16, 3.63] (1.19% with completed comparisons only) | the same, `results.recognition["S cosine"]` |
| WIDER Face validation set | AP easy, medium, hard | 0.8844, 0.8656, 0.7503 (OpenCV Zoo's figure for this file) | [OpenCV Zoo README](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/README.md) |
| WIDER Face validation set | AP easy, medium, hard | 0.834, 0.824, 0.708 (training repository's figure, score threshold 0.3, one scale) | [training repository README](https://github.com/ShiqiYu/libfacedetection.train/blob/a61a428929148171b488f024b5d6774f93cdbc13/README.md#evaluation-on-wider-face) |
| WIDER Face validation set, hard subset | mAP, one scale | 81.1% (authors' figure for the model in the paper) | [abstract of the paper](https://doi.org/10.1007/s11633-023-1423-y) |

This project has no ground truth of faces in LFW, so it measures how often YuNet finds no face, not its precision. The LFW result is a result of the whole variant S, YuNet with alignment and SFace ([protocol](../../experiments/lfw-baseline.md)). The recognition part is on the [SFace card](sface.md). At the threshold of 0.9, counting a missing face as a rejection more than doubles the errors of variant S, so most of its errors on LFW come from the detector ([results](../../experiments/lfw-baseline.md#results)). At 0.8, chosen on the development view, YuNet finds a face in every image of the ten folds, and the EER falls to 0.80% ([results](../../experiments/yunet-threshold.md#results)). A lower threshold also gives more images with several detections; on LFW the face nearest to the centre is still the right one, but false detections in frames without a face were not measured.

The three figures for WIDER Face differ. The OpenCV Zoo figure is the main one, because it was measured on this file with the [OpenCV Zoo evaluation tool](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/tools/eval/README.md#widerface). None of the sources explains the differences, and the paper does not say whether its model is this file.

## Limitations and risks

- Near-infrared images: the door reader has a NoIR camera without an infrared filter, so its colours are distorted, and an 850 nm illuminator is planned for layer D. WIDER Face is a set of colour photographs in visible light, so behaviour on near-infrared images is unknown until it is measured.
- Face size: the OpenCV Zoo README says that the model detects faces of about 10 × 10 to 300 × 300 pixels "due to the training scheme". A person close to a high-resolution camera may give a larger face, so the frame has to be scaled down first.
- Small and turned faces: below about 10 × 10 pixels nothing is detected, and the hard subset of WIDER Face has the lowest AP of the three. This project has not measured how the angle of the head matters. In LFW, 70 images had no detected face at the threshold of 0.9 and none at 0.8; why was not examined, because the images are not looked at ([AGENTS.md](../../AGENTS.md#research-data)).
- Differences between demographic groups: not measured. Neither the OpenCV Zoo README, the training repository nor the paper reports them.
- Attacks: the detector finds a face in a printed photo, on a screen or in an injected frame just as in a live face. Defence layers P and W are there for that; YuNet is not one of them.
- Other: the 2023mar file has a fixed input shape. OpenCV 4.x runs it at the shape of each image. The OpenCV Zoo README says that the ONNX Runtime engine of OpenCV 5 needs a dynamic shape for images of different sizes, which its 2026may file has, so moving to OpenCV 5 means a new row in the registry (D95). The LFW result was measured with `opencv-python-headless` 4.14.0.94 on one processor ([result file](../../experiments/results/lfw-baseline-ten-folds.json), `environment`).
