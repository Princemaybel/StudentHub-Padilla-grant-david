"""Enrollment management REST API endpoints."""

from datetime import date
from flask import Blueprint, g, jsonify, request

from middleware.permissions import admin_required, login_required
from services.activity_service import log_activity
from services.supabase_service import get_admin_client

enrollments_bp = Blueprint("enrollments_api", __name__, url_prefix="/api/enrollments")

VALID_STATUSES = {"Pending", "Approved", "Rejected", "Cancelled"}
VALID_SEMESTERS = {"1st Semester", "2nd Semester", "Summer"}


@enrollments_bp.route("", methods=["GET"])
@login_required
def list_enrollments():
    """List enrollments. Admins see all; students see only their own."""
    search = (request.args.get("search") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip()
    semester = (request.args.get("semester") or "").strip()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", default=10, type=int)))

    try:
        client = get_admin_client()
        query = (
            client.table("enrollments")
            .select(
                "*, students(id, student_number, first_name, last_name, email, profile_id), "
                "courses(id, course_code, course_name, department)"
            )
            .order("created_at", desc=True)
        )

        if g.current_user["role"] != "admin":
            st = (
                client.table("students")
                .select("id")
                .eq("profile_id", g.current_user["id"])
                .limit(1)
                .execute()
            )
            if not st.data:
                return jsonify(
                    {
                        "enrollments": [],
                        "pagination": {"page": 1, "per_page": per_page, "total": 0, "total_pages": 1},
                    }
                ), 200
            query = query.eq("student_id", st.data[0]["id"])

        if status_filter:
            query = query.eq("status", status_filter)
        if semester:
            query = query.eq("semester", semester)

        resp = query.execute()
        rows = resp.data or []

        if search:
            rows = [
                r
                for r in rows
                if search in ((r.get("students") or {}).get("student_number") or "").lower()
                or search in ((r.get("students") or {}).get("first_name") or "").lower()
                or search in ((r.get("students") or {}).get("last_name") or "").lower()
                or search in ((r.get("courses") or {}).get("course_code") or "").lower()
                or search in ((r.get("courses") or {}).get("course_name") or "").lower()
                or search in (r.get("academic_year") or "").lower()
            ]

        total = len(rows)
        start = (page - 1) * per_page
        paginated = rows[start : start + per_page]

        return jsonify(
            {
                "enrollments": paginated,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total": total,
                    "total_pages": max(1, (total + per_page - 1) // per_page),
                },
            }
        ), 200
    except Exception:
        return jsonify({"error": "Failed to fetch enrollments."}), 500


@enrollments_bp.route("/<enrollment_id>", methods=["GET"])
@login_required
def get_enrollment(enrollment_id: str):
    """View a single enrollment record (Admin or owning student)."""
    try:
        client = get_admin_client()
        resp = (
            client.table("enrollments")
            .select(
                "*, students(id, student_number, first_name, last_name, email, profile_id), "
                "courses(id, course_code, course_name, department)"
            )
            .eq("id", enrollment_id)
            .limit(1)
            .execute()
        )
        if not resp.data:
            return jsonify({"error": "Enrollment not found."}), 404
        enr = resp.data[0]

        if g.current_user["role"] != "admin":
            owner_profile = (enr.get("students") or {}).get("profile_id")
            if owner_profile != g.current_user["id"]:
                return jsonify({"error": "You are not authorized to view this enrollment."}), 403

        return jsonify({"enrollment": enr}), 200
    except Exception:
        return jsonify({"error": "Failed to fetch enrollment details."}), 500


@enrollments_bp.route("", methods=["POST"])
@login_required
def create_enrollment():
    """Create an enrollment (Admin) or submit an enrollment request (Student)."""
    data = request.get_json(silent=True) or {}
    course_id = (data.get("course_id") or "").strip()
    semester = (data.get("semester") or "").strip()
    academic_year = (data.get("academic_year") or "").strip()
    enrollment_date = (data.get("enrollment_date") or date.today().isoformat()).strip()

    if not all([course_id, semester, academic_year]):
        return jsonify({"error": "Course, semester, and academic year are required."}), 400
    if semester not in VALID_SEMESTERS:
        return jsonify({"error": "Invalid semester selected."}), 400

    client = get_admin_client()
    try:
        if g.current_user["role"] == "admin":
            student_id = (data.get("student_id") or "").strip()
            if not student_id:
                return jsonify({"error": "Student is required."}), 400
            status = (data.get("status") or "Pending").strip()
            if status not in VALID_STATUSES:
                return jsonify({"error": "Invalid enrollment status."}), 400
        else:
            st = (
                client.table("students")
                .select("id")
                .eq("profile_id", g.current_user["id"])
                .limit(1)
                .execute()
            )
            if not st.data:
                return jsonify({"error": "Student record not found for your account."}), 404
            student_id = st.data[0]["id"]
            status = "Pending"  # Students can only submit Pending requests

        # Verify course exists and is active
        course_resp = client.table("courses").select("id, course_code, status").eq("id", course_id).limit(1).execute()
        if not course_resp.data:
            return jsonify({"error": "Selected course does not exist."}), 404
        if g.current_user["role"] != "admin" and course_resp.data[0]["status"] != "active":
            return jsonify({"error": "This course is not currently open for enrollment."}), 400

        # Prevent duplicate active (Pending or Approved) enrollment for same student/course/semester/year
        dup = (
            client.table("enrollments")
            .select("id, status")
            .eq("student_id", student_id)
            .eq("course_id", course_id)
            .eq("semester", semester)
            .eq("academic_year", academic_year)
            .in_("status", ["Pending", "Approved"])
            .limit(1)
            .execute()
        )
        if dup.data:
            return jsonify(
                {"error": "An active enrollment or pending request already exists for this course, semester, and academic year."}
            ), 409

        inserted = (
            client.table("enrollments")
            .insert(
                {
                    "student_id": student_id,
                    "course_id": course_id,
                    "semester": semester,
                    "academic_year": academic_year,
                    "enrollment_date": enrollment_date,
                    "status": status,
                }
            )
            .execute()
        )
        enr = inserted.data[0]
        log_activity(
            g.current_user["id"],
            "Enrollment Submitted",
            f"Enrollment ({status}) created for course {course_resp.data[0]['course_code']} ({semester}, {academic_year}).",
        )
        return jsonify({"message": "Enrollment submitted successfully.", "enrollment": enr}), 201
    except Exception:
        return jsonify({"error": "Failed to create enrollment."}), 500


@enrollments_bp.route("/<enrollment_id>", methods=["PUT"])
@login_required
def update_enrollment(enrollment_id: str):
    """Update enrollment (Admin: full update/approve/reject; Student: cancel own Pending)."""
    data = request.get_json(silent=True) or {}
    client = get_admin_client()

    try:
        existing = (
            client.table("enrollments")
            .select("*, students(id, profile_id, student_number), courses(course_code)")
            .eq("id", enrollment_id)
            .limit(1)
            .execute()
        )
        if not existing.data:
            return jsonify({"error": "Enrollment not found."}), 404
        enr = existing.data[0]

        if g.current_user["role"] != "admin":
            owner_profile = (enr.get("students") or {}).get("profile_id")
            if owner_profile != g.current_user["id"]:
                return jsonify({"error": "You are not authorized to modify this enrollment."}), 403
            if data.get("status") != "Cancelled" or enr.get("status") != "Pending":
                return jsonify({"error": "Students can only cancel their own Pending enrollment requests."}), 403
            updated = (
                client.table("enrollments")
                .update({"status": "Cancelled"})
                .eq("id", enrollment_id)
                .execute()
            )
            log_activity(
                g.current_user["id"],
                "Enrollment Cancelled",
                f"Student cancelled pending enrollment {enrollment_id}.",
            )
            return jsonify({"message": "Enrollment request cancelled.", "enrollment": updated.data[0]}), 200

        # Admin update
        new_status = (data.get("status") or enr["status"]).strip()
        semester = (data.get("semester") or enr["semester"]).strip()
        academic_year = (data.get("academic_year") or enr["academic_year"]).strip()
        course_id = (data.get("course_id") or enr["course_id"]).strip()

        if new_status not in VALID_STATUSES:
            return jsonify({"error": "Invalid enrollment status."}), 400
        if semester not in VALID_SEMESTERS:
            return jsonify({"error": "Invalid semester."}), 400

        updated = (
            client.table("enrollments")
            .update(
                {
                    "status": new_status,
                    "semester": semester,
                    "academic_year": academic_year,
                    "course_id": course_id,
                }
            )
            .eq("id", enrollment_id)
            .execute()
        )

        # If approved, also update student's current course_id if not set
        if new_status == "Approved":
            client.table("students").update({"course_id": course_id}).eq("id", enr["student_id"]).execute()

        action_label = f"Enrollment {new_status}" if new_status in ("Approved", "Rejected") else "Enrollment Updated"
        st_num = (enr.get("students") or {}).get("student_number", enr["student_id"])
        c_code = (enr.get("courses") or {}).get("course_code", course_id)
        log_activity(
            g.current_user["id"],
            action_label,
            f"Enrollment for {st_num} in {c_code} set to {new_status}.",
        )
        return jsonify({"message": f"Enrollment updated ({new_status}).", "enrollment": updated.data[0]}), 200
    except Exception:
        return jsonify({"error": "Failed to update enrollment."}), 500


@enrollments_bp.route("/<enrollment_id>", methods=["DELETE"])
@admin_required
def delete_enrollment(enrollment_id: str):
    """Delete an enrollment record (Admin only)."""
    try:
        client = get_admin_client()
        existing = client.table("enrollments").select("id").eq("id", enrollment_id).limit(1).execute()
        if not existing.data:
            return jsonify({"error": "Enrollment not found."}), 404

        client.table("enrollments").delete().eq("id", enrollment_id).execute()
        log_activity(g.current_user["id"], "Enrollment Deleted", f"Deleted enrollment {enrollment_id}.")
        return jsonify({"message": "Enrollment deleted successfully."}), 200
    except Exception:
        return jsonify({"error": "Failed to delete enrollment."}), 500
