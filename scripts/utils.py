import os
import cv2
import numpy as np
import onnxruntime as ort

# -----------------------------
# Load ArcFace ONNX model
# -----------------------------
def load_onnx(model_path):
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model not found at {model_path}")

    providers = ort.get_available_providers()
    if 'CUDAExecutionProvider' in providers:
        eps = ['CUDAExecutionProvider', 'CPUExecutionProvider']
    else:
        eps = ['CPUExecutionProvider']

    sess = ort.InferenceSession(model_path, providers=eps)
    return sess, sess.get_inputs()[0].name

# -----------------------------
# Load OpenCV DNN face detector
# -----------------------------
def load_dnn_detector(proto_path, model_path):
    if os.path.exists(proto_path) and os.path.exists(model_path):
        return cv2.dnn.readNetFromCaffe(proto_path, model_path)
    else:
        print("⚠ Face detector files missing")
        return None


def load_landmark_detector(model_path, score_threshold=0.9, nms_threshold=0.3):
    """Load YuNet, whose output is a face box plus five facial landmarks."""
    if not os.path.exists(model_path):
        raise FileNotFoundError(
            f"5-point landmark model not found at {model_path}. "
            "ArcFace verification requires aligned faces."
        )
    if not hasattr(cv2, "FaceDetectorYN"):
        raise RuntimeError("This OpenCV build does not provide FaceDetectorYN")
    return cv2.FaceDetectorYN.create(model_path, "", (320, 320), score_threshold, nms_threshold, 5000)

# -----------------------------
# Face detection
# -----------------------------
def detect_face(img, net=None, conf_thresh=0.5):
    if img is None:
        return None

    h, w = img.shape[:2]

    if net is not None:
        blob = cv2.dnn.blobFromImage(
            img, 1.0, (300, 300),
            (104.0, 177.0, 123.0)
        )
        net.setInput(blob)
        detections = net.forward()

        idxs = np.where(detections[0, 0, :, 2] >= conf_thresh)[0]
        if len(idxs) > 0:
            best = idxs[np.argmax(detections[0, 0, idxs, 2])]
            box = detections[0, 0, best, 3:7] * np.array([w, h, w, h])
            x1, y1, x2, y2 = box.astype(int)
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(w, x2), min(h, y2)
            if x2 > x1 and y2 > y1:
                return img[y1:y2, x1:x2]

    # Haar fallback
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    haar = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    faces = haar.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
    if len(faces) > 0:
        x, y, w, h = max(faces, key=lambda f: f[2]*f[3])
        return img[y:y+h, x:x+w]

    return None


# Canonical five-point ArcFace template for a 112 x 112 RGB face crop.
ARCFACE_5PT_TEMPLATE = np.array([
    [38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
    [41.5493, 92.3655], [70.7299, 92.2041],
], dtype=np.float32)


def detect_face_with_landmarks(img, landmark_detector):
    """Return the highest-confidence YuNet face as ``(crop, landmarks, score)``.

    Landmarks are left-eye, right-eye, nose, left-mouth, right-mouth in
    image coordinates.  Unlike the legacy SSD detector, this is sufficient
    to geometrically normalize a face for ArcFace.
    """
    if img is None or landmark_detector is None:
        return None
    height, width = img.shape[:2]
    landmark_detector.setInputSize((width, height))
    _, faces = landmark_detector.detect(img)
    if faces is None or len(faces) == 0:
        return None
    face = max(faces, key=lambda row: float(row[-1]))
    x, y, w, h = face[:4]
    x1, y1 = max(0, int(np.floor(x))), max(0, int(np.floor(y)))
    x2, y2 = min(width, int(np.ceil(x + w))), min(height, int(np.ceil(y + h)))
    if x2 <= x1 or y2 <= y1:
        return None
    landmarks = np.asarray(face[4:14], dtype=np.float32).reshape(5, 2)
    return img[y1:y2, x1:x2], landmarks, float(face[-1])


def align_face(img, landmarks, output_size=(112, 112)):
    """Similarity-align a face from five YuNet landmarks to ArcFace space."""
    if img is None:
        return None
    points = np.asarray(landmarks, dtype=np.float32)
    if points.shape != (5, 2) or not np.all(np.isfinite(points)):
        return None
    target = ARCFACE_5PT_TEMPLATE.copy()
    # Preserve the canonical template if a non-default output is requested.
    if output_size != (112, 112):
        target[:, 0] *= output_size[0] / 112.0
        target[:, 1] *= output_size[1] / 112.0
    transform, _ = cv2.estimateAffinePartial2D(points, target, method=cv2.LMEDS)
    if transform is None:
        return None
    return cv2.warpAffine(
        img, transform, output_size, flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT, borderValue=(127, 127, 127),
    )

# -----------------------------
# ArcFace preprocessing
# -----------------------------
def preprocess_face(face, normalization="raw_bgr"):
    if face is None:
        return None

    # Callers must provide a five-point aligned crop. The resize is retained
    # only as a defensive guard for tools that pass an equivalent crop size.
    canvas = face if face.shape[:2] == (112, 112) else cv2.resize(face, (112, 112), interpolation=cv2.INTER_AREA)

    if normalization == "raw_bgr":
        values = canvas.astype(np.float32)
    elif normalization == "arcface_rgb":
        values = (cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB).astype(np.float32) - 127.5) / 128.0
    else:
        raise ValueError(f"Unsupported preprocessing contract: {normalization}")

    # Transpose to (Channels, Height, Width) -> (3, 112, 112).
    chw = np.transpose(values, (2, 0, 1))
    return chw[np.newaxis, :, :, :]

# -----------------------------
# Get face embedding
# -----------------------------
def get_embedding(sess, input_name, face_tensor):
    emb = sess.run(None, {input_name: face_tensor})[0]
    emb = emb.flatten()
    emb = emb / np.linalg.norm(emb)
    return emb.astype(np.float32)

# -----------------------------
# Cosine similarity
# -----------------------------
def compute_similarity(e1, e2):
    return float(np.dot(e1, e2))


# =====================================================================
# Phase 1 additions (Top-K / margin / confidence / centroid)
# These were removed by the RC-1 regression and are restored here per
# BASELINE_RESTORATION_REPORT + implementation_plan.md Section 40.
# =====================================================================

def l2_normalize(vec):
    """
    L2-normalize a 1-D numpy vector. Returns a zero vector unchanged
    (norm-zero embeddings are invalid but must not raise/crash callers;
    they are rejected upstream by validation, not silently "fixed" here).
    """
    vec = np.asarray(vec, dtype=np.float32)
    norm = np.linalg.norm(vec)
    if not np.isfinite(norm) or norm == 0.0:
        return vec
    return (vec / norm).astype(np.float32)


def is_valid_embedding(vec, expected_dim=512):
    """
    Numerical-safety gate (implementation_plan.md Section 26).
    An embedding is valid only if: correct dimension, all-finite, and
    non-zero norm (a zero-norm vector cannot be a genuine L2-normalized
    ArcFace embedding).
    """
    try:
        arr = np.asarray(vec, dtype=np.float32)
    except (ValueError, TypeError):
        return False
    if arr.ndim != 1 or arr.shape[0] != expected_dim:
        return False
    if not np.all(np.isfinite(arr)):
        return False
    if np.linalg.norm(arr) == 0.0:
        return False
    return True


def compute_centroid(embeddings):
    """
    Multi-image enrollment centroid (implementation_plan.md Section 15/32):
    L2-normalize each valid embedding, take their mean, then L2-normalize the
    mean. Normalizing before aggregation prevents vector magnitude from
    silently weighting one enrollment image more heavily than another.
    Raises ValueError if the input list is empty — callers must enforce
    the MIN_ENROLL_IMAGES gate before calling this.
    """
    if not embeddings:
        raise ValueError("compute_centroid requires at least one embedding")
    normalized = []
    expected_shape = None
    for embedding in embeddings:
        vector = np.asarray(embedding, dtype=np.float32)
        if vector.ndim != 1 or not np.all(np.isfinite(vector)):
            raise ValueError("compute_centroid requires finite 1-D embeddings")
        if expected_shape is None:
            expected_shape = vector.shape
        elif vector.shape != expected_shape:
            raise ValueError("compute_centroid requires equal embedding dimensions")
        vector = l2_normalize(vector)
        if np.linalg.norm(vector) == 0.0:
            raise ValueError("compute_centroid rejects zero-norm embeddings")
        normalized.append(vector)
    stacked = np.stack(normalized, axis=0)
    mean_vec = np.mean(stacked, axis=0)
    centroid = l2_normalize(mean_vec)
    if not np.all(np.isfinite(centroid)) or np.linalg.norm(centroid) == 0.0:
        raise ValueError("compute_centroid produced a degenerate aggregate")
    return centroid


def search_top_k(query_emb, users, k=5, expected_dim=512):
    """
    Rank all enrolled users by cosine similarity to query_emb and return
    the top k. Malformed stored embeddings (wrong dim / NaN / zero-norm)
    are skipped rather than crashing the whole verification request
    (implementation_plan.md Section 26) and are reported back so the
    caller can log them.

    Returns: (ranked, skipped)
      ranked  -> list of {"user_id", "similarity", "rank"} sorted desc, len <= k
      skipped -> list of user_ids whose stored embedding was invalid
    """
    scored = []
    skipped = []
    for u in users:
        emb = u.get("embedding")
        if not is_valid_embedding(emb, expected_dim=expected_dim):
            skipped.append(u.get("user_id"))
            continue
        db_emb = np.asarray(emb, dtype=np.float32)
        score = compute_similarity(query_emb, db_emb)
        scored.append({"user_id": u["user_id"], "similarity": float(score)})

    scored.sort(key=lambda x: x["similarity"], reverse=True)
    top = scored[:k] if k else scored
    for i, entry in enumerate(top):
        entry["rank"] = i + 1
    return top, skipped


def compute_margin(top_k):
    """
    margin_score = top1.similarity - top2.similarity.
    If fewer than 2 candidates exist, margin_score = 0.0 (documented
    fallback per implementation_plan.md Section 11 — this is a SMALL
    margin by definition, not "unknown").
    """
    if len(top_k) < 2:
        return 0.0
    return float(top_k[0]["similarity"] - top_k[1]["similarity"])


def margin_status(margin_score, margin_threshold):
    return "LARGE" if margin_score >= margin_threshold else "SMALL"


def compute_confidence(similarity, margin_score, quality_score,
                        w_similarity, w_margin, w_quality,
                        margin_cap):
    """
    Deterministic confidence score (implementation_plan.md Section 12/34):

        S = clip(similarity, 0, 1)
        M = clip(margin_score / margin_cap, 0, 1)
        Q = clip(quality_score / 100, 0, 1)
        confidence = w_similarity*S + w_margin*M + w_quality*Q

    This is NOT a calibrated probability (Section 38) — it is a bounded
    deterministic evidence score in [0, 1]. Detection confidence is not
    included: the current quality pipeline does not expose a per-face
    detection-confidence value consistently, so the three-term formula
    is used (documented per Section 34's fallback instruction).
    """
    s = min(max(similarity, 0.0), 1.0)
    m = min(max(margin_score / margin_cap, 0.0), 1.0) if margin_cap > 0 else 0.0
    q = min(max(quality_score / 100.0, 0.0), 1.0)
    confidence = (w_similarity * s) + (w_margin * m) + (w_quality * q)
    return float(min(max(confidence, 0.0), 1.0))


def confidence_level(confidence_score, low_threshold, high_threshold):
    if confidence_score >= high_threshold:
        return "HIGH"
    if confidence_score >= low_threshold:
        return "MEDIUM"
    return "LOW"
