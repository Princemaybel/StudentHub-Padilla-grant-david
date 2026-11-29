"""Seed sample enrollments, published announcements, and activity logs for submission demo.

Usage:
    ./venv/Scripts/python.exe database/seed_sample_data.py
"""

import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.supabase_service import get_admin_client


def main() -> None:
    client = get_admin_client()

    students = client.table("students").select("id, student_number, course_id").limit(50).execute().data or []
    courses = client.table("courses").select("id, course_code").execute().data or []
    admins = client.table("profiles").select("id").eq("role", "admin").limit(1).execute().data or []
    admin_id = admins[0]["id"] if admins else None

    if not students or not courses:
        print("ERROR: Seed students and courses first.")
        sys.exit(1)

    # 1. Seed sample enrollments if fewer than 10 exist
    existing_enr = client.table("enrollments").select("id, student_id, course_id").execute().data or []
    if len(existing_enr) < 10:
        statuses = ["Approved", "Approved", "Approved", "Pending", "Pending", "Rejected", "Cancelled"]
        semesters = ["1st Semester", "2nd Semester"]
        enr_rows = []
        used_keys = set()

        for st in students[:30]:
            course_id = st.get("course_id") or random.choice(courses)["id"]
            semester = random.choice(semesters)
            academic_year = "2026-2027"
            status = random.choice(statuses)
            key = (st["id"], course_id, semester, academic_year)
            if key in used_keys:
                continue
            used_keys.add(key)
            enr_rows.append(
                {
                    "student_id": st["id"],
                    "course_id": course_id,
                    "semester": semester,
                    "academic_year": academic_year,
                    "enrollment_date": (date.today() - timedelta(days=random.randint(1, 30))).isoformat(),
                    "status": status,
                }
            )

        if enr_rows:
            client.table("enrollments").insert(enr_rows).execute()
            print(f"Seeded {len(enr_rows)} sample enrollments.")
    else:
        print(f"Enrollments already populated ({len(existing_enr)} rows).")

    # 2. Seed sample announcements if none exist
    existing_notif = client.table("notifications").select("id").execute().data or []
    if not existing_notif:
        announcements = [
            {
                "title": "Welcome to Academic Year 2026-2027",
                "message": "Classes for the 1st Semester officially begin on August 17, 2026. Please verify your enrollment status in the Student Portal.",
                "created_by": admin_id,
                "is_published": True,
            },
            {
                "title": "Enrollment Request Deadline Extended",
                "message": "Students who have not yet submitted their course enrollment requests may do so until Friday at 5:00 PM.",
                "created_by": admin_id,
                "is_published": True,
            },
            {
                "title": "University ID Validation Schedule",
                "message": "All active students are requested to visit the Registrar's Office for 1st Semester ID validation according to their year level.",
                "created_by": admin_id,
                "is_published": True,
            },
            {
                "title": "System Maintenance Notice (Draft)",
                "message": "Scheduled database backup and maintenance this Sunday from 1:00 AM to 3:00 AM.",
                "created_by": admin_id,
                "is_published": False,
            },
        ]
        client.table("notifications").insert(announcements).execute()
        print(f"Seeded {len(announcements)} sample announcements (3 published, 1 draft).")
    else:
        print(f"Notifications already populated ({len(existing_notif)} rows).")

    # 3. Record seed activity log
    client.table("activity_logs").insert(
        {
            "user_id": admin_id,
            "action": "System Data Seeded",
            "description": "Populated sample enrollments and campus announcements for StudentHub.",
        }
    ).execute()
    print("SUCCESS: Sample data is ready for submission!")


if __name__ == "__main__":
    main()
