"""Variant S: face template from the SFace neural network, run by ONNX Runtime."""

from pathlib import Path
from typing import Protocol

import cv2
import numpy as np
import numpy.typing as npt
import onnxruntime

from face_analysis.images import BgrImage, Landmarks, Template, require_bgr
from face_analysis.models import SFACE, load_verified

FACE_SIZE = 112
TEMPLATE_SIZE = 128

# Where SFace expects the five landmarks (order as in detection.Face), from OpenCV's FaceRecognizerSF
REFERENCE_LANDMARKS: Landmarks = np.array(
    [
        [38.2946, 51.6963],
        [73.5318, 51.5014],
        [56.0252, 71.7366],
        [41.5493, 92.3655],
        [70.7299, 92.2041],
    ],
    dtype=np.float32,
)


class EmbeddingModel(Protocol):
    """The network: a 1 x 3 x 112 x 112 RGB image to a 1 x 128 vector."""

    def __call__(self, blob: npt.NDArray[np.float32], /) -> npt.NDArray[np.float32]: ...


def load_sface(model_directory: Path) -> EmbeddingModel:
    """Load SFace on the CPU, with one thread, so that results do not depend on scheduling."""
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    # Errors only: the model file causes a harmless warning for each of its weights
    options.log_severity_level = 3
    session = onnxruntime.InferenceSession(
        load_verified(SFACE, model_directory), options, providers=["CPUExecutionProvider"]
    )
    input_name = session.get_inputs()[0].name

    def run(blob: npt.NDArray[np.float32], /) -> npt.NDArray[np.float32]:
        return np.asarray(session.run(None, {input_name: blob})[0], dtype=np.float32)

    return run


def alignment_matrix(landmarks: Landmarks) -> npt.NDArray[np.float64]:
    """Return the 2 x 3 similarity transform that best maps the landmarks onto the reference.

    Least squares over rotation, scale and shift, without reflection (Umeyama, 1991), as in
    OpenCV's ``FaceRecognizerSF``.
    """
    if landmarks.shape != (5, 2) or not np.isfinite(landmarks).all():
        raise ValueError("expected five finite landmarks")
    source = landmarks.astype(np.float64)
    target = REFERENCE_LANDMARKS.astype(np.float64)
    source_mean, target_mean = source.mean(axis=0), target.mean(axis=0)
    source_centered, target_centered = source - source_mean, target - target_mean
    variance = float((source_centered**2).sum()) / len(source)
    if variance == 0:
        raise ValueError("all landmarks are the same point")
    u, singular, vt = np.linalg.svd(target_centered.T @ source_centered / len(source))
    signs = np.array([1.0, np.sign(np.linalg.det(u) * np.linalg.det(vt))])
    rotation = u @ np.diag(signs) @ vt
    scale = float(singular @ signs) / variance
    shift = target_mean - scale * rotation @ source_mean
    return np.column_stack([scale * rotation, shift])


def align_face(image: BgrImage, landmarks: Landmarks) -> BgrImage:
    """Rotate, scale and cut out the face, so that its landmarks lie where SFace expects them."""
    require_bgr(image)
    aligned = cv2.warpAffine(
        image, alignment_matrix(landmarks), (FACE_SIZE, FACE_SIZE), flags=cv2.INTER_LINEAR
    )
    return np.asarray(aligned, dtype=np.uint8)


def sface_template(model: EmbeddingModel, aligned: BgrImage) -> Template:
    """Return the embedding of an aligned face, scaled to length 1."""
    require_bgr(aligned)
    if aligned.shape != (FACE_SIZE, FACE_SIZE, 3):
        raise ValueError(f"expected an aligned face, got {aligned.shape}")
    # SFace takes RGB values from 0 to 255, without any normalisation
    blob = aligned[:, :, ::-1].transpose(2, 0, 1)[np.newaxis].astype(np.float32)
    embedding = model(blob).reshape(-1)
    length = float(np.linalg.norm(embedding))
    if embedding.shape != (TEMPLATE_SIZE,) or not np.isfinite(length) or length == 0:
        raise ValueError("the model returned an invalid embedding")
    return (embedding / length).astype(np.float32)


def cosine_distance(a: Template, b: Template) -> float:
    """Return 1 minus the cosine similarity of two templates of length 1, from 0 to 2."""
    return float(1 - np.dot(a.astype(np.float64), b.astype(np.float64)))
