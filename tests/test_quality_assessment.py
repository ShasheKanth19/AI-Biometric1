"""
Regression tests for scripts/quality_assessment.py (UNMODIFIED in Phase 1 -
these confirm no cross-file breakage, per Section 24).
Uses the Haar cascade fallback (net=None) so no model binaries are needed.
"""
import numpy as np
import cv2
from scripts.quality_assessment import assess_image_quality


class _SingleFaceNet:
    """Minimal SSD-shaped detector result for quality-gate unit tests."""
    def setInput(self, _blob):
        pass

    def forward(self):
        # confidence, x1, y1, x2, y2: a centered 50%-of-frame face box
        detection = np.array([0, 0, 0.99, 0.25, 0.25, 0.75, 0.75], dtype=np.float32)
        return detection.reshape(1, 1, 1, 7)


class _TwoFaceNet:
    """Minimal SSD-shaped detector with two separate face detections."""
    def setInput(self, _blob):
        pass

    def forward(self):
        detections = np.array([
            [0, 0, 0.99, 0.10, 0.10, 0.40, 0.40],
            [0, 0, 0.98, 0.60, 0.60, 0.90, 0.90],
        ], dtype=np.float32)
        return detections.reshape(1, 1, 2, 7)


def test_no_face_image_rejected():
    blank = np.full((400, 400, 3), 127, dtype=np.uint8)
    metrics, face = assess_image_quality(blank, net=None)
    assert metrics["status"] == "FAIL"
    assert metrics["reason"] == "No faces detected"
    assert face is None


def test_multiple_faces_are_rejected():
    image = np.full((400, 400, 3), 127, dtype=np.uint8)
    metrics, face = assess_image_quality(image, net=_TwoFaceNet())
    assert metrics["face_count"] == 2
    assert metrics["status"] == "FAIL"
    assert metrics["reason"] == "Multiple faces detected"
    assert face is None


def test_too_dark_image_metrics_present():
    dark = np.full((400, 400, 3), 5, dtype=np.uint8)
    metrics, face = assess_image_quality(dark, net=None)
    assert metrics["status"] == "FAIL"
    assert metrics["brightness_score"] < 40


def test_too_bright_image_metrics_present():
    bright = np.full((400, 400, 3), 250, dtype=np.uint8)
    metrics, face = assess_image_quality(bright, net=None)
    assert metrics["status"] == "FAIL"
    assert metrics["brightness_score"] > 220


def test_invalid_none_image_returns_fail():
    metrics, face = assess_image_quality(None, net=None)
    assert metrics["status"] == "FAIL"
    assert face is None


def test_metrics_dict_has_required_keys():
    blank = np.full((400, 400, 3), 127, dtype=np.uint8)
    metrics, _ = assess_image_quality(blank, net=None)
    for key in ["blur_score", "brightness_score", "face_count", "status", "reason"]:
        assert key in metrics


def test_blur_is_measured_on_detected_face_not_smooth_background():
    image = np.full((400, 400, 3), 127, dtype=np.uint8)
    # A sharp checkerboard face on a deliberately smooth background.
    checker = (np.indices((200, 200)).sum(axis=0) % 2 * 255).astype(np.uint8)
    image[100:300, 100:300] = cv2.cvtColor(checker, cv2.COLOR_GRAY2BGR)

    metrics, _ = assess_image_quality(image, net=_SingleFaceNet())

    assert metrics["status"] == "PASS"
    assert metrics["blur_score"] >= 100
