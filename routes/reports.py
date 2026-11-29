"""Admin reporting and CSV/PDF export REST API endpoints."""

import csv
import io
from datetime import datetime
from typing import Any, Dict, List

from flask import Blueprint, Response, jsonify, request
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from middleware.permissions import admin_required
from services.supabase_service import get_admin_client

reports_bp = Blueprint("reports_api", __name__, url_prefix="/api/reports")


def _build_csv(headers: List[str], rows: List[List[Any]]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue()


def _build_pdf(title: str, headers: List[str], rows: List[List[Any]]) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>StudentHub — {title}</b>", styles["Title"]),
        Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]),
        Spacer(1, 14),
    ]

    table_data = [headers] + [[str(cell) for cell in row] for row in rows]
    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F294A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


@reports_bp.route("", methods=["GET"])
@admin_required
def generate_report():
    """Generate live reports from Supabase with JSON, CSV, or PDF output."""
    report_type = (request.args.get("type") or "students").strip()
    export_format = (request.args.get("format") or "json").strip().lower()
    search = (request.args.get("search") or "").strip().lower()
    course_id = (request.args.get("course_id") or "").strip()
    year_level = (request.args.get("year_level") or "").strip()

    client = get_admin_client()

    try:
        title = "Report"
        headers: List[str] = []
        rows: List[List[Any]] = []

        if report_type in ("students", "students_by_course", "students_by_year"):
            query = (
                client.table("students")
                .select("*, courses(course_code, course_name)")
                .order("last_name", desc=False)
            )
            if course_id:
                query = query.eq("course_id", course_id)
            if year_level and year_level.isdigit():
                query = query.eq("year_level", int(year_level))
            students = query.execute().data or []

            if search:
                students = [
                    s
                    for s in students
                    if search in (s.get("student_number") or "").lower()
                    or search in (s.get("first_name") or "").lower()
                    or search in (s.get("last_name") or "").lower()
                    or search in (s.get("email") or "").lower()
                ]

            if report_type == "students_by_course":
                title = "Students by Course"
                counts: Dict[str, int] = {}
                for s in students:
                    c = s.get("courses") or {}
                    label = f"{c.get('course_code', 'Unassigned')} - {c.get('course_name', 'No Course')}"
                    counts[label] = counts.get(label, 0) + 1
                headers = ["Course", "Total Students"]
                rows = [[k, v] for k, v in sorted(counts.items())]
            elif report_type == "students_by_year":
                title = "Students by Year Level"
                counts_yr: Dict[int, int] = {}
                for s in students:
                    yr = s.get("year_level") or 1
                    counts_yr[yr] = counts_yr.get(yr, 0) + 1
                headers = ["Year Level", "Total Students"]
                rows = [[f"Year {yr}", cnt] for yr, cnt in sorted(counts_yr.items())]
            else:
                title = "Complete Student List"
                headers = ["Student Number", "Full Name", "Email", "Course", "Year Level", "Status"]
                for s in students:
                    c = s.get("courses") or {}
                    course_label = f"{c.get('course_code', '-')}"
                    rows.append(
                        [
                            s.get("student_number", ""),
                            f"{s.get('first_name', '')} {s.get('last_name', '')}".strip(),
                            s.get("email", ""),
                            course_label,
                            f"Year {s.get('year_level', 1)}",
                            (s.get("account_status") or "active").title(),
                        ]
                    )

        elif report_type in (
            "enrollment_summary",
            "pending_enrollments",
            "approved_enrollments",
            "rejected_enrollments",
        ):
            status_map = {
                "pending_enrollments": "Pending",
                "approved_enrollments": "Approved",
                "rejected_enrollments": "Rejected",
            }
            query = (
                client.table("enrollments")
                .select("*, students(student_number, first_name, last_name), courses(course_code, course_name)")
                .order("created_at", desc=True)
            )
            if report_type in status_map:
                query = query.eq("status", status_map[report_type])
            enrollments = query.execute().data or []

            if search:
                enrollments = [
                    e
                    for e in enrollments
                    if search in ((e.get("students") or {}).get("student_number") or "").lower()
                    or search in ((e.get("students") or {}).get("first_name") or "").lower()
                    or search in ((e.get("students") or {}).get("last_name") or "").lower()
                    or search in ((e.get("courses") or {}).get("course_code") or "").lower()
                ]

            if report_type == "enrollment_summary":
                title = "Enrollment Summary"
                summary_counts: Dict[str, int] = {"Pending": 0, "Approved": 0, "Rejected": 0, "Cancelled": 0}
                for e in enrollments:
                    st = e.get("status", "Pending")
                    summary_counts[st] = summary_counts.get(st, 0) + 1
                headers = ["Enrollment Status", "Total Count"]
                rows = [[k, v] for k, v in summary_counts.items()]
            else:
                title = f"{status_map[report_type]} Enrollments"
                headers = ["Student Number", "Student Name", "Course", "Semester", "Academic Year", "Date", "Status"]
                for e in enrollments:
                    st_obj = e.get("students") or {}
                    c_obj = e.get("courses") or {}
                    rows.append(
                        [
                            st_obj.get("student_number", ""),
                            f"{st_obj.get('first_name', '')} {st_obj.get('last_name', '')}".strip(),
                            f"{c_obj.get('course_code', '')} - {c_obj.get('course_name', '')}",
                            e.get("semester", ""),
                            e.get("academic_year", ""),
                            e.get("enrollment_date", ""),
                            e.get("status", ""),
                        ]
                    )
        else:
            return jsonify({"error": "Unknown report type."}), 400

        if export_format == "csv":
            csv_data = _build_csv(headers, rows)
            filename = f"studenthub_{report_type}.csv"
            return Response(
                csv_data,
                mimetype="text/csv",
                headers={"Content-Disposition": f"attachment; filename={filename}"},
            )

        if export_format == "pdf":
            pdf_bytes = _build_pdf(title, headers, rows)
            filename = f"studenthub_{report_type}.pdf"
            return Response(
                pdf_bytes,
                mimetype="application/pdf",
                headers={"Content-Disposition": f"attachment; filename={filename}"},
            )

        return jsonify({"title": title, "headers": headers, "rows": rows, "total": len(rows)}), 200
    except Exception:
        return jsonify({"error": "Failed to generate report."}), 500
