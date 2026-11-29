"""Authentication page routes and REST API endpoints."""

from datetime import timedelta
from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session, url_for

from config import Config
from middleware.permissions import login_required, rate_limit
from services.activity_service import log_activity
from services.auth_service import (
    authenticate_user,
    change_user_password,
    register_student,
    send_password_reset,
    validate_email,
    validate_password_strength,
    validate_student_number,
)
from services.supabase_service import get_admin_client, get_anon_client

auth_pages_bp = Blueprint("auth_pages", __name__)
auth_api_bp = Blueprint("auth_api", __name__, url_prefix="/api/auth")


# -----------------------------------------------------------------------------
# HTML Page Routes
# -----------------------------------------------------------------------------
@auth_pages_bp.route("/")
def index():
    """Redirect root to the appropriate dashboard or login page."""
    if session.get("user_id"):
        role = session.get("role", "student")
        if role == "admin":
            return redirect(url_for("dashboard_pages.admin_dashboard"))
        return redirect(url_for("dashboard_pages.student_dashboard"))
    return redirect(url_for("auth_pages.login_page"))


@auth_pages_bp.route("/login")
def login_page():
    if session.get("user_id"):
        return redirect(url_for("auth_pages.index"))
    return render_template("login.html", supabase_ready=Config.is_supabase_configured())


@auth_pages_bp.route("/register")
def register_page():
    if session.get("user_id"):
        return redirect(url_for("auth_pages.index"))
    courses = []
    if Config.is_supabase_configured():
        try:
            client = get_admin_client()
            resp = (
                client.table("courses")
                .select("id, course_code, course_name")
                .eq("status", "active")
                .order("course_code", desc=False)
                .execute()
            )
            courses = resp.data or []
        except Exception:
            courses = []
    return render_template(
        "register.html",
        supabase_ready=Config.is_supabase_configured(),
        courses=courses,
    )


@auth_pages_bp.route("/forgot-password")
def forgot_password_page():
    return render_template("forgot_password.html")


@auth_pages_bp.route("/reset-password")
def reset_password_page():
    return render_template("reset_password.html")


# -----------------------------------------------------------------------------
# REST API Endpoints
# -----------------------------------------------------------------------------
@auth_api_bp.route("/register", methods=["POST"])
@rate_limit(max_requests=10, window_seconds=60)
def api_register():
    """Register a new student account."""
    if not Config.is_supabase_configured():
        return jsonify({"error": "Database is not configured yet. Contact the administrator."}), 503

    data = request.get_json(silent=True) or {}
    student_number = (data.get("student_number") or "").strip()
    first_name = (data.get("first_name") or "").strip()
    last_name = (data.get("last_name") or "").strip()
    email = (data.get("email") or "").strip()
    course_id = (data.get("course_id") or "").strip() or None
    year_level = data.get("year_level", 1)
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""

    if not all([student_number, first_name, last_name, email, password, confirm_password]):
        return jsonify({"error": "All fields are required."}), 400
    if not validate_student_number(student_number):
        return jsonify({"error": "Student number must be 4-30 alphanumeric characters or hyphens."}), 400
    if not validate_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    try:
        year_level = int(year_level)
        if not 1 <= year_level <= 6:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Year level must be between 1 and 6."}), 400
    if password != confirm_password:
        return jsonify({"error": "Passwords do not match."}), 400

    ok, msg = validate_password_strength(password)
    if not ok:
        return jsonify({"error": msg}), 400

    success, payload, status = register_student(
        student_number, first_name, last_name, email, password, course_id=course_id, year_level=year_level
    )
    return jsonify(payload), status


@auth_api_bp.route("/login", methods=["POST"])
@rate_limit(max_requests=15, window_seconds=60)
def api_login():
    """Authenticate a user and establish a secure Flask session."""
    if not Config.is_supabase_configured():
        return jsonify({"error": "Database is not configured yet. Contact the administrator."}), 503

    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    remember_me = bool(data.get("remember_me", False))

    if not email or not password:
        return jsonify({"error": "Email address and password are required."}), 400
    if not validate_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    success, payload, status = authenticate_user(email, password)
    if not success:
        return jsonify(payload), status

    user = payload["user"]
    csrf_token = session.get("csrf_token")
    session.clear()
    if csrf_token:
        session["csrf_token"] = csrf_token
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["email"] = user["email"]
    session["full_name"] = user["full_name"]
    session.permanent = True
    current_app.permanent_session_lifetime = (
        Config.REMEMBER_ME_LIFETIME if remember_me else Config.PERMANENT_SESSION_LIFETIME
    )

    redirect_url = (
        url_for("dashboard_pages.admin_dashboard")
        if user["role"] == "admin"
        else url_for("dashboard_pages.student_dashboard")
    )
    return jsonify({"message": "Login successful.", "user": user, "redirect": redirect_url}), 200


@auth_api_bp.route("/logout", methods=["POST"])
def api_logout():
    """Clear the current user session."""
    user_id = session.get("user_id")
    email = session.get("email")
    if user_id:
        log_activity(user_id, "User Logged Out", f"User {email or user_id} signed out.")
    session.clear()
    return jsonify({"message": "Logged out successfully.", "redirect": url_for("auth_pages.login_page")}), 200


@auth_api_bp.route("/forgot-password", methods=["POST"])
@rate_limit(max_requests=5, window_seconds=60)
def api_forgot_password():
    """Request a Supabase Auth password reset email."""
    if not Config.is_supabase_configured():
        return jsonify({"error": "Database is not configured yet."}), 503

    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()
    if not validate_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    _, payload, status = send_password_reset(email)
    return jsonify(payload), status


@auth_api_bp.route("/reset-password", methods=["POST"])
@rate_limit(max_requests=5, window_seconds=60)
def api_reset_password():
    """Complete password reset using access token from Supabase recovery link."""
    if not Config.is_supabase_configured():
        return jsonify({"error": "Database is not configured yet."}), 503

    data = request.get_json(silent=True) or {}
    access_token = (data.get("access_token") or "").strip()
    new_password = data.get("new_password") or ""
    confirm_password = data.get("confirm_password") or ""

    if not access_token:
        return jsonify({"error": "Invalid or expired password reset link."}), 400
    if new_password != confirm_password:
        return jsonify({"error": "Passwords do not match."}), 400

    ok, msg = validate_password_strength(new_password)
    if not ok:
        return jsonify({"error": msg}), 400

    try:
        anon_client = get_anon_client()
        user_resp = anon_client.auth.get_user(access_token)
        user = getattr(user_resp, "user", None)
        if not user:
            return jsonify({"error": "Invalid or expired recovery token."}), 401

        admin_client = get_admin_client()
        admin_client.auth.admin.update_user_by_id(user.id, {"password": new_password})
        log_activity(user.id, "Password Reset", "User completed password recovery.")
        return jsonify({"message": "Password reset successful. You can now log in."}), 200
    except Exception:
        return jsonify({"error": "Could not reset password. The link may have expired."}), 400


@auth_api_bp.route("/change-password", methods=["POST"])
@login_required
def api_change_password():
    """Change password for the currently logged-in user."""
    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""
    confirm_password = data.get("confirm_password") or ""

    if not current_password or not new_password or not confirm_password:
        return jsonify({"error": "All password fields are required."}), 400
    if new_password != confirm_password:
        return jsonify({"error": "New passwords do not match."}), 400

    _, payload, status = change_user_password(
        g.current_user["id"], g.current_user["email"], current_password, new_password
    )
    return jsonify(payload), status


@auth_api_bp.route("/me", methods=["GET"])
@login_required
def api_me():
    """Return the authenticated user's profile and student record (if student)."""
    user = dict(g.current_user)
    if user.get("role") == "student":
        try:
            client = get_admin_client()
            st = (
                client.table("students")
                .select("*, courses(id, course_code, course_name, department)")
                .eq("profile_id", user["id"])
                .limit(1)
                .execute()
            )
            user["student"] = st.data[0] if st.data else None
        except Exception:
            user["student"] = None
    return jsonify({"user": user}), 200
