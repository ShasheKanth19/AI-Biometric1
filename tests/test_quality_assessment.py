"""
Regression tests for scripts/quality_assessment.py (UNMODIFIED in Phase 1 -
these confirm no cross-file breakage, per Section 24).
Uses the Haar cascade fallback (net=None) so no model binaries are needed.
"""
import numpy as np
import cv2
from scripts.quality_assessment import assess_image_quality


def test_no_face_image_rejected():
    blank = np.full((400, 400, 3), 127, dtype=np.uint8)
    metrics, face = assess_image_quality(blank, net=None)
    assert metrics["status"] == "FAIL"
    assert metrics["reason"] == "No faces detected"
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
