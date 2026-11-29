"""Authentication business logic backed by Supabase Auth and PostgreSQL."""

import re
from typing import Any, Dict, Tuple

from config import Config
from services.activity_service import log_activity
from services.supabase_service import get_admin_client, get_anon_client

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
STUDENT_NUM_REGEX = re.compile(r"^[A-Za-z0-9-]{4,30}$")


def validate_email(email: str) -> bool:
    """Return True if email has a valid format."""
    return bool(email and EMAIL_REGEX.match(email.strip()))


def validate_student_number(student_number: str) -> bool:
    """Return True if student number is alphanumeric/hyphenated (4-30 chars)."""
    return bool(student_number and STUDENT_NUM_REGEX.match(student_number.strip()))


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """Validate password length and complexity."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must include at least one number."
    return True, ""


def register_student(
    student_number: str,
    first_name: str,
    last_name: str,
    email: str,
    password: str,
    course_id: str | None = None,
    year_level: int = 1,
) -> Tuple[bool, Dict[str, Any], int]:
    """Register a new student account. Always assigns the 'student' role."""
    student_number = student_number.strip().upper()
    first_name = first_name.strip()
    last_name = last_name.strip()
    email = email.strip().lower()
    full_name = f"{first_name} {last_name}".strip()

    admin_client = get_admin_client()
    anon_client = get_anon_client()

    # Check duplicate student_number or email before creating Auth user
    dup_num = (
        admin_client.table("students")
        .select("id")
        .eq("student_number", student_number)
        .limit(1)
        .execute()
    )
    if dup_num.data:
        return False, {"error": "Student number is already registered."}, 409

    dup_email_profile = (
        admin_client.table("profiles")
        .select("id")
        .eq("email", email)
        .limit(1)
        .execute()
    )
    dup_email_student = (
        admin_client.table("students")
        .select("id")
        .eq("email", email)
        .limit(1)
        .execute()
    )
    if dup_email_profile.data or dup_email_student.data:
        return False, {"error": "Email address is already registered."}, 409

    # Create user in Supabase Auth
    try:
        auth_resp = anon_client.auth.sign_up(
            {
                "email": email,
                "password": password,
                "options": {
                    "data": {
                        "full_name": full_name,
                        "role": "student",
                    }
                },
            }
        )
    except Exception as exc:
        msg = str(exc)
        if "already registered" in msg.lower():
            return False, {"error": "Email address is already registered."}, 409
        return False, {"error": "Registration failed. Please check your details and try again."}, 400

    user = getattr(auth_resp, "user", None)
    if not user or not getattr(user, "id", None):
        return False, {"error": "Could not create authentication account."}, 400

    user_id = user.id

    # Create profile and student records (role hardcoded to 'student')
    try:
        admin_client.table("profiles").insert(
            {
                "id": user_id,
                "full_name": full_name,
                "email": email,
                "role": "student",
                "account_status": "active",
            }
        ).execute()

        admin_client.table("students").insert(
            {
                "profile_id": user_id,
                "student_number": student_number,
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "course_id": course_id or None,
                "year_level": year_level,
                "account_status": "active",
            }
        ).execute()
    except Exception:
        # Roll back auth user if profile/student creation fails
        try:
            admin_client.auth.admin.delete_user(user_id)
        except Exception:
            pass
        return False, {"error": "Failed to create student profile. Please try again."}, 500

    log_activity(user_id, "Student Registered", f"Student {full_name} ({student_number}) registered.")
    return (
        True,
        {
            "message": "Registration successful! You can now log in.",
            "user": {"id": user_id, "email": email, "full_name": full_name, "role": "student"},
        },
        201,
    )


def authenticate_user(email: str, password: str) -> Tuple[bool, Dict[str, Any], int]:
    """Authenticate a user via Supabase Auth and verify active profile status."""
    email = email.strip().lower()
    anon_client = get_anon_client()
    admin_client = get_admin_client()

    try:
        auth_resp = anon_client.auth.sign_in_with_password({"email": email, "password": password})
    except Exception as exc:
        if "email not confirmed" in str(exc).lower():
            return (
                False,
                {
                    "error": "Email not confirmed. Check your inbox or disable 'Confirm email' in Supabase Auth → Providers → Email."
                },
                401,
            )
        return False, {"error": "Invalid email address or password."}, 401

    user = getattr(auth_resp, "user", None)
    if not user:
        return False, {"error": "Invalid email address or password."}, 401

    profile_resp = (
        admin_client.table("profiles")
        .select("id, full_name, email, role, account_status")
        .eq("id", user.id)
        .limit(1)
        .execute()
    )
    if not profile_resp.data:
        return False, {"error": "User profile not found. Please contact an administrator."}, 403

    profile = profile_resp.data[0]
    if profile.get("account_status") != "active":
        return False, {"error": "Your account is currently suspended or inactive. Contact an administrator."}, 403

    role = profile.get("role", "student")
    action = "Admin Logged In" if role == "admin" else "Student Logged In"
    log_activity(user.id, action, f"{profile.get('full_name')} ({email}) signed in.")

    return True, {"user": profile}, 200


def send_password_reset(email: str) -> Tuple[bool, Dict[str, Any], int]:
    """Trigger Supabase Auth password recovery email."""
    email = email.strip().lower()
    anon_client = get_anon_client()
    try:
        anon_client.auth.reset_password_for_email(
            email,
            {"redirect_to": f"{Config.APP_BASE_URL}/reset-password"},
        )
    except Exception:
        # Return generic success to prevent email enumeration
        pass
    return (
        True,
        {"message": "If an account exists for that email, a password reset link has been sent."},
        200,
    )


def change_user_password(user_id: str, email: str, current_password: str, new_password: str) -> Tuple[bool, Dict[str, Any], int]:
    """Verify current password and update to new password via Supabase Auth."""
    ok, msg = validate_password_strength(new_password)
    if not ok:
        return False, {"error": msg}, 400

    anon_client = get_anon_client()
    admin_client = get_admin_client()

    try:
        anon_client.auth.sign_in_with_password({"email": email, "password": current_password})
    except Exception:
        return False, {"error": "Current password is incorrect."}, 401

    try:
        admin_client.auth.admin.update_user_by_id(user_id, {"password": new_password})
        log_activity(user_id, "Password Changed", f"User {email} updated their password.")
        return True, {"message": "Password updated successfully."}, 200
    except Exception:
        return False, {"error": "Could not update password. Please try again."}, 500
