import logging
import json
from datetime import datetime
import os
from server.config import config, BASE_DIR

LOG_FILE = os.path.join(BASE_DIR, "outputs", "auth.log")

def get_logger():
    logger = logging.getLogger("BiometricAuth")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        fh = logging.FileHandler(LOG_FILE)
        formatter = logging.Formatter('%(asctime)s - %(message)s')
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    return logger

logger = get_logger()

def log_auth_attempt(user, similarity, confidence, quality, decision, reason, exec_time):
    log_data = {
        "timestamp": datetime.now().isoformat(),
        "user": user,
        "similarity": similarity,
        "confidence": confidence,
        "quality": quality,
        "decision": decision,
        "reason": reason,
        "execution_time_ms": exec_time
    }
    logger.info(json.dumps(log_data))


def log_verification_attempt(request_id, decision, reason, best_user,
                              top1_similarity, top2_similarity,
                              margin_score, margin_status,
                              confidence_score, confidence_level,
                              quality_score, quality_status, latency_ms):
    """
    Structured /verify log record (implementation_plan.md Section 19).
    Never logs raw images or raw embeddings — only scalar metrics.
    """
    log_data = {
        "timestamp": datetime.now().isoformat(),
        "request_id": request_id,
        "endpoint": "/verify",
        "authentication_decision": decision,
        "authentication_reason": reason,
        "best_user": best_user,
        "top1_similarity": top1_similarity,
        "top2_similarity": top2_similarity,
        "margin_score": margin_score,
        "margin_status": margin_status,
        "confidence_score": confidence_score,
        "confidence_level": confidence_level,
        "quality_score": quality_score,
        "quality_status": quality_status,
        "latency_ms": latency_ms,
    }
    logger.info(json.dumps(log_data))


def log_enrollment_attempt(request_id, user_id, images_received, images_used,
                            average_quality, template_generated, latency_ms,
                            reason=None):
    """
    Structured /enroll log record (implementation_plan.md Section 19).
    Never logs raw images or raw embeddings.
    """
    log_data = {
        "timestamp": datetime.now().isoformat(),
        "request_id": request_id,
        "endpoint": "/enroll",
        "user_id": user_id,
        "images_received": images_received,
        "images_used": images_used,
        "average_quality": average_quality,
        "template_generated": template_generated,
        "reason": reason,
        "latency_ms": latency_ms,
    }
    logger.info(json.dumps(log_data))
