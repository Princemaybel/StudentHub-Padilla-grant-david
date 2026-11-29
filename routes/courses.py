"""Course management REST API endpoints."""

from flask import Blueprint, g, jsonify, request

from middleware.permissions import admin_required, login_required
from services.activity_service import log_activity
from services.supabase_service import get_admin_client

courses_bp = Blueprint("courses_api", __name__, url_prefix="/api/courses")

VALID_COURSE_STATUSES = {"active", "inactive", "archived"}


@courses_bp.route("", methods=["GET"])
@login_required
def list_courses():
    """List courses with search, department, status filters, and pagination."""
    search = (request.args.get("search") or "").strip().lower()
    department = (request.args.get("department") or "").strip()
    status_filter = (request.args.get("status") or "").strip().lower()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(200, max(1, request.args.get("per_page", default=50, type=int)))

    try:
        client = get_admin_client()
        query = client.table("courses").select("*").order("course_code", desc=False)

        if g.current_user["role"] != "admin":
            query = query.eq("status", "active")
        elif status_filter:
            query = query.eq("status", status_filter)

        if department:
            query = query.eq("department", department)

        resp = query.execute()
        rows = resp.data or []

        if search:
            rows = [
                r
                for r in rows
                if search in (r.get("course_code") or "").lower()
                or search in (r.get("course_name") or "").lower()
                or search in (r.get("department") or "").lower()
            ]

        total = len(rows)
        start = (page - 1) * per_page
        paginated = rows[start : start + per_page]

        return jsonify(
            {
                "courses": paginated,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total": total,
                    "total_pages": max(1, (total + per_page - 1) // per_page),
                },
            }
        ), 200
    except Exception:
        return jsonify({"error": "Failed to fetch courses."}), 500


@courses_bp.route("/<course_id>", methods=["GET"])
@login_required
def get_course(course_id: str):
    """View a single course."""
    try:
        client = get_admin_client()
        resp = client.table("courses").select("*").eq("id", course_id).limit(1).execute()
        if not resp.data:
            return jsonify({"error": "Course not found."}), 404
        return jsonify({"course": resp.data[0]}), 200
    except Exception:
        return jsonify({"error": "Failed to fetch course details."}), 500


@courses_bp.route("", methods=["POST"])
@admin_required
def create_course():
    """Create a new course (Admin only)."""
    data = request.get_json(silent=True) or {}
    course_code = (data.get("course_code") or "").strip().upper()
    course_name = (data.get("course_name") or "").strip()
    department = (data.get("department") or "").strip()
    description = (data.get("description") or "").strip()
    status = (data.get("status") or "active").strip().lower()

    if not all([course_code, course_name, department]):
        return jsonify({"error": "Course code, course name, and department are required."}), 400
    if status not in VALID_COURSE_STATUSES:
        return jsonify({"error": "Invalid course status."}), 400

    try:
        client = get_admin_client()
        if client.table("courses").select("id").eq("course_code", course_code).limit(1).execute().data:
            return jsonify({"error": f"Course code '{course_code}' already exists."}), 409

        inserted = (
            client.table("courses")
            .insert(
                {
                    "course_code": course_code,
                    "course_name": course_name,
                    "department": department,
                    "description": description,
                    "status": status,
                }
            )
            .execute()
        )
        course = inserted.data[0]
        log_activity(
            g.current_user["id"],
            "Course Created",
            f"Created course {course_code} - {course_name}.",
        )
        return jsonify({"message": "Course created successfully.", "course": course}), 201
    except Exception:
        return jsonify({"error": "Failed to create course."}), 500


@courses_bp.route("/<course_id>", methods=["PUT"])
@admin_required
def update_course(course_id: str):
    """Update an existing course (Admin only)."""
    data = request.get_json(silent=True) or {}
    course_code = (data.get("course_code") or "").strip().upper()
    course_name = (data.get("course_name") or "").strip()
    department = (data.get("department") or "").strip()
    description = (data.get("description") or "").strip()
    status = (data.get("status") or "active").strip().lower()

    if not all([course_code, course_name, department]):
        return jsonify({"error": "Course code, course name, and department are required."}), 400
    if status not in VALID_COURSE_STATUSES:
        return jsonify({"error": "Invalid course status."}), 400

    try:
        client = get_admin_client()
        existing = client.table("courses").select("id").eq("id", course_id).limit(1).execute()
        if not existing.data:
            return jsonify({"error": "Course not found."}), 404

        dup = (
            client.table("courses")
            .select("id")
            .eq("course_code", course_code)
            .neq("id", course_id)
            .limit(1)
            .execute()
        )
        if dup.data:
            return jsonify({"error": f"Course code '{course_code}' is already in use."}), 409

        updated = (
            client.table("courses")
            .update(
                {
                    "course_code": course_code,
                    "course_name": course_name,
                    "department": department,
                    "description": description,
                    "status": status,
                }
            )
            .eq("id", course_id)
            .execute()
        )
        course = updated.data[0]
        log_activity(
            g.current_user["id"],
            "Course Updated",
            f"Updated course {course_code} - {course_name}.",
        )
        return jsonify({"message": "Course updated successfully.", "course": course}), 200
    except Exception:
        return jsonify({"error": "Failed to update course."}), 500


@courses_bp.route("/<course_id>", methods=["DELETE"])
@admin_required
def delete_course(course_id: str):
    """Delete a course safely (prevents deletion if enrollments exist)."""
    try:
        client = get_admin_client()
        existing = client.table("courses").select("*").eq("id", course_id).limit(1).execute()
        if not existing.data:
            return jsonify({"error": "Course not found."}), 404
        course = existing.data[0]

        linked_enrollments = (
            client.table("enrollments").select("id").eq("course_id", course_id).limit(1).execute()
        )
        if linked_enrollments.data:
            return jsonify(
                {
                    "error": "Cannot delete course with existing enrollment records. Archive or set it to inactive instead."
                }
            ), 409

        # Unassign students referencing this course before deleting
        client.table("students").update({"course_id": None}).eq("course_id", course_id).execute()
        client.table("courses").delete().eq("id", course_id).execute()

        log_activity(
            g.current_user["id"],
            "Course Deleted",
            f"Deleted course {course['course_code']} - {course['course_name']}.",
        )
        return jsonify({"message": "Course deleted successfully."}), 200
    except Exception:
        return jsonify({"error": "Failed to delete course."}), 500
