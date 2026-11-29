"""Activity logging service for auditing important administrative and user actions."""

from typing import Optional
from services.supabase_service import get_admin_client


def log_activity(user_id: Optional[str], action: str, description: str) -> None:
    """Record an activity log entry in Supabase.

    Errors are caught so audit logging does not break primary operations.
    """
    try:
        client = get_admin_client()
        client.table("activity_logs").insert(
            {
                "user_id": user_id,
                "action": action,
                "description": description,
            }
        ).execute()
    except Exception:
        # Avoid exposing internal errors or breaking user-facing workflows
        pass
