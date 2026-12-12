"""Small Supabase REST layer. Only the server holds the service-role key."""
import httpx
from fastapi import HTTPException

from .config import get_settings


class Store:
    def __init__(self) -> None:
        settings = get_settings()
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise HTTPException(status_code=503, detail="La base de datos aún no está configurada.")
        self.base = settings.supabase_url.rstrip("/") + "/rest/v1"
        self.key = settings.supabase_service_role_key

    def headers(self, prefer: str | None = None) -> dict[str, str]:
        result = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        }
        if prefer:
            result["Prefer"] = prefer
        return result

    async def request(self, method: str, table: str, *, params=None, payload=None):
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.request(
                    method,
                    f"{self.base}/{table}",
                    headers=self.headers("return=representation"),
                    params=params,
                    json=payload,
                )
            if response.status_code >= 400:
                raise HTTPException(status_code=502, detail="Error al guardar o consultar los datos.")
            return response.json() if response.content else []
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="La base de datos no responde.") from exc

    async def create_conversation(self, user_id: str, title: str) -> dict:
        rows = await self.request(
            "POST", "conversations",
            payload={"user_id": user_id, "title": title[:100]},
        )
        if not rows:
            raise HTTPException(status_code=502, detail="No se pudo crear la conversación.")
        return rows[0]

    async def get_conversation(self, user_id: str, conversation_id: str) -> dict:
        rows = await self.request(
            "GET", "conversations",
            params={"id": f"eq.{conversation_id}", "user_id": f"eq.{user_id}", "select": "id,title"},
        )
        if not rows:
            raise HTTPException(status_code=404, detail="No se encontró esa conversación.")
        return rows[0]

    async def list_messages(self, user_id: str, conversation_id: str, limit: int) -> list[dict]:
        return await self.request(
            "GET", "messages",
            params={
                "user_id": f"eq.{user_id}",
                "conversation_id": f"eq.{conversation_id}",
                "select": "role,content,created_at",
                "order": "created_at.desc",
                "limit": str(limit),
            },
        )

    async def add_message(self, user_id: str, conversation_id: str, role: str, content: str) -> None:
        await self.request(
            "POST", "messages",
            payload={
                "user_id": user_id,
                "conversation_id": conversation_id,
                "role": role,
                "content": content,
            },
        )
