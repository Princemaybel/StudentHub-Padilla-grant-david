"""Authentication, role-based authorization, CSRF protection, and rate limiting."""

import hmac
import secrets
import time
from collections import defaultdict
from functools import wraps
from typing import Callable, Dict, List

from flask import g, jsonify, redirect, request, session, url_for
from services.supabase_service import get_admin_client

# Simple in-memory rate limiter store: {key: [timestamps]}
_RATE_LIMIT_STORE: Dict[str, List[float]] = defaultdict(list)


def generate_csrf_token() -> str:
    """Get or create a CSRF token for the current session."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def verify_csrf_token() -> bool:
    """Verify the CSRF token from X-CSRF-Token header or form/JSON body."""
    session_token = session.get("csrf_token")
    if not session_token:
        return False
    submitted = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
    if not submitted and request.is_json:
        data = request.get_json(silent=True) or {}
        submitted = data.get("csrf_token")
    if not submitted or not isinstance(submitted, str):
        return False
    return hmac.compare_digest(session_token, submitted)


def csrf_protect() -> None:
    """Before-request hook to enforce CSRF protection on state-changing requests."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        if not verify_csrf_token():
            if request.path.startswith("/api/"):
                return jsonify({"error": "Invalid or missing CSRF token. Please refresh the page."}), 403
            return jsonify({"error": "Invalid or missing CSRF token."}), 403
    return None


def rate_limit(max_requests: int = 10, window_seconds: int = 60) -> Callable:
    """Rate limit decorator keyed by client IP and endpoint."""

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            client_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
            key = f"{request.endpoint}:{client_ip}"
            now = time.time()
            cutoff = now - window_seconds
            _RATE_LIMIT_STORE[key] = [ts for ts in _RATE_LIMIT_STORE[key] if ts > cutoff]
            if len(_RATE_LIMIT_STORE[key]) >= max_requests:
                return jsonify({"error": "Too many requests. Please wait a moment and try again."}), 429
            _RATE_LIMIT_STORE[key].append(now)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def _load_current_user():
    """Load the authenticated user's profile from Supabase and verify active status."""
    user_id = session.get("user_id")
    if not user_id:
        return None

    try:
        client = get_admin_client()
        resp = (
            client.table("profiles")
            .select("id, full_name, email, role, account_status, notification_preferences, avatar_url")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
        if not resp.data:
            return None
        profile = resp.data[0]
        if profile.get("account_status") != "active":
            session.clear()
            return "suspended"
        return profile
    except Exception:
        return None


def login_required(fn: Callable) -> Callable:
    """Require an authenticated, active user."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _load_current_user()
        if user == "suspended":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Your account has been suspended or deactivated."}), 403
            return redirect(url_for("auth_pages.login_page"))
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("auth_pages.login_page"))
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn: Callable) -> Callable:
    """Require an authenticated user with the 'admin' role."""

    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if g.current_user.get("role") != "admin":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Administrator privileges required."}), 403
            return redirect(url_for("dashboard_pages.student_dashboard"))
        return fn(*args, **kwargs)

    return wrapper


def student_required(fn: Callable) -> Callable:
    """Require an authenticated user with the 'student' role."""

    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if g.current_user.get("role") != "student":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Student account required."}), 403
            return redirect(url_for("dashboard_pages.admin_dashboard"))
        return fn(*args, **kwargs)

    return wrapper
