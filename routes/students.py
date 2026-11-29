"""Student management REST API endpoints."""

from flask import Blueprint, g, jsonify, request

from middleware.permissions import admin_required, login_required
from services.activity_service import log_activity
from services.auth_service import validate_email, validate_student_number
from services.supabase_service import get_admin_client

students_bp = Blueprint("students_api", __name__, url_prefix="/api/students")

VALID_STATUSES = {"active", "suspended", "inactive"}


@students_bp.route("", methods=["GET"])
@admin_required
def list_students():
    """List students with search, course/year filters, and pagination (Admin only)."""
    search = (request.args.get("search") or "").strip().lower()
    course_id = (request.args.get("course_id") or "").strip()
    year_level = (request.args.get("year_level") or "").strip()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", default=10, type=int)))

    try:
        client = get_admin_client()
        query = (
            client.table("students")
            .select("*, courses(id, course_code, course_name, department)")
            .order("created_at", desc=True)
        )
        if course_id:
            query = query.eq("course_id", course_id)
        if year_level and year_level.isdigit():
            query = query.eq("year_level", int(year_level))

        resp = query.execute()
        rows = resp.data or []

        if search:
            rows = [
                r
                for r in rows
                if search in (r.get("student_number") or "").lower()
                or search in (r.get("first_name") or "").lower()
                or search in (r.get("last_name") or "").lower()
                or search in (f"{r.get('first_name', '')} {r.get('last_name', '')}").lower()
                or search in (r.get("email") or "").lower()
            ]

        total = len(rows)
        start = (page - 1) * per_page
        paginated = rows[start : start + per_page]

        return jsonify(
            {
                "students": paginated,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total": total,
                    "total_pages": max(1, (total + per_page - 1) // per_page),
                },
            }
        ), 200
    except Exception:
        return jsonify({"error": "Failed to fetch students."}), 500


@students_bp.route("/me", methods=["GET", "PUT"])
@login_required
def student_self():
    """Allow a logged-in student to view or update permitted personal fields."""
    if g.current_user.get("role") != "student":
        return jsonify({"error": "Endpoint is for student accounts."}), 403

    client = get_admin_client()
    try:
        resp = (
            client.table("students")
            .select("*, courses(id, course_code, course_name, department)")
            .eq("profile_id", g.current_user["id"])
            .limit(1)
            .execute()
        )
        if not resp.data:
            return jsonify({"error": "Student record not found."}), 404
        student = resp.data[0]

        if request.method == "GET":
            return jsonify({"student": student}), 200

        data = request.get_json(silent=True) or {}
        first_name = (data.get("first_name") or "").strip()
        last_name = (data.get("last_name") or "").strip()
        if not first_name or not last_name:
            return jsonify({"error": "First name and last name are required."}), 400

        updated = (
            client.table("students")
            .update({"first_name": first_name, "last_name": last_name})
            .eq("id", student["id"])
            .execute()
        )
        client.table("profiles").update({"full_name": f"{first_name} {last_name}"}).eq(
            "id", g.current_user["id"]
        ).execute()

        log_activity(
            g.current_user["id"],
            "Profile Updated",
            f"Student {student['student_number']} updated personal info.",
        )
        return jsonify({"message": "Profile updated successfully.", "student": updated.data[0]}), 200
    except Exception:
        return jsonify({"error": "Failed to process student profile."}), 500


@students_bp.route("/<student_id>", methods=["GET"])
@login_required
def get_student(student_id: str):
    """View a single student record (Admin or owning student)."""
    try:
        client = get_admin_client()
        resp = (
            client.table("students")
            .select("*, courses(id, course_code, course_name, department)")
            .eq("id", student_id)
            .limit(1)
            .execute()
        )
        if not resp.data:
            return jsonify({"error": "Student not found."}), 404
        student = resp.data[0]

        if g.current_user["role"] != "admin" and student.get("profile_id") != g.current_user["id"]:
            return jsonify({"error": "You are not authorized to view this student record."}), 403

        return jsonify({"student": student}), 200
    except Exception:
        return jsonify({"error": "Failed to fetch student details."}), 500


@students_bp.route("", methods=["POST"])
@admin_required
def create_student():
    """Create a new student record (Admin only)."""
    data = request.get_json(silent=True) or {}
    student_number = (data.get("student_number") or "").strip().upper()
    first_name = (data.get("first_name") or "").strip()
    last_name = (data.get("last_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    course_id = (data.get("course_id") or "").strip() or None
    year_level = data.get("year_level", 1)
    account_status = (data.get("account_status") or "active").strip().lower()

    if not all([student_number, first_name, last_name, email]):
        return jsonify({"error": "Student number, first name, last name, and email are required."}), 400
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
    if account_status not in VALID_STATUSES:
        return jsonify({"error": "Invalid account status."}), 400

    try:
        client = get_admin_client()
        if client.table("students").select("id").eq("student_number", student_number).limit(1).execute().data:
            return jsonify({"error": "A student with this student number already exists."}), 409
        if client.table("students").select("id").eq("email", email).limit(1).execute().data:
            return jsonify({"error": "A student with this email already exists."}), 409

        # Link to existing profile if one exists for that email
        prof = client.table("profiles").select("id").eq("email", email).limit(1).execute()
        profile_id = prof.data[0]["id"] if prof.data else None

        inserted = (
            client.table("students")
            .insert(
                {
                    "profile_id": profile_id,
                    "student_number": student_number,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "course_id": course_id,
                    "year_level": year_level,
                    "account_status": account_status,
                }
            )
            .execute()
        )
        student = inserted.data[0]
        log_activity(
            g.current_user["id"],
            "Student Created",
            f"Created student {first_name} {last_name} ({student_number}).",
        )
        return jsonify({"message": "Student added successfully.", "student": student}), 201
    except Exception:
        return jsonify({"error": "Failed to create student record."}), 500


@students_bp.route("/<student_id>", methods=["PUT"])
@admin_required
def update_student(student_id: str):
    """Update an existing student record (Admin only)."""
    data = request.get_json(silent=True) or {}
    student_number = (data.get("student_number") or "").strip().upper()
    first_name = (data.get("first_name") or "").strip()
    last_name = (data.get("last_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    course_id = (data.get("course_id") or "").strip() or None
    year_level = data.get("year_level", 1)
    account_status = (data.get("account_status") or "active").strip().lower()

    if not all([student_number, first_name, last_name, email]):
        return jsonify({"error": "Student number, first name, last name, and email are required."}), 400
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
    if account_status not in VALID_STATUSES:
        return jsonify({"error": "Invalid account status."}), 400

    try:
        client = get_admin_client()
        existing = client.table("students").select("*").eq("id", student_id).limit(1).execute()
        if not existing.data:
            return jsonify({"error": "Student not found."}), 404

        dup_num = (
            client.table("students")
            .select("id")
            .eq("student_number", student_number)
            .neq("id", student_id)
            .limit(1)
            .execute()
        )
        if dup_num.data:
            return jsonify({"error": "Another student already uses this student number."}), 409

        dup_email = (
            client.table("students")
            .select("id")
            .eq("email", email)
            .neq("id", student_id)
            .limit(1)
            .execute()
        )
        if dup_email.data:
            return jsonify({"error": "Another student already uses this email address."}), 409

        updated = (
            client.table("students")
            .update(
                {
                    "student_number": student_number,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "course_id": course_id,
                    "year_level": year_level,
                    "account_status": account_status,
                }
            )
            .eq("id", student_id)
            .execute()
        )
        student = updated.data[0]

        # Sync linked profile if present
        if student.get("profile_id"):
            client.table("profiles").update(
                {
                    "full_name": f"{first_name} {last_name}",
                    "account_status": account_status,
                }
            ).eq("id", student["profile_id"]).execute()

        log_activity(
            g.current_user["id"],
            "Student Updated",
            f"Updated student {first_name} {last_name} ({student_number}).",
        )
        return jsonify({"message": "Student updated successfully.", "student": student}), 200
    except Exception:
        return jsonify({"error": "Failed to update student record."}), 500


@students_bp.route("/<student_id>", methods=["DELETE"])
@admin_required
def delete_student(student_id: str):
    """Delete a student record safely (Admin only)."""
    try:
        client = get_admin_client()
        existing = client.table("students").select("*").eq("id", student_id).limit(1).execute()
        if not existing.data:
            return jsonify({"error": "Student not found."}), 404
        student = existing.data[0]

        # Remove related enrollments first to keep referential integrity explicit
        client.table("enrollments").delete().eq("student_id", student_id).execute()
        client.table("students").delete().eq("id", student_id).execute()

        log_activity(
            g.current_user["id"],
            "Student Deleted",
            f"Deleted student {student['first_name']} {student['last_name']} ({student['student_number']}).",
        )
        return jsonify({"message": "Student deleted successfully."}), 200
    except Exception:
        return jsonify({"error": "Failed to delete student record."}), 500
