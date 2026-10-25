"""Local administrator sessions and login throttling.

Sessions are intentionally process-local: restarting the local application logs
administrators out. Only a SHA-256 digest of each opaque session token is kept
in memory; the raw token is held by the browser in an HttpOnly cookie.
"""

from collections import defaultdict, deque
import hashlib
import secrets
import threading
import time

from fastapi import HTTPException, Request, Response


SESSION_COOKIE = "biometric_admin_session"
SESSION_TTL_SECONDS = 8 * 60 * 60
LOGIN_WINDOW_SECONDS = 5 * 60
LOGIN_MAX_FAILURES = 5

_sessions = {}
_login_failures = defaultdict(deque)
_lock = threading.Lock()


def _token_digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _prune_sessions(now):
    expired = [key for key, value in _sessions.items() if value["expires_at"] <= now]
    for key in expired:
        _sessions.pop(key, None)


def issue_session(response: Response, username: str, *, secure: bool):
    token = secrets.token_urlsafe(32)
    now = time.time()
    with _lock:
        _prune_sessions(now)
        _sessions[_token_digest(token)] = {
            "username": username,
            "expires_at": now + SESSION_TTL_SECONDS,
        }
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=secure,
        samesite="strict",
        path="/",
    )


def current_admin(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    now = time.time()
    with _lock:
        _prune_sessions(now)
        session = _sessions.get(_token_digest(token))
        if not session:
            return None
        return session["username"]


def require_admin(request: Request):
    username = current_admin(request)
    if not username:
        raise HTTPException(status_code=401, detail="Administrator authentication required")
    return username


def end_session(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with _lock:
            _sessions.pop(_token_digest(token), None)
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="strict")


def _login_key(request: Request, username: str):
    host = request.client.host if request.client else "unknown"
    return host, username.casefold()


def enforce_login_limit(request: Request, username: str):
    now = time.time()
    key = _login_key(request, username)
    with _lock:
        failures = _login_failures[key]
        while failures and failures[0] <= now - LOGIN_WINDOW_SECONDS:
            failures.popleft()
        if len(failures) >= LOGIN_MAX_FAILURES:
            retry_after = max(1, int(LOGIN_WINDOW_SECONDS - (now - failures[0])))
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts. Try again later.",
                headers={"Retry-After": str(retry_after)},
            )


def record_login_failure(request: Request, username: str):
    with _lock:
        _login_failures[_login_key(request, username)].append(time.time())


def clear_login_failures(request: Request, username: str):
    with _lock:
        _login_failures.pop(_login_key(request, username), None)


def clear_auth_state():
    """Test helper: invalidate process-local sessions and throttling records."""
    with _lock:
        _sessions.clear()
        _login_failures.clear()
