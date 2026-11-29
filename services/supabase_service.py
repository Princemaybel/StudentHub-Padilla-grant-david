"""Server-side Supabase client factory.

The frontend must NEVER connect directly to Supabase. All database and Auth
operations are routed through Flask using this service.
"""

from supabase import Client, create_client
from config import Config


def get_anon_client() -> Client:
    """Return a Supabase client initialized with the anon key for Auth flows."""
    if not Config.SUPABASE_URL or not Config.SUPABASE_ANON_KEY:
        raise RuntimeError(
            "Supabase is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY in .env."
        )
    return create_client(Config.SUPABASE_URL, Config.SUPABASE_ANON_KEY)


def get_admin_client() -> Client:
    """Return a server-only Supabase client using the service_role key."""
    if not Config.SUPABASE_URL or not Config.SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError(
            "Supabase service role is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env."
        )
    return create_client(Config.SUPABASE_URL, Config.SUPABASE_SERVICE_ROLE_KEY)
