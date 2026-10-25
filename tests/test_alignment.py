import numpy as np

from scripts.utils import ARCFACE_5PT_TEMPLATE, align_face, preprocess_face


def test_alignment_returns_sface_input_sized_crop():
    image = np.full((160, 160, 3), 90, dtype=np.uint8)
    source = ARCFACE_5PT_TEMPLATE + np.array([20, 25], dtype=np.float32)
    aligned = align_face(image, source)
    assert aligned is not None
    assert aligned.shape == (112, 112, 3)


def test_preprocess_aligned_face_has_sface_tensor_shape():
    aligned = np.full((112, 112, 3), 127, dtype=np.uint8)
    tensor = preprocess_face(aligned)
    assert tensor.shape == (1, 3, 112, 112)
    assert tensor.dtype == np.float32


def test_sface_preprocessing_preserves_raw_bgr_pixels():
    aligned = np.zeros((112, 112, 3), dtype=np.uint8)
    aligned[:, :, 0] = 17
    tensor = preprocess_face(aligned, normalization="raw_bgr")
    assert tensor[0, 0, 0, 0] == 17.0
