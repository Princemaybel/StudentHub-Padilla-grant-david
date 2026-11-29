"""Notification center REST API endpoints."""

from flask import Blueprint, g, jsonify, request

from middleware.permissions import admin_required, login_required
from services.activity_service import log_activity
from services.supabase_service import get_admin_client

notifications_bp = Blueprint("notifications_api", __name__, url_prefix="/api/notifications")


@notifications_bp.route("", methods=["GET"])
@login_required
def list_notifications():
    """List notifications. Admins see all; students see published ones with read status."""
    try:
        client = get_admin_client()
        query = (
            client.table("notifications")
            .select("*, profiles(full_name)")
            .order("created_at", desc=True)
        )
        if g.current_user["role"] != "admin":
            query = query.eq("is_published", True)

        resp = query.execute()
        rows = resp.data or []

        reads_resp = (
            client.table("notification_reads")
            .select("notification_id, read_at")
            .eq("profile_id", g.current_user["id"])
            .execute()
        )
        read_map = {r["notification_id"]: r["read_at"] for r in (reads_resp.data or [])}

        enriched = [
            {
                **n,
                "is_read": n["id"] in read_map,
                "read_at": read_map.get(n["id"]),
            }
            for n in rows
        ]
        return jsonify({"notifications": enriched}), 200
    except Exception:
        return jsonify({"error": "Failed to fetch notifications."}), 500


@notifications_bp.route("", methods=["POST"])
@admin_required
def create_notification():
    """Create a new announcement/notification (Admin only)."""
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()
    is_published = bool(data.get("is_published", False))

    if not title or not message:
        return jsonify({"error": "Title and message are required."}), 400

    try:
        client = get_admin_client()
        inserted = (
            client.table("notifications")
            .insert(
                {
                    "title": title,
                    "message": message,
                    "created_by": g.current_user["id"],
                    "is_published": is_published,
                }
            )
            .execute()
        )
        notif = inserted.data[0]
        action = "Notification Published" if is_published else "Notification Created"
        log_activity(g.current_user["id"], action, f"{action}: {title}")
        return jsonify({"message": "Notification saved successfully.", "notification": notif}), 201
    except Exception:
        return jsonify({"error": "Failed to create notification."}), 500


@notifications_bp.route("/<notification_id>", methods=["PUT"])
@admin_required
def update_notification(notification_id: str):
    """Update or publish/unpublish an announcement (Admin only)."""
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()
    is_published = bool(data.get("is_published", False))

    if not title or not message:
        return jsonify({"error": "Title and message are required."}), 400

    try:
        client = get_admin_client()
        existing = client.table("notifications").select("id").eq("id", notification_id).limit(1).execute()
        if not existing.data:
            return jsonify({"error": "Notification not found."}), 404

        updated = (
            client.table("notifications")
            .update({"title": title, "message": message, "is_published": is_published})
            .eq("id", notification_id)
            .execute()
        )
        action = "Notification Published" if is_published else "Notification Updated"
        log_activity(g.current_user["id"], action, f"Updated notification: {title}")
        return jsonify({"message": "Notification updated successfully.", "notification": updated.data[0]}), 200
    except Exception:
        return jsonify({"error": "Failed to update notification."}), 500


@notifications_bp.route("/<notification_id>", methods=["DELETE"])
@admin_required
def delete_notification(notification_id: str):
    """Delete an announcement (Admin only)."""
    try:
        client = get_admin_client()
        existing = client.table("notifications").select("title").eq("id", notification_id).limit(1).execute()
        if not existing.data:
            return jsonify({"error": "Notification not found."}), 404

        client.table("notifications").delete().eq("id", notification_id).execute()
        log_activity(
            g.current_user["id"],
            "Notification Deleted",
            f"Deleted notification: {existing.data[0]['title']}",
        )
        return jsonify({"message": "Notification deleted successfully."}), 200
    except Exception:
        return jsonify({"error": "Failed to delete notification."}), 500


@notifications_bp.route("/<notification_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notification_id: str):
    """Mark a published notification as read for the current user."""
    try:
        client = get_admin_client()
        notif = (
            client.table("notifications")
            .select("id, is_published")
            .eq("id", notification_id)
            .limit(1)
            .execute()
        )
        if not notif.data:
            return jsonify({"error": "Notification not found."}), 404
        if not notif.data[0]["is_published"] and g.current_user["role"] != "admin":
            return jsonify({"error": "Notification is not published."}), 403

        existing = (
            client.table("notification_reads")
            .select("id")
            .eq("notification_id", notification_id)
            .eq("profile_id", g.current_user["id"])
            .limit(1)
            .execute()
        )
        if not existing.data:
            client.table("notification_reads").insert(
                {
                    "notification_id": notification_id,
                    "profile_id": g.current_user["id"],
                }
            ).execute()
        return jsonify({"message": "Marked as read."}), 200
    except Exception:
        return jsonify({"error": "Failed to mark notification as read."}), 500
