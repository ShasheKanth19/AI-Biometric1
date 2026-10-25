import logging
import json
from datetime import datetime
import os
from server.config import config, BASE_DIR

LOG_FILE = os.environ.get(
    "BIOMETRIC_LOG_PATH", os.path.join(BASE_DIR, "outputs", "auth.log")
)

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


PUBLIC_ACTIVITY_FIELDS = {
    "timestamp", "endpoint", "authentication_decision", "authentication_reason",
    "best_user", "quality_status", "latency_ms", "user_id", "images_received",
    "images_used", "template_generated", "reason", "action", "actor", "target",
}


def configure_log_file(path):
    """Redirect structured logging, primarily for isolated test execution."""
    global LOG_FILE, logger
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)
    LOG_FILE = os.fspath(path)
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


def log_admin_action(action, actor, target=None, reason=None):
    """Log scalar administrator activity without credentials or biometric data."""
    logger.info(json.dumps({
        "timestamp": datetime.now().isoformat(),
        "endpoint": "/admin",
        "action": action,
        "actor": actor,
        "target": target,
        "reason": reason,
    }))


def read_recent_activity(limit=25):
    """Return an allow-listed view of recent structured activity records."""
    if not os.path.exists(LOG_FILE):
        return []
    events = []
    with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as handle:
        lines = handle.readlines()
    for line in reversed(lines):
        payload = line.split(" - ", 1)[-1].strip()
        try:
            record = json.loads(payload)
        except (TypeError, json.JSONDecodeError):
            continue
        event = {key: record.get(key) for key in PUBLIC_ACTIVITY_FIELDS if key in record}
        if event:
            events.append(event)
        if len(events) >= limit:
            break
    return events
