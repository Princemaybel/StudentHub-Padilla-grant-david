"""User management, activity logs, and system/account settings REST API endpoints."""

from flask import Blueprint, g, jsonify, request

from middleware.permissions import admin_required, login_required
from services.activity_service import log_activity
from services.supabase_service import get_admin_client

users_bp = Blueprint("users_api", __name__)

VALID_ACCOUNT_STATUSES = {"active", "suspended", "inactive"}


@users_bp.route("/api/users", methods=["GET"])
@admin_required
def list_users():
    """List registered user accounts with search, role filter, and pagination (Admin only)."""
    search = (request.args.get("search") or "").strip().lower()
    role_filter = (request.args.get("role") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip().lower()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", default=10, type=int)))

    try:
        client = get_admin_client()
        query = client.table("profiles").select("*").order("created_at", desc=True)
        if role_filter in ("admin", "student"):
            query = query.eq("role", role_filter)
        if status_filter in VALID_ACCOUNT_STATUSES:
            query = query.eq("account_status", status_filter)

        rows = query.execute().data or []
        if search:
            rows = [
                r
                for r in rows
                if search in (r.get("full_name") or "").lower()
                or search in (r.get("email") or "").lower()
            ]

        total = len(rows)
        start = (page - 1) * per_page
        return jsonify(
            {
                "users": rows[start : start + per_page],
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total": total,
                    "total_pages": max(1, (total + per_page - 1) // per_page),
                },
            }
        ), 200
    except Exception:
        return jsonify({"error": "Failed to fetch user accounts."}), 500


@users_bp.route("/api/users/<user_id>/status", methods=["PUT"])
@admin_required
def update_user_status(user_id: str):
    """Activate, suspend, or deactivate a user account (Admin only)."""
    data = request.get_json(silent=True) or {}
    new_status = (data.get("account_status") or "").strip().lower()

    if new_status not in VALID_ACCOUNT_STATUSES:
        return jsonify({"error": "Invalid account status."}), 400
    if user_id == g.current_user["id"] and new_status != "active":
        return jsonify({"error": "You cannot suspend or deactivate your own administrator account."}), 400

    try:
        client = get_admin_client()
        existing = client.table("profiles").select("*").eq("id", user_id).limit(1).execute()
        if not existing.data:
            return jsonify({"error": "User account not found."}), 404

        updated = (
            client.table("profiles")
            .update({"account_status": new_status})
            .eq("id", user_id)
            .execute()
        )
        # Sync student record status if linked
        client.table("students").update({"account_status": new_status}).eq("profile_id", user_id).execute()

        log_activity(
            g.current_user["id"],
            "User Status Changed",
            f"Changed status of {existing.data[0]['email']} to {new_status}.",
        )
        return jsonify({"message": f"Account status updated to {new_status}.", "user": updated.data[0]}), 200
    except Exception:
        return jsonify({"error": "Failed to update user status."}), 500


@users_bp.route("/api/activity-logs", methods=["GET"])
@admin_required
def list_activity_logs():
    """View system activity logs (Admin only)."""
    search = (request.args.get("search") or "").strip().lower()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", default=15, type=int)))

    try:
        client = get_admin_client()
        resp = (
            client.table("activity_logs")
            .select("*, profiles(full_name, email, role)")
            .order("created_at", desc=True)
            .limit(300)
            .execute()
        )
        rows = resp.data or []
        if search:
            rows = [
                r
                for r in rows
                if search in (r.get("action") or "").lower()
                or search in (r.get("description") or "").lower()
                or search in ((r.get("profiles") or {}).get("email") or "").lower()
            ]

        total = len(rows)
        start = (page - 1) * per_page
        return jsonify(
            {
                "logs": rows[start : start + per_page],
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total": total,
                    "total_pages": max(1, (total + per_page - 1) // per_page),
                },
            }
        ), 200
    except Exception:
        return jsonify({"error": "Failed to fetch activity logs."}), 500


@users_bp.route("/api/settings", methods=["GET", "PUT"])
@login_required
def handle_settings():
    """Read or update account/system settings."""
    client = get_admin_client()

    if request.method == "GET":
        try:
            sys_resp = client.table("system_settings").select("key, value").execute()
            sys_settings = {row["key"]: row["value"] for row in (sys_resp.data or [])}
            return jsonify({"user": g.current_user, "system": sys_settings}), 200
        except Exception:
            return jsonify({"error": "Failed to load settings."}), 500

    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    notif_prefs = data.get("notification_preferences")

    try:
        profile_updates = {}
        if full_name:
            profile_updates["full_name"] = full_name
        if isinstance(notif_prefs, dict):
            profile_updates["notification_preferences"] = {
                "email_notifications": bool(notif_prefs.get("email_notifications", True)),
                "in_app_notifications": bool(notif_prefs.get("in_app_notifications", True)),
            }

        if profile_updates:
            client.table("profiles").update(profile_updates).eq("id", g.current_user["id"]).execute()

        # Admin-only system configuration updates
        if g.current_user["role"] == "admin":
            for key in ("institution_name", "academic_year", "current_semester"):
                if key in data and str(data[key]).strip():
                    client.table("system_settings").upsert(
                        {"key": key, "value": str(data[key]).strip()}
                    ).execute()
            log_activity(g.current_user["id"], "Settings Updated", "Administrator updated system/account settings.")
        else:
            log_activity(g.current_user["id"], "Settings Updated", "Student updated account preferences.")

        return jsonify({"message": "Settings saved successfully."}), 200
    except Exception:
        return jsonify({"error": "Failed to save settings."}), 500
