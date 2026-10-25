import os
import cv2

BASE_DIR = os.path.dirname(os.path.dirname(__file__))

class Config:
    # Database
    DB_PATH = os.path.join(BASE_DIR, "outputs", "embeddings.db")
    
    # AI Models
    MODELS_DIR = os.path.join(BASE_DIR, "models")
    # SFace is a maintained OpenCV recognition model paired with YuNet.  Its
    # ONNX graph performs input normalization internally, so preprocessing
    # must pass aligned BGR pixels without external mean/std normalization.
    ONNX_MODEL_PATH = os.path.join(MODELS_DIR, "face_recognition_sface_2021dec.onnx")
    EMBEDDING_MODEL_NAME = "opencv_sface_2021dec"
    DETECTOR_PROTO_PATH = os.path.join(MODELS_DIR, "deploy.prototxt")
    DETECTOR_MODEL_PATH = os.path.join(MODELS_DIR, "res10_300x300_ssd_iter_140000.caffemodel")
    # YuNet supplies the five facial landmarks used to align SFace input.
    LANDMARK_MODEL_PATH = os.path.join(MODELS_DIR, "face_detection_yunet_2023mar.onnx")
    HAAR_CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    
    # Quality Assessment
    MIN_BRIGHTNESS = 40
    MAX_BRIGHTNESS = 220
    MIN_BLUR_SCORE = 100
    MIN_FACE_SIZE_PCT = 5.0
    MIN_FACE_CONFIDENCE = 0.5
    # YuNet's landmark confidence is independent from the SSD quality-gate
    # confidence above.  0.90 rejected clear, frontal real photos during
    # validation; 0.60 still rejects low-confidence detections while allowing
    # usable faces to reach the alignment stage.
    LANDMARK_SCORE_THRESHOLD = 0.60
    LANDMARK_NMS_THRESHOLD = 0.30
    
    # Enrollment
    MIN_ENROLL_IMAGES = 3
    MAX_ENROLL_IMAGES = 5
    # Enrollment integrity thresholds are separate from authentication. They
    # remain unset until validated on authorized development data (G2).
    WITHIN_ENROLLMENT_MIN_COSINE = None
    CROSS_ID_NEAR_DUPLICATE_MIN_COSINE = None
    
    # Verification
    TOP_K = 5
    MATCH_THRESHOLD = 0.60
    MARGIN_THRESHOLD = 0.10
    
    # Confidence
    CONFIDENCE_WEIGHT_SIMILARITY = 0.5
    CONFIDENCE_WEIGHT_MARGIN = 0.3
    CONFIDENCE_WEIGHT_QUALITY = 0.2

    # Confidence level boundaries (UNCALIBRATED — see AUDIT_REPORT.md).
    # These are placeholder acceptance thresholds, not statistically validated.
    CONFIDENCE_LOW_THRESHOLD = 0.50   # below this -> UNKNOWN regardless of similarity
    CONFIDENCE_HIGH_THRESHOLD = 0.75  # at/above this -> MATCH_HIGH_CONFIDENCE reason

    # margin_score (top1 - top2) is not naturally bounded to [0,1]; this cap
    # defines what margin value is treated as "fully confident" for the
    # confidence formula. Documented calibration parameter, not derived from data.
    MARGIN_NORMALIZATION_CAP = 0.30

    # Embedding contract enforced before any similarity/centroid math.
    EMBEDDING_DIMENSION = 128
    EMBEDDING_PIPELINE_VERSION = "sface_5pt_aligned_raw_bgr_v1"

    @classmethod
    def validate(cls):
        """Fail-fast startup validation. Raises ValueError on invalid config."""
        errors = []
        if not (0 < cls.MATCH_THRESHOLD < 1):
            errors.append(f"MATCH_THRESHOLD must be in (0,1), got {cls.MATCH_THRESHOLD}")
        if cls.TOP_K < 2:
            errors.append(f"TOP_K must be >= 2, got {cls.TOP_K}")
        if cls.MIN_ENROLL_IMAGES < 1:
            errors.append(f"MIN_ENROLL_IMAGES must be >= 1, got {cls.MIN_ENROLL_IMAGES}")
        if cls.MAX_ENROLL_IMAGES < cls.MIN_ENROLL_IMAGES:
            errors.append("MAX_ENROLL_IMAGES must be >= MIN_ENROLL_IMAGES")
        for name in (
            "WITHIN_ENROLLMENT_MIN_COSINE",
            "CROSS_ID_NEAR_DUPLICATE_MIN_COSINE",
        ):
            value = getattr(cls, name)
            if value is not None and not (-1.0 <= value <= 1.0):
                errors.append(f"{name} must be None or within [-1,1], got {value}")
        if cls.MARGIN_THRESHOLD < 0:
            errors.append(f"MARGIN_THRESHOLD must be >= 0, got {cls.MARGIN_THRESHOLD}")
        if not (0 <= cls.CONFIDENCE_LOW_THRESHOLD <= cls.CONFIDENCE_HIGH_THRESHOLD <= 1):
            errors.append("Confidence thresholds must satisfy 0 <= LOW <= HIGH <= 1")
        weights = [cls.CONFIDENCE_WEIGHT_SIMILARITY, cls.CONFIDENCE_WEIGHT_MARGIN, cls.CONFIDENCE_WEIGHT_QUALITY]
        if any(w < 0 for w in weights):
            errors.append("Confidence weights must be non-negative")
        weight_sum = sum(weights)
        if abs(weight_sum - 1.0) > 1e-6:
            errors.append(f"Confidence weights must sum to 1.0, got {weight_sum}")
        if cls.EMBEDDING_DIMENSION <= 0:
            errors.append("EMBEDDING_DIMENSION must be > 0")
        if errors:
            raise ValueError("Invalid configuration:\n" + "\n".join(f"  - {e}" for e in errors))


config = Config()
