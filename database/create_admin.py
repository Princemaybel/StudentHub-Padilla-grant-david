"""Secure CLI utility to create the initial Administrator account.

Usage:
    .\venv\Scripts\python.exe database/create_admin.py
"""

import getpass
import sys
from pathlib import Path

# Ensure project root is importable when run directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import Config
from services.supabase_service import get_admin_client
from services.auth_service import validate_email, validate_password_strength


def main() -> None:
    if not Config.is_supabase_configured():
        print("ERROR: Supabase credentials are not configured in .env.")
        print("Please set SUPABASE_URL, SUPABASE_ANON_KEY, and SUPABASE_SERVICE_ROLE_KEY first.")
        sys.exit(1)

    print("=== StudentHub Initial Administrator Setup ===")
    full_name = input("Admin Full Name: ").strip()
    email = input("Admin Email: ").strip().lower()
    password = getpass.getpass("Admin Password (min 8 chars, upper, lower, digit): ")
    confirm = getpass.getpass("Confirm Password: ")

    if not full_name:
        print("ERROR: Full name is required.")
        sys.exit(1)
    if not validate_email(email):
        print("ERROR: Invalid email format.")
        sys.exit(1)
    if password != confirm:
        print("ERROR: Passwords do not match.")
        sys.exit(1)
    ok, msg = validate_password_strength(password)
    if not ok:
        print(f"ERROR: {msg}")
        sys.exit(1)

    client = get_admin_client()

    try:
        # Check if profile already exists
        existing = client.table("profiles").select("id, role").eq("email", email).execute()
        if existing.data:
            print(f"ERROR: A profile with email '{email}' already exists.")
            sys.exit(1)

        user_resp = client.auth.admin.create_user(
            {
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": full_name, "role": "admin"},
            }
        )
        user = user_resp.user
        if not user:
            print("ERROR: Failed to create user in Supabase Auth.")
            sys.exit(1)

        client.table("profiles").insert(
            {
                "id": user.id,
                "full_name": full_name,
                "email": email,
                "role": "admin",
                "account_status": "active",
            }
        ).execute()

        print(f"\nSUCCESS: Administrator '{full_name}' ({email}) created!")
        print("You can now log in at /login.")
    except Exception as exc:
        print(f"ERROR: Could not create administrator: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
