"""Automated backend API, security, and CRUD tests for StudentHub."""

import types
import uuid
from datetime import datetime, timezone
import pytest

from app import create_app


# -----------------------------------------------------------------------------
# In-Memory Fake Supabase Client for Deterministic Backend Testing
# -----------------------------------------------------------------------------
class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeQuery:
    def __init__(self, db, table_name):
        self.db = db
        self.table_name = table_name
        self._op = "select"
        self._filters = []
        self._neq_filters = []
        self._in_filters = []
        self._payload = None
        self._limit = None
        self._order_col = None
        self._order_desc = False

    def select(self, *_args):
        self._op = "select"
        return self

    def insert(self, payload):
        self._op = "insert"
        self._payload = payload
        return self

    def upsert(self, payload):
        self._op = "upsert"
        self._payload = payload
        return self

    def update(self, payload):
        self._op = "update"
        self._payload = payload
        return self

    def delete(self):
        self._op = "delete"
        return self

    def eq(self, col, val):
        self._filters.append((col, val))
        return self

    def neq(self, col, val):
        self._neq_filters.append((col, val))
        return self

    def in_(self, col, vals):
        self._in_filters.append((col, set(vals)))
        return self

    def order(self, col, desc=False):
        self._order_col = col
        self._order_desc = desc
        return self

    def limit(self, n):
        self._limit = n
        return self

    def _matches(self, row):
        for col, val in self._filters:
            if row.get(col) != val:
                return False
        for col, val in self._neq_filters:
            if row.get(col) == val:
                return False
        for col, vals in self._in_filters:
            if row.get(col) not in vals:
                return False
        return True

    def _attach_relations(self, row):
        copy = dict(row)
        if self.table_name == "students" and copy.get("course_id"):
            course = next((c for c in self.db["courses"] if c["id"] == copy["course_id"]), None)
            copy["courses"] = course
        if self.table_name == "enrollments":
            copy["students"] = next((s for s in self.db["students"] if s["id"] == copy.get("student_id")), None)
            copy["courses"] = next((c for c in self.db["courses"] if c["id"] == copy.get("course_id")), None)
        if self.table_name == "activity_logs":
            copy["profiles"] = next((p for p in self.db["profiles"] if p["id"] == copy.get("user_id")), None)
        return copy

    def execute(self):
        table = self.db.setdefault(self.table_name, [])
        now = datetime.now(timezone.utc).isoformat()

        if self._op == "insert":
            rows = self._payload if isinstance(self._payload, list) else [self._payload]
            inserted = []
            for r in rows:
                item = dict(r)
                if "id" not in item and self.table_name != "system_settings":
                    item["id"] = str(uuid.uuid4())
                item.setdefault("created_at", now)
                item.setdefault("updated_at", now)
                table.append(item)
                inserted.append(dict(item))
            return FakeResponse(inserted)

        if self._op == "upsert":
            item = dict(self._payload)
            key = item.get("key")
            existing = next((r for r in table if r.get("key") == key), None)
            if existing:
                existing.update(item)
                return FakeResponse([dict(existing)])
            table.append(item)
            return FakeResponse([dict(item)])

        if self._op == "update":
            updated = []
            for r in table:
                if self._matches(r):
                    r.update(self._payload)
                    r["updated_at"] = now
                    updated.append(dict(r))
            return FakeResponse(updated)

        if self._op == "delete":
            kept, deleted = [], []
            for r in table:
                if self._matches(r):
                    deleted.append(dict(r))
                else:
                    kept.append(r)
            self.db[self.table_name] = kept
            return FakeResponse(deleted)

        matched = [self._attach_relations(r) for r in table if self._matches(r)]
        if self._order_col:
            matched.sort(key=lambda x: str(x.get(self._order_col, "")), reverse=self._order_desc)
        if self._limit is not None:
            matched = matched[: self._limit]
        return FakeResponse(matched)


class FakeAuth:
    def __init__(self, db):
        self.db = db
        self.admin = types.SimpleNamespace(
            create_user=self._create_user,
            delete_user=lambda _uid: None,
            update_user_by_id=lambda _uid, _attrs: None,
        )

    def _create_user(self, payload):
        uid = str(uuid.uuid4())
        self.db["auth_users"][payload["email"]] = {"id": uid, "password": payload["password"]}
        return types.SimpleNamespace(user=types.SimpleNamespace(id=uid, email=payload["email"]))

    def sign_up(self, payload):
        email = payload["email"]
        if email in self.db["auth_users"]:
            raise Exception("User already registered")
        uid = str(uuid.uuid4())
        self.db["auth_users"][email] = {"id": uid, "password": payload["password"]}
        return types.SimpleNamespace(user=types.SimpleNamespace(id=uid, email=email))

    def sign_in_with_password(self, payload):
        rec = self.db["auth_users"].get(payload["email"])
        if not rec or rec["password"] != payload["password"]:
            raise Exception("Invalid login credentials")
        return types.SimpleNamespace(user=types.SimpleNamespace(id=rec["id"], email=payload["email"]))

    def reset_password_for_email(self, _email, _opts=None):
        return None


class FakeSupabaseClient:
    def __init__(self, db):
        self.db = db
        self.auth = FakeAuth(db)

    def table(self, name):
        return FakeQuery(self.db, name)


@pytest.fixture()
def test_env(monkeypatch):
    admin_id = "admin-uuid-1"
    student1_profile_id = "student-uuid-1"
    student2_profile_id = "student-uuid-2"
    student1_id = "st-rec-1"
    student2_id = "st-rec-2"

    db = {
        "auth_users": {
            "admin@studenthub.edu": {"id": admin_id, "password": "Password123"},
            "student1@studenthub.edu": {"id": student1_profile_id, "password": "Password123"},
            "student2@studenthub.edu": {"id": student2_profile_id, "password": "Password123"},
        },
        "profiles": [
            {
                "id": admin_id,
                "full_name": "Admin User",
                "email": "admin@studenthub.edu",
                "role": "admin",
                "account_status": "active",
                "notification_preferences": {"email_notifications": True, "in_app_notifications": True},
            },
            {
                "id": student1_profile_id,
                "full_name": "Alice Santos",
                "email": "student1@studenthub.edu",
                "role": "student",
                "account_status": "active",
                "notification_preferences": {"email_notifications": True, "in_app_notifications": True},
            },
            {
                "id": student2_profile_id,
                "full_name": "Bob Reyes",
                "email": "student2@studenthub.edu",
                "role": "student",
                "account_status": "active",
                "notification_preferences": {"email_notifications": True, "in_app_notifications": True},
            },
        ],
        "courses": [
            {
                "id": "course-1",
                "course_code": "BSCS-101",
                "course_name": "Computer Science",
                "department": "Computing",
                "description": "Core CS",
                "status": "active",
                "created_at": "2026-01-01T00:00:00Z",
            }
        ],
        "students": [
            {
                "id": student1_id,
                "profile_id": student1_profile_id,
                "student_number": "2026-0001",
                "first_name": "Alice",
                "last_name": "Santos",
                "email": "student1@studenthub.edu",
                "course_id": "course-1",
                "year_level": 1,
                "account_status": "active",
                "created_at": "2026-01-01T00:00:00Z",
            },
            {
                "id": student2_id,
                "profile_id": student2_profile_id,
                "student_number": "2026-0002",
                "first_name": "Bob",
                "last_name": "Reyes",
                "email": "student2@studenthub.edu",
                "course_id": "course-1",
                "year_level": 2,
                "account_status": "active",
                "created_at": "2026-01-01T00:00:00Z",
            },
        ],
        "enrollments": [
            {
                "id": "enr-2",
                "student_id": student2_id,
                "course_id": "course-1",
                "semester": "1st Semester",
                "academic_year": "2026-2027",
                "enrollment_date": "2026-08-01",
                "status": "Pending",
                "created_at": "2026-08-01T00:00:00Z",
            }
        ],
        "notifications": [],
        "notification_reads": [],
        "activity_logs": [],
        "system_settings": [
            {"key": "institution_name", "value": "StudentHub University"},
            {"key": "academic_year", "value": "2026-2027"},
            {"key": "current_semester", "value": "1st Semester"},
        ],
    }

    fake_client = FakeSupabaseClient(db)

    from config import Config
    monkeypatch.setattr(Config, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(Config, "SUPABASE_ANON_KEY", "anon-key")
    monkeypatch.setattr(Config, "SUPABASE_SERVICE_ROLE_KEY", "service-key")

    for mod_path in (
        "middleware.permissions",
        "services.auth_service",
        "services.activity_service",
        "routes.auth",
        "routes.dashboard",
        "routes.students",
        "routes.courses",
        "routes.enrollments",
        "routes.notifications",
        "routes.reports",
        "routes.users",
    ):
        monkeypatch.setattr(f"{mod_path}.get_admin_client", lambda: fake_client, raising=False)
        monkeypatch.setattr(f"{mod_path}.get_anon_client", lambda: fake_client, raising=False)

    app = create_app({"TESTING": True, "SECRET_KEY": "test-secret"})
    return app, db


def _get_csrf(client):
    res = client.get("/login")
    html = res.get_data(as_text=True)
    marker = 'name="csrf-token" content="'
    start = html.index(marker) + len(marker)
    end = html.index('"', start)
    return html[start:end]


def test_unauthenticated_access_blocked(test_env):
    app, _ = test_env
    client = app.test_client()

    assert client.get("/admin/dashboard").status_code == 302
    assert client.get("/student/dashboard").status_code == 302
    assert client.get("/api/students").status_code == 401
    assert client.get("/api/users").status_code == 401
    assert client.get("/api/reports").status_code == 401


def test_csrf_protection_enforced(test_env):
    app, _ = test_env
    client = app.test_client()
    res = client.post("/api/auth/login", json={"email": "admin@studenthub.edu", "password": "Password123"})
    assert res.status_code == 403


def test_student_registration_and_duplicate_checks(test_env):
    app, _ = test_env
    client = app.test_client()
    csrf = _get_csrf(client)
    headers = {"X-CSRF-Token": csrf}

    # Weak password rejected
    res = client.post(
        "/api/auth/register",
        headers=headers,
        json={
            "student_number": "2026-0099",
            "first_name": "Test",
            "last_name": "User",
            "email": "newstudent@studenthub.edu",
            "password": "weak",
            "confirm_password": "weak",
        },
    )
    assert res.status_code == 400

    # Valid registration succeeds
    res = client.post(
        "/api/auth/register",
        headers=headers,
        json={
            "student_number": "2026-0099",
            "first_name": "Test",
            "last_name": "User",
            "email": "newstudent@studenthub.edu",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert res.status_code == 201

    # Duplicate student number rejected
    res_dup = client.post(
        "/api/auth/register",
        headers=headers,
        json={
            "student_number": "2026-0099",
            "first_name": "Other",
            "last_name": "User",
            "email": "other@studenthub.edu",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert res_dup.status_code == 409


def test_student_permissions_and_isolation(test_env):
    app, _ = test_env
    client = app.test_client()
    csrf = _get_csrf(client)
    headers = {"X-CSRF-Token": csrf}

    # Log in as student1
    login_res = client.post(
        "/api/auth/login",
        headers=headers,
        json={"email": "student1@studenthub.edu", "password": "Password123"},
    )
    assert login_res.status_code == 200
    assert login_res.get_json()["redirect"] == "/student/dashboard"

    # Student blocked from admin endpoints
    assert client.get("/admin/dashboard").status_code == 302
    assert client.get("/api/students").status_code == 403
    assert client.post("/api/courses", headers=headers, json={"course_code": "X", "course_name": "Y", "department": "Z"}).status_code == 403
    assert client.get("/api/users").status_code == 403
    assert client.get("/api/activity-logs").status_code == 403
    assert client.get("/api/reports").status_code == 403

    # Student cannot view or modify another student's enrollment
    assert client.get("/api/enrollments/enr-2").status_code == 403
    assert client.put("/api/enrollments/enr-2", headers=headers, json={"status": "Cancelled"}).status_code == 403

    # Student can submit own enrollment & duplicate is blocked
    enr_res = client.post(
        "/api/enrollments",
        headers=headers,
        json={"course_id": "course-1", "semester": "1st Semester", "academic_year": "2026-2027"},
    )
    assert enr_res.status_code == 201
    dup_enr = client.post(
        "/api/enrollments",
        headers=headers,
        json={"course_id": "course-1", "semester": "1st Semester", "academic_year": "2026-2027"},
    )
    assert dup_enr.status_code == 409


def test_admin_full_crud_reports_and_suspension(test_env):
    app, _ = test_env
    client = app.test_client()
    csrf = _get_csrf(client)
    headers = {"X-CSRF-Token": csrf}

    # Log in as admin
    login_res = client.post(
        "/api/auth/login",
        headers=headers,
        json={"email": "admin@studenthub.edu", "password": "Password123"},
    )
    assert login_res.status_code == 200
    assert login_res.get_json()["redirect"] == "/admin/dashboard"

    # Course CRUD + duplicate check
    c_res = client.post(
        "/api/courses",
        headers=headers,
        json={"course_code": "BSIT-201", "course_name": "Information Technology", "department": "Computing"},
    )
    assert c_res.status_code == 201
    course_id = c_res.get_json()["course"]["id"]
    assert client.post(
        "/api/courses",
        headers=headers,
        json={"course_code": "BSIT-201", "course_name": "Dup", "department": "Computing"},
    ).status_code == 409

    # Student CRUD
    s_res = client.post(
        "/api/students",
        headers=headers,
        json={
            "student_number": "2026-0555",
            "first_name": "Carla",
            "last_name": "Mendoza",
            "email": "carla@studenthub.edu",
            "course_id": course_id,
            "year_level": 2,
        },
    )
    assert s_res.status_code == 201
    st_id = s_res.get_json()["student"]["id"]
    assert client.put(
        f"/api/students/{st_id}",
        headers=headers,
        json={
            "student_number": "2026-0555",
            "first_name": "Carla",
            "last_name": "Mendoza-Cruz",
            "email": "carla@studenthub.edu",
            "course_id": course_id,
            "year_level": 3,
        },
    ).status_code == 200

    # Approve enrollment
    assert client.put("/api/enrollments/enr-2", headers=headers, json={"status": "Approved"}).status_code == 200

    # Notifications CRUD
    n_res = client.post(
        "/api/notifications",
        headers=headers,
        json={"title": "Midterms", "message": "Midterms start next week.", "is_published": True},
    )
    assert n_res.status_code == 201
    notif_id = n_res.get_json()["notification"]["id"]
    assert client.post(f"/api/notifications/{notif_id}/read", headers=headers).status_code == 200

    # Reports JSON, CSV, PDF
    assert client.get("/api/reports?type=students&format=json").status_code == 200
    csv_res = client.get("/api/reports?type=students&format=csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type
    pdf_res = client.get("/api/reports?type=students&format=pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.data.startswith(b"%PDF")

    # Suspend student1 and verify backend blocks login
    assert client.put(
        "/api/users/student-uuid-1/status",
        headers=headers,
        json={"account_status": "suspended"},
    ).status_code == 200
    client.post("/api/auth/logout", headers=headers)
    csrf2 = _get_csrf(client)
    blocked_login = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf2},
        json={"email": "student1@studenthub.edu", "password": "Password123"},
    )
    assert blocked_login.status_code == 403
