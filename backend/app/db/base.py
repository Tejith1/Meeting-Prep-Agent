from typing import AsyncGenerator
from supabase import Client, ClientOptions, create_client

from app.core.config import settings
from app.db.supabase_session import SupabaseAsyncSession
from app.models.models import Base

supabase_client: Client = create_client(
    settings.SUPABASE_URL,
    settings.SUPABASE_SERVICE_ROLE_KEY,
    options=ClientOptions(auto_refresh_token=False, persist_session=False),
)


def AsyncSessionLocal() -> SupabaseAsyncSession:
    return SupabaseAsyncSession(supabase_client)


async def get_db() -> AsyncGenerator[SupabaseAsyncSession, None]:
    session = SupabaseAsyncSession(supabase_client)
    try:
        yield session
    finally:
        await session.close()


async def init_db() -> None:
    # Tables are managed directly in Supabase; verify client is initialized.
    return None
