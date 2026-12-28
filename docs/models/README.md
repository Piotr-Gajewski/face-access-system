# Model registry

Every model file that the system or an experiment runs: where it comes from, under which licence, what it was trained on, and how to tell that the file is the right one. The weights are not in this repository.

This is the model registry of the project. MLflow tracks experiment runs from phase 2, when the study compares trained versions of its own model; it does not replace this registry.

## Registry

| Model | Version | Role | Variant | Source | Licence | Licence checked | Training data | SHA-256 | Card |
|---|---|---|---|---|---|---|---|---|---|
| YuNet | 2023mar | face detection, five landmarks | S | [OpenCV Zoo `48b10fa`](https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/face_detection_yunet_2023mar.onnx) | [MIT](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/LICENSE) | 2026-12-22 | WIDER Face training set, relabelled with RetinaFace, according to the [training repository](https://github.com/ShiqiYu/libfacedetection.train/blob/a61a428929148171b488f024b5d6774f93cdbc13/README.md#preparation) that the [OpenCV Zoo README](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/README.md) names as the source of the model | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` | [YuNet](yunet.md) |
| SFace | 2021dec | face recognition, 128-value embedding | S | [OpenCV Zoo `48b10fa`](https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/face_recognition_sface_2021dec.onnx) | [Apache-2.0](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/LICENSE) | 2026-12-22 | unknown: neither the [OpenCV Zoo README](https://github.com/opencv/opencv_zoo/blob/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/README.md) nor the [authors' README](https://github.com/zhongyy/SFace/blob/main/README.md) says which data set this file was trained on; the abstract there reports models trained on CASIA-WebFace, VGGFace2 and MS-Celeb-1M. Unknown too: whether its identities overlap with LFW | `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79` | [SFace](sface.md) |
| Haar frontal face cascade | OpenCV 4.14.0 | face detection | K | [OpenCV `0654a42`](https://raw.githubusercontent.com/opencv/opencv/0654a42e19215ef25b1d367d822f3c630447e7c7/data/haarcascades/haarcascade_frontalface_default.xml) (tag 4.14.0), shipped in the `opencv-python-headless` wheel | [Intel License Agreement](https://github.com/opencv/opencv/blob/0654a42e19215ef25b1d367d822f3c630447e7c7/data/haarcascades/haarcascade_frontalface_default.xml#L2-L44) | 2026-12-22 | unknown: the header of the file names only its author, Rainer Lienhart, and the [`data/readme.txt`](https://github.com/opencv/opencv/blob/0654a42e19215ef25b1d367d822f3c630447e7c7/data/readme.txt) of OpenCV does not describe it | `0f7d4527844eb514d4a4948e822da90fbb16a34a0bbbbc6adc6498747a5aafb0` | [Haar cascade](haar-frontal-face.md) |

[`models.py`](../../libs/face-analysis/src/face_analysis/models.py) pins the same name, version, SHA-256, licence and source in code. [`test_registry.py`](../../libs/face-analysis/tests/test_registry.py) fails when this table and the code disagree, so a change of model changes both in one pull request.

Notes:

- **Licences** are read from the primary source at the pinned commit: the `LICENSE` file next to each model in OpenCV Zoo, and the header of the cascade file in OpenCV. The licence of the cascade is a BSD-style licence with no SPDX identifier; SPDX `Intel` is a different text, which adds an export clause. All three licences allow redistribution if the licence text comes with the file (D102).
- **Unknown** training data stays "unknown", with the places that were searched. Find it in a primary source before writing anything else.
- **LBP** in variant K has no trained weights, so it has no row.
- **The cascade** is not downloaded. OpenCV ships it, and its checksum is the same as that of the file at the tag. A new OpenCV version that changes the file fails its checksum and needs a new row.

## Download and verify the weights

This is the only way to get the weights; other documents link here. From the repository root, after `uv sync`:

```sh
uv run python -m face_analysis.models download ~/data/models
```

It downloads YuNet and SFace with their licence texts from their pinned sources over HTTPS, keeps a file only when its SHA-256 matches the registry, and prints the checksums. A file that is already there is verified instead of downloaded again; a file with other content is an error and stays as it is, so look at it before deleting it. Keep the weights outside the repository: `~/data/models` is what the experiments use.

The same command runs in the build of the biometric-service image, with the virtual environment of the image (D102, #27). The [LFW baseline](../../experiments/lfw-baseline.md#running-it) calls it in its `prepare` step.

## Checked before use

Downloading is not the only check. Every model is loaded through `load_verified`, which reads the file once, compares its SHA-256 with the pinned one and returns those bytes; the model is built from them and the file is never opened again. A file that changes between the check and the use therefore cannot be the one that runs. This holds for the Haar cascade too: OpenCV reads it from the verified bytes in memory, not from its path.

## Model cards

Each model gets a card made from [the template](model-card-template.md): intended use, source and licence, training data, evaluation, limitations and risks:

- [YuNet 2023mar](yunet.md), face detection in variant S
- [SFace 2021dec](sface.md), face recognition in variant S
- [Haar frontal face cascade](haar-frontal-face.md), face detection in variant K

The evaluation on each card links our LFW result; the alignment and the LBP histograms have no trained weights, so they have no card.
