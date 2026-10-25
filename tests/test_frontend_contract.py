"""Static contracts for the buildless frontend and browser camera workflow."""

from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
APP = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")


def test_frontend_is_local_and_has_no_runtime_cdn_dependency():
    assert 'href="/static/styles.css"' in INDEX
    assert 'src="/static/app.js"' in INDEX
    assert "unpkg.com" not in INDEX
    assert "cdn.tailwindcss.com" not in INDEX
    assert "cdnjs.cloudflare.com" not in INDEX
    assert "style-src 'self';" in INDEX
    assert "'unsafe-inline'" not in INDEX


def test_frontend_element_ids_are_unique():
    identifiers = re.findall(r'\bid="([^"]+)"', INDEX)
    duplicates = {identifier for identifier in identifiers if identifiers.count(identifier) > 1}
    assert duplicates == set()


def test_camera_starts_on_user_action_and_stops_all_tracks():
    assert "navigator.mediaDevices.getUserMedia" in APP
    assert "getTracks().forEach((track) => track.stop())" in APP
    assert 'addEventListener("beforeunload", stopCameraTracks)' in APP
    assert 'addEventListener("visibilitychange"' in APP
    assert 'id="camera-open"' in INDEX
    assert "does not establish liveness" in INDEX


def test_upload_and_camera_items_share_backend_multipart_contracts():
    assert 'form.append("user_id", userId)' in APP
    assert 'form.append("images", item.file, item.file.name)' in APP
    assert 'form.append("image", item.file, item.file.name)' in APP
    assert 'api("/check-image"' in APP
    assert 'api("/enroll"' in APP
    assert 'api("/verify"' in APP


def test_match_identity_is_only_rendered_for_accepted_match():
    assert 'decision === "MATCH" && result.best_match?.user_id' in APP
    assert "deterministic evidence score, not a calibrated probability" in APP


def test_accessibility_and_recovery_controls_are_present():
    assert "prefers-reduced-motion" in (ROOT / "frontend" / "styles.css").read_text(encoding="utf-8")
    assert 'role="dialog"' in INDEX
    assert 'aria-live="polite"' in INDEX
    assert "reset_admin_password.py" in INDEX
    assert 'autocomplete="current-password"' in INDEX
