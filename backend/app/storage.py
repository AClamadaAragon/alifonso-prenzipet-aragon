"""Supabase REST persistence; service-role credentials never leave the server."""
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
        h = {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        if prefer:
            h["Prefer"] = prefer
        return h

    async def request(self, method: str, table: str, *, params=None, payload=None, prefer: str | None = None):
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.request(method, f"{self.base}/{table}",
                    headers=self.headers(prefer or "return=representation"), params=params, json=payload)
            if response.status_code >= 400:
                # Avoid exposing database internals or secrets to clients.
                raise HTTPException(status_code=502, detail="Error al guardar o consultar los datos.")
            return response.json() if response.content else []
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="La base de datos no responde.") from exc

    async def rpc(self, function: str, payload: dict):
        return await self.request("POST", "rpc/" + function, payload=payload)

    async def create_conversation(self, user_id: str, title: str) -> dict:
        rows = await self.request("POST", "conversations", payload={"user_id": user_id, "title": title[:100]})
        if not rows: raise HTTPException(status_code=502, detail="No se pudo crear la conversación.")
        return rows[0]

    async def get_conversation(self, user_id: str, conversation_id: str) -> dict:
        rows = await self.request("GET", "conversations", params={"id": f"eq.{conversation_id}", "user_id": f"eq.{user_id}", "select": "id,title"})
        if not rows: raise HTTPException(status_code=404, detail="No se encontró esa conversación.")
        return rows[0]

    async def list_messages(self, user_id: str, conversation_id: str, limit: int) -> list[dict]:
        return await self.request("GET", "messages", params={"user_id": f"eq.{user_id}", "conversation_id": f"eq.{conversation_id}", "select": "role,content,created_at", "order": "created_at.desc", "limit": str(limit)})

    async def list_conversations(self, user_id: str):
        return await self.request("GET", "conversations", params={"user_id": f"eq.{user_id}", "select": "id,title,created_at,updated_at", "order": "updated_at.desc", "limit": "100"})

    async def get_messages_for_display(self, user_id: str, conversation_id: str):
        await self.get_conversation(user_id, conversation_id)
        rows = await self.request("GET", "messages", params={"user_id": f"eq.{user_id}", "conversation_id": f"eq.{conversation_id}", "select": "role,content,created_at", "order": "created_at.asc", "limit": "200"})
        return rows

    async def add_message(self, user_id: str, conversation_id: str, role: str, content: str) -> None:
        await self.request("POST", "messages", payload={"user_id": user_id, "conversation_id": conversation_id, "role": role, "content": content})

    async def list_memories(self, user_id: str):
        rows = await self.request("GET", "memories", params={"user_id": f"eq.{user_id}", "status": "eq.active", "select": "id,title,current_version_no,created_at,updated_at", "order": "updated_at.desc", "limit": "100"})
        if not rows:
            return []
        memory_ids = ",".join(row["id"] for row in rows)
        versions = await self.request("GET", "memory_versions", params={"memory_id": f"in.({memory_ids})", "user_id": f"eq.{user_id}", "select": "memory_id,version_no,content,is_sensitive,consented_at,created_at", "order": "version_no.desc", "limit": str(len(rows) * 50)})
        grouped = {}
        for version in versions:
            grouped.setdefault(version["memory_id"], []).append(version)
        for row in rows:
            row["versions"] = grouped.get(row["id"], [])
            row["current"] = next((v for v in row["versions"] if v["version_no"] == row["current_version_no"]), None)
        return rows

    async def create_memory(self, user_id: str, title: str, content: str, sensitive: bool, consented_at: str | None):
        return await self.rpc("create_memory_with_version", {"p_user_id": user_id, "p_title": title, "p_content": content, "p_sensitive": sensitive, "p_consented_at": consented_at})

    async def add_memory_version(self, user_id: str, memory_id: str, content: str, sensitive: bool, consented_at: str | None):
        return await self.rpc("add_memory_version", {"p_user_id": user_id, "p_memory_id": memory_id, "p_content": content, "p_sensitive": sensitive, "p_consented_at": consented_at})

    async def select_memory_version(self, user_id: str, memory_id: str, version_no: int):
        return await self.rpc("select_memory_version", {"p_user_id": user_id, "p_memory_id": memory_id, "p_version_no": version_no})

    async def delete_memory(self, user_id: str, memory_id: str):
        return await self.request("DELETE", "memories", params={"id": f"eq.{memory_id}", "user_id": f"eq.{user_id}"})

    async def delete_all_memories(self, user_id: str):
        return await self.request("DELETE", "memories", params={"user_id": f"eq.{user_id}"})

    async def list_journal(self, user_id: str):
        rows = await self.request("GET", "journal_entries", params={"user_id": f"eq.{user_id}", "status": "eq.active", "select": "id,category,title,current_version_no,created_at,updated_at", "order": "updated_at.desc", "limit": "100"})
        if not rows:
            return []
        entry_ids = ",".join(row["id"] for row in rows)
        versions = await self.request("GET", "journal_versions", params={"entry_id": f"in.({entry_ids})", "user_id": f"eq.{user_id}", "select": "entry_id,version_no,body,is_sensitive,consented_at,created_at", "order": "version_no.desc", "limit": str(len(rows) * 50)})
        grouped = {}
        for version in versions:
            grouped.setdefault(version["entry_id"], []).append(version)
        for row in rows:
            row["versions"] = grouped.get(row["id"], [])
            row["current"] = next((v for v in row["versions"] if v["version_no"] == row["current_version_no"]), None)
        return rows

    async def create_journal(self, user_id: str, category: str, title: str, body: str, sensitive: bool, consented_at: str | None):
        return await self.rpc("create_journal_with_version", {"p_user_id": user_id, "p_category": category, "p_title": title, "p_body": body, "p_sensitive": sensitive, "p_consented_at": consented_at})

    async def add_journal_version(self, user_id: str, entry_id: str, body: str, sensitive: bool, consented_at: str | None):
        return await self.rpc("add_journal_version", {"p_user_id": user_id, "p_entry_id": entry_id, "p_body": body, "p_sensitive": sensitive, "p_consented_at": consented_at})

    async def select_journal_version(self, user_id: str, entry_id: str, version_no: int):
        return await self.rpc("select_journal_version", {"p_user_id": user_id, "p_entry_id": entry_id, "p_version_no": version_no})

    async def delete_journal(self, user_id: str, entry_id: str):
        return await self.request("DELETE", "journal_entries", params={"id": f"eq.{entry_id}", "user_id": f"eq.{user_id}"})

    async def delete_all_journal(self, user_id: str):
        """Delete only the authenticated user's journal entries; versions cascade via FK."""
        return await self.request("DELETE", "journal_entries", params={"user_id": f"eq.{user_id}"})

    async def get_preferences(self, user_id: str):
        rows = await self.request("GET", "preferences", params={"user_id": f"eq.{user_id}", "select": "*"})
        if rows: return rows[0]
        created = await self.request("POST", "preferences", payload={"user_id": user_id})
        return created[0] if created else {"user_id": user_id, "auto_save_non_sensitive": False, "quiet_hours": {}, "language": "auto"}

    async def update_preferences(self, user_id: str, values: dict):
        existing = await self.request("GET", "preferences", params={"user_id": f"eq.{user_id}", "select": "user_id"})
        if existing:
            rows = await self.request("PATCH", "preferences", params={"user_id": f"eq.{user_id}"}, payload=values)
            return rows[0] if rows else await self.get_preferences(user_id)
        rows = await self.request("POST", "preferences", payload={"user_id": user_id, **values})
        return rows[0] if rows else await self.get_preferences(user_id)

    async def rating_summary(self, user_id: str) -> dict:
        """Media y número de valoraciones de todos, más mi voto (sin exponer votantes)."""
        rows = await self.request("GET", "ratings", params={"select": "shields", "limit": "10000"})
        mine = await self.request("GET", "ratings", params={"user_id": f"eq.{user_id}", "select": "shields"})
        count = len(rows)
        average = round(sum(row["shields"] for row in rows) / count, 1) if count else None
        return {"average": average, "count": count,
                "my_shields": mine[0]["shields"] if mine else None}

    async def set_rating(self, user_id: str, shields: int) -> dict:
        """Un voto por usuario registrado; votar de nuevo lo cambia (upsert por user_id)."""
        await self.request(
            "POST", "ratings", params={"on_conflict": "user_id"},
            payload={"user_id": user_id, "shields": shields},
            prefer="resolution=merge-duplicates,return=representation")
        return await self.rating_summary(user_id)
