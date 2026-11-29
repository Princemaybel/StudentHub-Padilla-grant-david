"""Seed 134 realistic Filipino student records into Supabase.

Student numbers are randomly sampled in the range 24-00000 to 24-00300.
Usage:
    .\venv\Scripts\python.exe database/seed_dummy_students.py
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.supabase_service import get_admin_client

FIRST_NAMES = [
    "Juan", "Maria", "Jose", "Ana", "Mark", "Angelica", "John Paul", "Camille",
    "Christian", "Patricia", "Joshua", "Jasmine", "Carlo", "Nicole", "Rafael",
    "Bea", "Gabriel", "Clarisse", "Miguel", "Katrina", "Daniel", "Bianca",
    "Paolo", "Sophia", "Kevin", "Hannah", "Adrian", "Alyssa", "Jericho",
    "Kristine", "kenneth", "Denise", "Francis", "Shiela", "Alvin", "Mae",
    "Patrick", "Joyce", "Vincent", "Erica", "Nathaniel", "Lovely", "Justin",
    "trisha", "Ivan", "Michelle", "Bryan", "Rica", "Dominic", "Abigail",
]

LAST_NAMES = [
    "Santos", "Reyes", "Cruz", "Bautista", "Ocampo", "Garcia", "Mendoza",
    "Torres", "Tomas", "Andrada", "Aquino", "Ramos", "Castillo", "Villanueva",
    "Fernandez", "Rivera", "Gonzales", "De Leon", "Navarro", "Salazar",
    "Mercado", "Del Rosario", "Flores", "Soriano", "Perez", "De Guzman",
    "Castro", "Diaz", "Manalo", "Pangilinan", "Tolentino", "Padilla",
    "Evangelista", "Santiago", "Serrano", "Valdez", "Aguilar", "Alvarez",
    "Morales", "Pascual", "Jimenez", "Miranda", "Vargas", "Cabrera",
]

DEFAULT_COURSES = [
    {
        "course_code": "BSCS",
        "course_name": "Bachelor of Science in Computer Science",
        "department": "College of Computing Studies",
        "description": "Core computing, algorithms, software engineering, and databases.",
        "status": "active",
    },
    {
        "course_code": "BSIT",
        "course_name": "Bachelor of Science in Information Technology",
        "department": "College of Computing Studies",
        "description": "Enterprise systems, networking, web development, and IT infrastructure.",
        "status": "active",
    },
    {
        "course_code": "BSBA",
        "course_name": "Bachelor of Science in Business Administration",
        "department": "College of Business",
        "description": "Management, finance, marketing, and organizational leadership.",
        "status": "active",
    },
    {
        "course_code": "BSED",
        "course_name": "Bachelor of Secondary Education",
        "department": "College of Education",
        "description": "Pedagogy, curriculum design, and classroom instruction.",
        "status": "active",
    },
    {
        "course_code": "BSN",
        "course_name": "Bachelor of Science in Nursing",
        "department": "College of Allied Health",
        "description": "Clinical nursing practice, community health, and patient care.",
        "status": "active",
    },
]


def main() -> None:
    client = get_admin_client()

    # Ensure courses exist
    courses = client.table("courses").select("id, course_code").execute().data or []
    if not courses:
        inserted_courses = client.table("courses").insert(DEFAULT_COURSES).execute().data or []
        courses = inserted_courses
        print(f"Seeded {len(courses)} default courses.")

    course_ids = [c["id"] for c in courses]

    # Fetch existing student numbers and emails to avoid duplicates
    existing = client.table("students").select("student_number, email").execute().data or []
    used_numbers = {r["student_number"] for r in existing}
    used_emails = {r["email"].lower() for r in existing}

    available_nums = [f"24-{i:05d}" for i in range(301) if f"24-{i:05d}" not in used_numbers]
    random.shuffle(available_nums)

    target_count = 134
    if len(available_nums) < target_count:
        raise RuntimeError(f"Only {len(available_nums)} numbers left in 24-00000..24-00300.")

    rows = []
    for idx in range(target_count):
        student_number = available_nums[idx]
        first = random.choice(FIRST_NAMES).title()
        last = random.choice(LAST_NAMES).title()

        slug_first = first.lower().replace(" ", "")
        slug_last = last.lower().replace(" ", "")
        num_suffix = student_number.replace("24-", "")
        email = f"{slug_first}.{slug_last}.{num_suffix}@studenthub.edu.ph"
        while email in used_emails:
            email = f"{slug_first}.{slug_last}.{num_suffix}.{random.randint(10, 99)}@studenthub.edu.ph"
        used_emails.add(email)

        rows.append(
            {
                "student_number": student_number,
                "first_name": first,
                "last_name": last,
                "email": email,
                "course_id": random.choice(course_ids) if course_ids else None,
                "year_level": random.randint(1, 4),
                "account_status": random.choices(["active", "inactive", "suspended"], weights=[90, 6, 4])[0],
            }
        )

    client.table("students").insert(rows).execute()
    print(f"SUCCESS: Inserted {len(rows)} Filipino student records (24-00000 to 24-00300).")


if __name__ == "__main__":
    main()
