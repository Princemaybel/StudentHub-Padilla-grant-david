"""Dashboard page routes and statistics API."""

from flask import Blueprint, g, jsonify, render_template

from middleware.permissions import admin_required, login_required, student_required
from services.supabase_service import get_admin_client

dashboard_pages_bp = Blueprint("dashboard_pages", __name__)
dashboard_api_bp = Blueprint("dashboard_api", __name__, url_prefix="/api/dashboard")


@dashboard_pages_bp.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    return render_template("admin_dashboard.html", user=g.current_user)


@dashboard_pages_bp.route("/student/dashboard")
@student_required
def student_dashboard():
    return render_template("student_dashboard.html", user=g.current_user)


@dashboard_api_bp.route("/stats", methods=["GET"])
@login_required
def api_dashboard_stats():
    """Return live dashboard statistics from Supabase based on user role."""
    client = get_admin_client()
    user = g.current_user

    try:
        if user["role"] == "admin":
            students_resp = (
                client.table("students")
                .select("id, student_number, first_name, last_name, email, year_level, account_status, created_at, courses(course_code, course_name)")
                .order("created_at", desc=True)
                .execute()
            )
            courses_resp = client.table("courses").select("id, course_code, course_name, status").execute()
            enrollments_resp = (
                client.table("enrollments")
                .select("id, status, semester, academic_year, enrollment_date, created_at, students(student_number, first_name, last_name), courses(course_code, course_name)")
                .order("created_at", desc=True)
                .execute()
            )
            logs_resp = (
                client.table("activity_logs")
                .select("id, action, description, created_at, profiles(full_name, email)")
                .order("created_at", desc=True)
                .limit(8)
                .execute()
            )
            notif_resp = (
                client.table("notifications")
                .select("id, title, message, is_published, created_at")
                .order("created_at", desc=True)
                .limit(5)
                .execute()
            )

            students = students_resp.data or []
            courses = courses_resp.data or []
            enrollments = enrollments_resp.data or []

            total_students = len(students)
            active_students = sum(1 for s in students if s.get("account_status") == "active")
            total_courses = len(courses)
            total_enrollments = len(enrollments)
            pending_enrollments = sum(1 for e in enrollments if e.get("status") == "Pending")
            approved_enrollments = sum(1 for e in enrollments if e.get("status") == "Approved")
            rejected_enrollments = sum(1 for e in enrollments if e.get("status") == "Rejected")
            cancelled_enrollments = sum(1 for e in enrollments if e.get("status") == "Cancelled")

            return jsonify(
                {
                    "summary": {
                        "total_students": total_students,
                        "active_students": active_students,
                        "total_courses": total_courses,
                        "total_enrollments": total_enrollments,
                        "pending_enrollments": pending_enrollments,
                    },
                    "enrollment_breakdown": {
                        "Pending": pending_enrollments,
                        "Approved": approved_enrollments,
                        "Rejected": rejected_enrollments,
                        "Cancelled": cancelled_enrollments,
                    },
                    "recent_students": students[:5],
                    "recent_enrollments": enrollments[:5],
                    "recent_activities": logs_resp.data or [],
                    "recent_notifications": notif_resp.data or [],
                }
            ), 200

        # Student dashboard stats (strictly scoped to current student)
        st_resp = (
            client.table("students")
            .select("*, courses(id, course_code, course_name, department)")
            .eq("profile_id", user["id"])
            .limit(1)
            .execute()
        )
        student = st_resp.data[0] if st_resp.data else None

        enrollments = []
        if student:
            enr_resp = (
                client.table("enrollments")
                .select("*, courses(course_code, course_name, department)")
                .eq("student_id", student["id"])
                .order("created_at", desc=True)
                .execute()
            )
            enrollments = enr_resp.data or []

        notif_resp = (
            client.table("notifications")
            .select("id, title, message, created_at")
            .eq("is_published", True)
            .order("created_at", desc=True)
            .limit(5)
            .execute()
        )
        reads_resp = (
            client.table("notification_reads")
            .select("notification_id")
            .eq("profile_id", user["id"])
            .execute()
        )
        read_ids = {r["notification_id"] for r in (reads_resp.data or [])}
        recent_notifications = [
            {**n, "is_read": n["id"] in read_ids} for n in (notif_resp.data or [])
        ]

        return jsonify(
            {
                "student": student,
                "summary": {
                    "total_enrollments": len(enrollments),
                    "pending_enrollments": sum(1 for e in enrollments if e.get("status") == "Pending"),
                    "approved_enrollments": sum(1 for e in enrollments if e.get("status") == "Approved"),
                    "unread_notifications": sum(1 for n in recent_notifications if not n["is_read"]),
                },
                "recent_enrollments": enrollments[:5],
                "recent_notifications": recent_notifications,
            }
        ), 200

    except Exception:
        return jsonify({"error": "Failed to load dashboard statistics."}), 500
