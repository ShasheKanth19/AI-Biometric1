import os
import sys
import time
import uuid
import hashlib
import cv2
import numpy as np
import uvicorn
from typing import List
from fastapi import Depends, FastAPI, File, UploadFile, Form, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# Add project root
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
sys.path.append(BASE_DIR)

from scripts.utils import (
    load_onnx,
    load_dnn_detector,
    load_landmark_detector,
    detect_face,
    detect_face_with_landmarks,
    align_face,
    preprocess_face,
    get_embedding,
    compute_similarity,
    search_top_k,
    compute_margin,
    margin_status as compute_margin_status,
    compute_confidence,
    confidence_level as compute_confidence_level,
    compute_centroid,
    is_valid_embedding,
)
from scripts.quality_assessment import assess_image_quality
from server.database_utils import (
    init_db, get_all_users, delete_user, persist_enrollment_template,
    admin_count, create_admin, password_policy_errors, verify_admin, user_exists,
    EnrollmentSchemaRequiredError, ExistingActiveUserError,
    ExactDuplicateTemplateError, NearDuplicateTemplateError,
)
from server.enrollment_integrity import EnrollmentPolicy, assess_within_enrollment
from server.decision_engine import decide_authentication, NO_ENROLLED_USERS
from server.auth import (
    clear_login_failures, current_admin, end_session, enforce_login_limit,
    issue_session, record_login_failure, require_admin,
)
from server.logger import (
    log_admin_action, log_verification_attempt, log_enrollment_attempt,
    read_recent_activity,
)
from server.config import config
from pydantic import BaseModel

class LoginRequest(BaseModel):
    username: str
    password: str

app = FastAPI(title="AI Biometric Authentication API", version="1.0")

# -----------------------------
# CORS (Frontend support)
# -----------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)

# -----------------------------
# Serve Frontend
# -----------------------------
frontend_dir = os.path.join(BASE_DIR, "frontend")
app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

@app.get("/")
async def index():
    return FileResponse(os.path.join(frontend_dir, "index.html"))

# -----------------------------
# Global AI objects
# -----------------------------
sess = None
input_name = None
detector = None
landmark_detector = None
model_sha256 = None

# -----------------------------
# Startup: Load DB + Models
# -----------------------------
@app.on_event("startup")
def startup():
    global sess, input_name, detector, landmark_detector, model_sha256

    print("[INFO] Validating configuration...")
    config.validate()

    print("[INFO] Initializing database...")
    init_db()

    print("[INFO] Loading AI models...")
    models_dir = os.path.join(BASE_DIR, "models")

    onnx_path = config.ONNX_MODEL_PATH
    proto_path = os.path.join(models_dir, "deploy.prototxt")
    caffemodel_path = os.path.join(models_dir, "res10_300x300_ssd_iter_140000.caffemodel")
    landmark_model_path = config.LANDMARK_MODEL_PATH

    sess, input_name = load_onnx(onnx_path)
    digest = hashlib.sha256()
    with open(onnx_path, "rb") as model_file:
        for block in iter(lambda: model_file.read(1024 * 1024), b""):
            digest.update(block)
    model_sha256 = digest.hexdigest()
    detector = load_dnn_detector(proto_path, caffemodel_path)
    landmark_detector = load_landmark_detector(
        landmark_model_path,
        score_threshold=config.LANDMARK_SCORE_THRESHOLD,
        nms_threshold=config.LANDMARK_NMS_THRESHOLD,
    )

    print("[SUCCESS] Models loaded successfully")

# -----------------------------
# Utility: Read uploaded image
# -----------------------------
def read_image(file: UploadFile):
    raw_bytes = file.file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty image upload")
    data = np.frombuffer(raw_bytes, np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def check_image_pipeline(img):
    """Run the non-mutating enrollment/verification gates for one image."""
    if img is None:
        return {"status": "FAIL", "reason": "Invalid/corrupt image"}

    metrics, _ = assess_image_quality(img, detector)
    if metrics["status"] == "FAIL":
        return metrics

    landmark_result = detect_face_with_landmarks(img, landmark_detector)
    if landmark_result is None:
        return {
            **metrics,
            "status": "FAIL",
            "reason": "5-point landmark detection failed",
            "landmark_score_threshold": config.LANDMARK_SCORE_THRESHOLD,
        }
    _, landmarks, landmark_score = landmark_result
    aligned_face = align_face(img, landmarks)
    if aligned_face is None:
        return {**metrics, "status": "FAIL", "reason": "5-point face alignment failed"}
    return {
        **metrics,
        "status": "PASS",
        "reason": "Ready for enrollment or verification",
        "landmark_score": round(float(landmark_score), 4),
        "landmark_score_threshold": config.LANDMARK_SCORE_THRESHOLD,
        "aligned_face_size": list(aligned_face.shape[:2]),
    }


@app.post("/check-image")
async def check_image(
    image: UploadFile = File(...), _admin: str = Depends(require_admin)
):
    """Preflight a photo using the same gates as enrollment and verification."""
    return {"filename": image.filename, **check_image_pipeline(read_image(image))}

# -----------------------------
# ENROLL USER (multi-image, Section 15/17)
# -----------------------------
@app.post("/enroll")
async def enroll(
    user_id: str = Form(...), images: List[UploadFile] = File(...),
    _admin: str = Depends(require_admin),
):
    request_id = str(uuid.uuid4())
    start = time.perf_counter()
    images_received = len(images)

    def fail(status_code, reason, images_used=0, extra=None):
        latency_ms = (time.perf_counter() - start) * 1000
        log_enrollment_attempt(
            request_id=request_id, user_id=user_id,
            images_received=images_received, images_used=images_used,
            average_quality=None, template_generated=False,
            latency_ms=round(latency_ms, 2), reason=reason,
        )
        body = {
            "status": "FAILED",
            "user_id": user_id,
            "images_received": images_received,
            "images_used": images_used,
            "template_generated": False,
            "reason": reason,
            "request_id": request_id,
        }
        if extra:
            body.update(extra)
        return JSONResponse(status_code=status_code, content=body)

    if images_received < config.MIN_ENROLL_IMAGES or images_received > config.MAX_ENROLL_IMAGES:
        return fail(
            400,
            f"INVALID_IMAGE_COUNT: expected {config.MIN_ENROLL_IMAGES}-{config.MAX_ENROLL_IMAGES} images, got {images_received}",
        )

    if user_exists(
        user_id,
        expected_dim=config.EMBEDDING_DIMENSION,
        model_name=config.EMBEDDING_MODEL_NAME,
        pipeline_version=config.EMBEDDING_PIPELINE_VERSION,
    ):
        return fail(409, "USER_ALREADY_EXISTS")

    valid_embeddings = []
    valid_quality_scores = []
    per_image_quality = []

    for img_file in images:
        img = read_image(img_file)
        if img is None:
            per_image_quality.append({"status": "FAIL", "reason": "Invalid/corrupt image"})
            continue

        metrics, face = assess_image_quality(img, detector)
        per_image_quality.append({"filename": img_file.filename, **metrics})
        if metrics["status"] == "FAIL":
            continue

        landmark_result = detect_face_with_landmarks(img, landmark_detector)
        if landmark_result is None:
            per_image_quality[-1]["status"] = "FAIL"
            per_image_quality[-1]["reason"] = "5-point landmark detection failed"
            continue
        _, landmarks, _ = landmark_result
        aligned_face = align_face(img, landmarks)
        if aligned_face is None:
            per_image_quality[-1]["status"] = "FAIL"
            per_image_quality[-1]["reason"] = "5-point face alignment failed"
            continue
        tensor = preprocess_face(aligned_face, normalization="raw_bgr")
        emb = get_embedding(sess, input_name, tensor)
        if not is_valid_embedding(emb, expected_dim=config.EMBEDDING_DIMENSION):
            per_image_quality[-1]["status"] = "FAIL"
            per_image_quality[-1]["reason"] = "Embedding generation failed validation"
            continue

        valid_embeddings.append(emb)
        valid_quality_scores.append(metrics.get("quality_score") or 0)

    images_used = len(valid_embeddings)

    if images_used < config.MIN_ENROLL_IMAGES:
        return fail(
            400, "INSUFFICIENT_VALID_IMAGES", images_used=images_used,
            extra={"per_image_quality": per_image_quality},
        )

    average_quality = round(sum(valid_quality_scores) / len(valid_quality_scores), 2)
    integrity = assess_within_enrollment(
        valid_embeddings,
        expected_dim=config.EMBEDDING_DIMENSION,
        policy=EnrollmentPolicy(
            within_enrollment_min_cosine=config.WITHIN_ENROLLMENT_MIN_COSINE,
            cross_id_near_duplicate_min_cosine=config.CROSS_ID_NEAR_DUPLICATE_MIN_COSINE,
        ),
    )
    if integrity["status"] == "REJECT":
        return fail(
            400, integrity["reason"], images_used=images_used,
            extra={"enrollment_integrity": integrity},
        )

    centroid = compute_centroid(valid_embeddings)
    quality_summary = {
        "average_quality": average_quality,
        "minimum_quality": min(valid_quality_scores),
        "maximum_quality": max(valid_quality_scores),
    }
    try:
        persistence = persist_enrollment_template(
            user_id, centroid,
            embedding_dimension=config.EMBEDDING_DIMENSION,
            model_name=config.EMBEDDING_MODEL_NAME,
            pipeline_version=config.EMBEDDING_PIPELINE_VERSION,
            model_sha256=model_sha256,
            n_enroll_images=images_used,
            quality_summary=quality_summary,
            near_duplicate_min_cosine=config.CROSS_ID_NEAR_DUPLICATE_MIN_COSINE,
        )
    except ExistingActiveUserError:
        return fail(409, "USER_ALREADY_EXISTS", images_used=images_used)
    except ExactDuplicateTemplateError:
        return fail(
            409, "EXACT_DUPLICATE_TEMPLATE_REVIEW_REQUIRED", images_used=images_used,
        )
    except NearDuplicateTemplateError:
        return fail(
            409, "NEAR_DUPLICATE_TEMPLATE_REVIEW_REQUIRED", images_used=images_used,
        )
    except EnrollmentSchemaRequiredError:
        return fail(
            503, "ENROLLMENT_SCHEMA_MIGRATION_REQUIRED", images_used=images_used,
        )
    except (ValueError, RuntimeError):
        return fail(500, "ENROLLMENT_PERSISTENCE_FAILED", images_used=images_used)

    latency_ms = (time.perf_counter() - start) * 1000

    log_enrollment_attempt(
        request_id=request_id, user_id=user_id,
        images_received=images_received, images_used=images_used,
        average_quality=average_quality, template_generated=True,
        latency_ms=round(latency_ms, 2), reason="SUCCESS",
    )

    return {
        "status": "SUCCESS",
        "user_id": user_id,
        "images_received": images_received,
        "images_used": images_used,
        "average_quality": average_quality,
        "embedding_dimension": config.EMBEDDING_DIMENSION,
        "embedding_model": config.EMBEDDING_MODEL_NAME,
        "embedding_pipeline_version": config.EMBEDDING_PIPELINE_VERSION,
        "model_sha256": model_sha256,
        "enrollment_integrity": integrity,
        "persistence_action": persistence["action"],
        "cross_id_near_duplicate_policy": persistence["near_duplicate_policy"],
        "template_generated": True,
        "per_image_quality": per_image_quality,
        "request_id": request_id,
        "latency_ms": round(latency_ms, 2),
    }

# -----------------------------
# VERIFY USER (Top-K + margin + confidence + decision engine, Section 17)
# -----------------------------
@app.post("/verify")
async def verify(
    image: UploadFile = File(...), _admin: str = Depends(require_admin)
):
    request_id = str(uuid.uuid4())
    start = time.perf_counter()

    img = read_image(image)
    if img is None:
        raise HTTPException(400, "Invalid image")

    metrics, face = assess_image_quality(img, detector)
    quality_score = metrics.get("quality_score") or 0
    if metrics["status"] == "FAIL":
        return JSONResponse(status_code=400, content={
            "detail": metrics["reason"],
            "quality_score": metrics.get("quality_score"),
            "quality_status": metrics.get("status"),
            "quality_reason": metrics.get("reason"),
            "request_id": request_id,
        })

    landmark_result = detect_face_with_landmarks(img, landmark_detector)
    if landmark_result is None:
        raise HTTPException(400, "5-point landmark detection failed")
    _, landmarks, _ = landmark_result
    aligned_face = align_face(img, landmarks)
    if aligned_face is None:
        raise HTTPException(400, "5-point face alignment failed")
    query_emb = get_embedding(sess, input_name, preprocess_face(aligned_face, normalization="raw_bgr"))

    users = get_all_users()
    compatible_users = [
        user for user in users
        if user.get("template_status") == "ACTIVE"
        and user.get("embedding_dimension") == config.EMBEDDING_DIMENSION
        and user.get("model_name") == config.EMBEDDING_MODEL_NAME
        and user.get("pipeline_version") == config.EMBEDDING_PIPELINE_VERSION
        and is_valid_embedding(user.get("embedding"), expected_dim=config.EMBEDDING_DIMENSION)
    ]
    incompatible_template_ids = [
        user["user_id"] for user in users if user not in compatible_users
    ]
    top_k, skipped = search_top_k(query_emb, compatible_users, k=config.TOP_K,
                                   expected_dim=config.EMBEDDING_DIMENSION)
    if skipped:
        print(f"[WARN] request={request_id} skipped malformed stored embeddings: {skipped}")

    top1 = top_k[0] if top_k else None
    top2 = top_k[1] if len(top_k) > 1 else None
    top1_similarity = top1["similarity"] if top1 else None
    top2_similarity = top2["similarity"] if top2 else None

    margin_available = len(top_k) >= 2
    margin_score = compute_margin(top_k)
    m_status = compute_margin_status(margin_score, config.MARGIN_THRESHOLD) if margin_available else "UNAVAILABLE"

    confidence_score = compute_confidence(
        similarity=top1_similarity or 0.0,
        margin_score=margin_score,
        quality_score=quality_score,
        w_similarity=config.CONFIDENCE_WEIGHT_SIMILARITY,
        w_margin=config.CONFIDENCE_WEIGHT_MARGIN,
        w_quality=config.CONFIDENCE_WEIGHT_QUALITY,
        margin_cap=config.MARGIN_NORMALIZATION_CAP,
    )
    c_level = compute_confidence_level(
        confidence_score, config.CONFIDENCE_LOW_THRESHOLD, config.CONFIDENCE_HIGH_THRESHOLD
    )

    decision, reason = decide_authentication(
        num_enrolled_users=len(compatible_users),
        top1_similarity=top1_similarity,
        margin_score=margin_score,
        confidence_score=confidence_score,
        match_threshold=config.MATCH_THRESHOLD,
        margin_threshold=config.MARGIN_THRESHOLD,
        confidence_low_threshold=config.CONFIDENCE_LOW_THRESHOLD,
        confidence_high_threshold=config.CONFIDENCE_HIGH_THRESHOLD,
    )

    latency_ms = (time.perf_counter() - start) * 1000
    best_user_id = top1["user_id"] if top1 else None

    log_verification_attempt(
        request_id=request_id, decision=decision, reason=reason,
        best_user=best_user_id, top1_similarity=top1_similarity,
        top2_similarity=top2_similarity, margin_score=margin_score,
        margin_status=m_status, confidence_score=round(confidence_score, 4),
        confidence_level=c_level, quality_score=quality_score,
        quality_status=metrics.get("status"), latency_ms=round(latency_ms, 2),
    )

    return {
        "authentication_decision": decision,
        "authentication_reason": reason,
        "best_match": top1,
        "top5_candidates": top_k,
        "top1_similarity": top1_similarity,
        "top2_similarity": top2_similarity,
        "margin_score": round(margin_score, 4) if margin_available else None,
        "margin_status": m_status,
        "margin_available": margin_available,
        "margin_reason": None if margin_available else "No second compatible active template is enrolled.",
        "active_template_count": len(compatible_users),
        "legacy_or_incompatible_template_count": len(incompatible_template_ids),
        "legacy_or_incompatible_template_ids": incompatible_template_ids,
        "confidence_score": round(confidence_score, 4),
        "confidence_level": c_level,
        "quality_score": metrics.get("quality_score"),
        "quality_status": metrics.get("status"),
        "quality_reason": metrics.get("reason"),
        "threshold": config.MATCH_THRESHOLD,
        "request_id": request_id,
        "latency_ms": round(latency_ms, 2),
    }

# -----------------------------
# USERS API
# -----------------------------
@app.get("/users")
def users(_admin: str = Depends(require_admin)):
    data = get_all_users()
    return {
        "users": [u["user_id"] for u in data],
        "templates": [
            {
                "user_id": u["user_id"],
                "embedding_dimension": u["embedding_dimension"],
                "model_name": u["model_name"],
                "pipeline_version": u["pipeline_version"],
                "template_status": u["template_status"],
            }
            for u in data
        ],
    }

@app.delete("/users/{user_id}")
def delete(user_id: str, admin: str = Depends(require_admin)):
    if delete_user(user_id):
        log_admin_action("DELETE_USER", admin, target=user_id)
        return {"status": "DELETED"}
    raise HTTPException(404, "User not found")

# -----------------------------
# AUTHENTICATION
# -----------------------------
@app.post("/register_admin")
async def register_admin(creds: LoginRequest, request: Request, response: Response):
    errors = password_policy_errors(creds.password)
    if errors:
        raise HTTPException(status_code=400, detail=errors[0])
    if admin_count() > 0:
        raise HTTPException(status_code=403, detail="Administrator bootstrap is already complete")

    if create_admin(creds.username, creds.password):
        issue_session(response, creds.username, secure=request.url.scheme == "https")
        log_admin_action("BOOTSTRAP_ADMIN_CREATED", creds.username)
        return {"status": "success", "message": "Administrator created", "user": creds.username}
    raise HTTPException(status_code=400, detail="Unable to create administrator")

@app.post("/login")
async def login(creds: LoginRequest, request: Request, response: Response):
    enforce_login_limit(request, creds.username)
    if verify_admin(creds.username, creds.password):
        clear_login_failures(request, creds.username)
        issue_session(response, creds.username, secure=request.url.scheme == "https")
        log_admin_action("LOGIN", creds.username)
        return {"status": "success", "user": creds.username}
    record_login_failure(request, creds.username)
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.get("/auth/status")
async def auth_status(request: Request):
    username = current_admin(request)
    return {
        "authenticated": username is not None,
        "user": username,
        "bootstrap_required": admin_count() == 0,
        "session_storage": "HTTP_ONLY_COOKIE",
    }


@app.post("/logout")
async def logout(request: Request, response: Response):
    username = current_admin(request)
    end_session(request, response)
    if username:
        log_admin_action("LOGOUT", username)
    return {"status": "success"}


@app.get("/recovery-info")
async def recovery_info():
    return {
        "method": "LOCAL_ADMINISTRATOR_CLI",
        "email_recovery_configured": False,
        "instructions": (
            "On the authorized application host, stop the server and run "
            ".venv\\Scripts\\python.exe scripts\\reset_admin_password.py "
            "--username YOUR_ADMIN, then restart the application."
        ),
    }


@app.get("/system-info")
async def system_info(_admin: str = Depends(require_admin)):
    templates = get_all_users()
    compatible = [
        template for template in templates
        if template.get("template_status") == "ACTIVE"
        and template.get("embedding_dimension") == config.EMBEDDING_DIMENSION
        and template.get("model_name") == config.EMBEDDING_MODEL_NAME
        and template.get("pipeline_version") == config.EMBEDDING_PIPELINE_VERSION
        and is_valid_embedding(
            template.get("embedding"), expected_dim=config.EMBEDDING_DIMENSION
        )
    ]
    return {
        "identity_count": len(templates),
        "compatible_template_count": len(compatible),
        "legacy_or_incompatible_template_count": len(templates) - len(compatible),
        "embedding_model": config.EMBEDDING_MODEL_NAME,
        "embedding_dimension": config.EMBEDDING_DIMENSION,
        "embedding_pipeline_version": config.EMBEDDING_PIPELINE_VERSION,
        "detector_model": "yunet_2023mar",
        "match_threshold": config.MATCH_THRESHOLD,
        "enrollment_image_min": config.MIN_ENROLL_IMAGES,
        "enrollment_image_max": config.MAX_ENROLL_IMAGES,
        "camera_capture_is_liveness": False,
    }


@app.get("/activity")
async def activity(
    limit: int = Query(default=25, ge=1, le=100),
    _admin: str = Depends(require_admin),
):
    return {"events": read_recent_activity(limit=limit)}

# -----------------------------
# Run server
# -----------------------------
if __name__ == "__main__":
    uvicorn.run("server.app:app", host="127.0.0.1", port=8000, reload=True)
