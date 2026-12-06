# https://studenthub-zry1.onrender.com/
# StudentHub — Student Information Management System

## 1. Project Overview

**StudentHub** is a full-stack university Student Information Management System built with **HTML5, CSS3, Vanilla JavaScript, Python Flask (REST API), and Supabase (PostgreSQL + Auth)**.

All database and authentication operations pass strictly through the Flask backend—the browser never connects directly to Supabase or receives service-role credentials.

---

## 2. Features

- **Authentication & Security:** Login with Remember Me, Student Self-Registration, Forgot/Reset Password via Supabase Auth, Show/Hide Password, CSRF protection, rate limiting, and backend-enforced role permissions.
- **Role-Based Portals:** Separate **Admin Dashboard** and **Student Portal** with responsive sidebar navigation.
- **Student Management (Full CRUD):** Create, search, filter by course/year level, paginate, view details, edit, and safely delete student records.
- **Course Management (Full CRUD):** Create, search, filter by department/status, view details, edit, prevent duplicate course codes, and block unsafe deletions when enrollments exist.
- **Enrollment Management (Full CRUD):** Students submit enrollment requests and cancel pending ones; Admins approve, reject, edit, or delete enrollments; duplicate active requests are prevented.
- **Notification Center:** Admins create, edit, publish, and delete announcements; students view published announcements and track read/unread status.
- **User Management:** Admins search/filter accounts by role/status and suspend or reactivate accounts (enforced on the backend).
- **Reports & Export:** Live reports (Complete Student List, Students by Course, Students by Year Level, Enrollment Summary, Pending/Approved/Rejected Enrollments) with **Print**, **CSV Export**, and **PDF Export**.
- **Activity Logs & Settings:** Automatic audit logging of important actions, system academic year/semester settings, notification preferences, and password changes.

---

## 3. Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript (`fetch()` API), Responsive Design
- **Backend:** Python 3.13, Flask 3.1, REST API
- **Database & Auth:** Supabase PostgreSQL (with Row Level Security), Supabase Auth
- **Exports & Testing:** ReportLab (PDF), `csv` (CSV), `pytest` (automated API tests)

---

## 4. Installation Requirements

- **Python 3.11+** (verified with Python 3.13.5)
- **Supabase Account & Project** (free tier works)
- **Visual Studio Code** (recommended)
- **Git** (for version control and GitHub submission)

---

## 5. Project Folder Structure

```text
studenthub/
├── app.py
├── config.py
├── requirements.txt
├── .env
├── .env.example
├── .gitignore
├── README.md
├── database/
│   ├── schema.sql
│   └── create_admin.py
├── middleware/
│   └── permissions.py
├── routes/
│   ├── auth.py
│   ├── courses.py
│   ├── dashboard.py
│   ├── enrollments.py
│   ├── notifications.py
│   ├── reports.py
│   ├── students.py
│   └── users.py
├── services/
│   ├── activity_service.py
│   ├── auth_service.py
│   └── supabase_service.py
├── templates/
│   ├── login.html
│   ├── register.html
│   ├── forgot_password.html
│   ├── reset_password.html
│   ├── admin_dashboard.html
│   └── student_dashboard.html
├── static/
│   ├── css/
│   │   ├── style.css
│   │   ├── auth.css
│   │   └── dashboard.css
│   └── js/
│       ├── auth.js
│       ├── dashboard.js
│       ├── students.js
│       ├── courses.js
│       ├── enrollments.js
│       ├── notifications.js
│       ├── admin_extra.js
│       └── student_portal.js
└── tests/
    └── test_api.py
```

---

## 6. Python Virtual Environment Setup (Windows PowerShell)

```powershell
cd C:\Users\Ian Austria\Documents\studenthub
python -m venv venv
.\venv\Scripts\Activate.ps1
```

---

## 7. Package Installation

```powershell
.\venv\Scripts\pip.exe install -r requirements.txt
```

---

## 8. Supabase Project Setup

1. Sign in to [Supabase](https://supabase.com) and create a new project.
2. Go to **Project Settings → API** and copy:
   - **Project URL** (`SUPABASE_URL`)
   - **anon public** key (`SUPABASE_ANON_KEY`)
   - **service_role secret** key (`SUPABASE_SERVICE_ROLE_KEY`) — *keep this strictly server-side!*
3. **Email Configuration (for Forgot Password & Registration):**
   - In Supabase Dashboard, go to **Authentication → URL Configuration**.
   - Set **Site URL** to `http://127.0.0.1:5000`.
   - Under **Redirect URLs**, add `http://127.0.0.1:5000/reset-password`.
   - (Optional for development) Under **Authentication → Providers → Email**, you can disable **Confirm email** if you want students to log in immediately after registering without clicking an email link.

---

## 9. SQL Schema Installation

1. Open your Supabase project → **SQL Editor → New Query**.
2. Copy the entire contents of `database/schema.sql` and paste it into the editor.
3. Click **Run** to create all 7+ tables (`profiles`, `courses`, `students`, `enrollments`, `notifications`, `notification_reads`, `activity_logs`, `system_settings`), indexes, triggers, and Row Level Security (RLS) policies.

---

## 10. Environment Variable Configuration

Edit the `.env` file (or copy `.env.example` to `.env`):

```env
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_ANON_KEY=your-supabase-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-supabase-service-role-key
SECRET_KEY=replace-with-a-long-random-secret-string
FLASK_ENV=development
APP_BASE_URL=http://127.0.0.1:5000
```

> **Important:** Never commit `.env` to GitHub. It is already listed in `.gitignore`.

---

## 11. Administrator Account Setup

For security, there is **no public Admin registration page**. Create the initial administrator using the included setup script:

```powershell
.\venv\Scripts\python.exe database/create_admin.py
```

Follow the prompts to enter the administrator's full name, email, and strong password.

---

## 12. Running the Flask Application

```powershell
.\venv\Scripts\python.exe app.py
```

Open your browser to `http://127.0.0.1:5000`.

---

## 13. Testing the Application

### Automated Backend Tests

Run the `pytest` suite (tests auth, CSRF, role permissions, student isolation, CRUD, reports, and account suspension):

```powershell
.\venv\Scripts\pytest.exe -v
```

### Manual Testing Checklist

1. **Authentication:** Register a student at `/register`, log in at `/login`, test Remember Me, test Forgot Password, and test Logout.
2. **Admin CRUD:** Log in as Admin → add a Course, add a Student, create/approve an Enrollment, create & publish a Notification.
3. **Search, Filter & Pagination:** Test search boxes, dropdown filters, single-record View modals, Edit modals, and Delete confirmation dialogs.
4. **Student Portal:** Log in as a Student → verify only own enrollments appear, submit a new enrollment request, mark a notification as read, and confirm `/admin/dashboard` is blocked.
5. **Reports & Logs:** Generate reports, export CSV and PDF, and verify actions appear in Activity Logs.

---

## 14. GitHub Repository Setup

```powershell
git init
git add .
git commit -m "Initial commit: StudentHub SIMS"
git branch -M main
git remote add origin https://github.com/<your-username>/studenthub.git
git push -u origin main
```

---

## 15. Security Notes

- **Server-Only Service Key:** `SUPABASE_SERVICE_ROLE_KEY` is used only in `services/supabase_service.py` on the Flask server and is never sent to the browser.
- **Role Enforcement:** Every admin endpoint uses `@admin_required`, which queries the `profiles` table on the backend and verifies `role == 'admin'` and `account_status == 'active'`.
- **CSRF & Rate Limiting:** All state-changing API requests require a valid `X-CSRF-Token` header; login, registration, and password reset endpoints are rate-limited.
