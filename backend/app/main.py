"""Authenticated API and mobile PWA for Alifonso."""
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import AuthenticatedUser, current_user
from .config import get_settings
from .personality import CHARACTER_NAME, MODES, instructions_for_mode, instructions_for_language
from .storage import Store
from .agent import run_agent
from .aragones import corregir_aragones, parece_aragones, respuesta_en_aragones
from .knowledge import bloque_fuentes_completo, corregir_invenciones
from .llm import complete
from .voice import sintetizar

app = FastAPI(title=CHARACTER_NAME, description="Asistente virtual Alifonso.", version="0.5.0")
STATIC_DIR = Path(__file__).parent / "static"


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


class ModeInfo(BaseModel):
    id: str
    description: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    conversation_id: UUID | None = None
    mode: str = Field(default="conversation", pattern="^(conversation|explorer|learning)$")
    # Idioma detectado por la voz en el cliente: es, an o auto.
    language: str = Field(default="auto", pattern="^(auto|es|an)$")


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    mode: str
    agent_actions: list[str] = []
    language: str = "es"


class MemoryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=8000)
    sensitive: bool = False
    consent: bool = False


class MemoryVersion(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    sensitive: bool = False
    consent: bool = False


class VersionChoice(BaseModel):
    version_no: int = Field(ge=1)


class JournalCreate(BaseModel):
    category: str = Field(pattern="^(personal_chronicle|projects|learning|discoveries|special_moments)$")
    title: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1, max_length=12000)
    sensitive: bool = False
    consent: bool = False


class JournalVersion(BaseModel):
    body: str = Field(min_length=1, max_length=12000)
    sensitive: bool = False
    consent: bool = False


class RatingUpdate(BaseModel):
    shields: int = Field(ge=1, le=5)


class PreferencesUpdate(BaseModel):
    auto_save_non_sensitive: bool | None = None
    quiet_hours: dict | None = None
    language: str | None = Field(default=None, pattern="^(auto|es|an)$")


def require_sensitive_consent(sensitive: bool, consent: bool) -> str | None:
    if sensitive and not consent:
        raise HTTPException(status_code=400, detail="Hace falta tu consentimiento expreso para guardar este dato delicado.")
    return datetime.now(timezone.utc).isoformat() if sensitive else None


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/sw.js", include_in_schema=False)
async def service_worker():
    """Servido desde la raíz para que su alcance controle / (instalable en Android)."""
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript",
                        headers={"Service-Worker-Allowed": "/"})


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "alifonso-backend"}


@app.get("/ready", tags=["system"])
async def readiness() -> dict[str, str]:
    """Render readiness check: do not report ready until required secrets exist."""
    settings = get_settings()
    required = (
        settings.supabase_url,
        settings.supabase_anon_key,
        settings.supabase_service_role_key,
    )
    if not all(required):
        raise HTTPException(status_code=503, detail="El servicio aún no tiene todas sus credenciales configuradas.")
    return {"status": "ready", "service": "alifonso-backend"}


@app.get("/api/config", tags=["system"])
async def public_config() -> dict[str, str]:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(status_code=503, detail="La aplicación aún no está configurada.")
    return {"supabase_url": settings.supabase_url, "supabase_anon_key": settings.supabase_anon_key}


class TtsRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1200)
    language: str = Field(default="es", pattern="^(es|an)$")


@app.post("/api/tts", tags=["assistant"])
async def tts(body: TtsRequest, user: AuthenticatedUser = Depends(current_user)):
    """Voz neural con alma; si falla, el cliente usa la del dispositivo."""
    try:
        audio = await sintetizar(body.text, body.language)
    except Exception:
        raise HTTPException(status_code=502, detail="Voz no disponible ahora.")
    return Response(content=audio, media_type="audio/mpeg")


@app.get("/api/modes", response_model=list[ModeInfo], tags=["assistant"])
async def get_modes():
    return [ModeInfo(id=key, description=value) for key, value in MODES.items()]


@app.post("/api/chat", response_model=ChatResponse, tags=["assistant"])
async def chat(body: ChatRequest, user: AuthenticatedUser = Depends(current_user)):
    settings = get_settings()
    settings = get_settings()
    store = Store()
    if body.conversation_id:
        conversation = await store.get_conversation(user.id, str(body.conversation_id))
        conversation_id = conversation["id"]
    else:
        conversation = await store.create_conversation(user.id, body.message)
        conversation_id = conversation["id"]
    await store.add_message(user.id, conversation_id, "user", body.message)
    rows = await store.list_messages(user.id, conversation_id, settings.max_history_messages)
    rows.reverse()
    # Only non-sensitive, current memories are automatically supplied as context.
    memories = await store.list_memories(user.id)
    memory_lines = [f"{m['title']}: {m['current']['content']}" for m in memories if m.get("current") and not m["current"].get("is_sensitive")]
    memory_context = "\n".join(memory_lines)[:6000]
    instructions = instructions_for_mode(body.mode)
    preferences = await store.get_preferences(user.id)
    language = body.language if body.language != "auto" else preferences.get("language", "auto")
    instructions += "\n\n" + instructions_for_language(language)
    if memory_context:
        instructions += "\n\nContexto de recuerdos no delicados guardados por la persona (úsalos con discreción y nunca los presentes como infalibles):\n" + memory_context
    instructions += await bloque_fuentes_completo(body.message, body.mode)
    try:
        reply, _ = await complete(
            instructions,
            [{"role": row["role"], "content": row["content"]} for row in rows],
            max_tokens=700,
            revisar_aragones=respuesta_en_aragones(language, body.message, ""),
        )
        if respuesta_en_aragones(language, body.message, reply):
            reply = corregir_aragones(reply)
        reply = corregir_invenciones(reply)
        if not reply:
            raise HTTPException(status_code=502, detail="El motor de IA no devolvió una respuesta.")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail="No se pudo generar la respuesta. Inténtalo de nuevo.") from exc
    await store.add_message(user.id, conversation_id, "assistant", reply)
    reply_language = "an" if respuesta_en_aragones(language, body.message, reply) else "es"
    return ChatResponse(conversation_id=conversation_id, reply=reply, mode=body.mode,
                        language=reply_language)


@app.post("/api/agent", response_model=ChatResponse, tags=["agent"])
async def agent_chat(body: ChatRequest, user: AuthenticatedUser = Depends(current_user)):
    """Alifonso's agent endpoint: conversation plus explicitly scoped personal-data tools."""
    settings = get_settings()
    store = Store()
    if body.conversation_id:
        conversation = await store.get_conversation(user.id, str(body.conversation_id))
        conversation_id = conversation["id"]
    else:
        conversation = await store.create_conversation(user.id, body.message)
        conversation_id = conversation["id"]
    await store.add_message(user.id, conversation_id, "user", body.message)
    rows = await store.list_messages(user.id, conversation_id, settings.max_history_messages)
    rows.reverse()
    # The current message is supplied separately to the agent to avoid duplication.
    history = rows[:-1] if rows and rows[-1]["role"] == "user" else rows
    preferences = await store.get_preferences(user.id)
    language = body.language if body.language != "auto" else preferences.get("language", "auto")
    try:
        reply = await run_agent(
            body.message, body.mode, language,
            history, user.id
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Alifonso no ha podido completar la tarea. Inténtalo de nuevo.") from exc
    if respuesta_en_aragones(language, body.message, reply):
        reply = corregir_aragones(reply)
    reply = corregir_invenciones(reply)
    await store.add_message(user.id, conversation_id, "assistant", reply)
    reply_language = "an" if respuesta_en_aragones(language, body.message, reply) else "es"
    return ChatResponse(conversation_id=conversation_id, reply=reply, mode=body.mode,
                        agent_actions=[], language=reply_language)


@app.get("/api/conversations", tags=["assistant"])
async def conversations(user: AuthenticatedUser = Depends(current_user)):
    return await Store().list_conversations(user.id)


@app.get("/api/conversations/{conversation_id}/messages", tags=["assistant"])
async def conversation_messages(conversation_id: UUID, user: AuthenticatedUser = Depends(current_user)):
    return await Store().get_messages_for_display(user.id, str(conversation_id))


@app.get("/api/memories", tags=["memory"])
async def memories(user: AuthenticatedUser = Depends(current_user)):
    return await Store().list_memories(user.id)


@app.delete("/api/memories", tags=["memory"])
async def delete_all_memories(user: AuthenticatedUser = Depends(current_user)):
    await Store().delete_all_memories(user.id)
    return {"deleted": True}


@app.post("/api/memories", tags=["memory"])
async def create_memory(body: MemoryCreate, user: AuthenticatedUser = Depends(current_user)):
    consented_at = require_sensitive_consent(body.sensitive, body.consent)
    result = await Store().create_memory(user.id, body.title.strip(), body.content.strip(), body.sensitive, consented_at)
    return {"id": result, "created": True}


@app.post("/api/memories/{memory_id}/versions", tags=["memory"])
async def add_memory_version(memory_id: UUID, body: MemoryVersion, user: AuthenticatedUser = Depends(current_user)):
    consented_at = require_sensitive_consent(body.sensitive, body.consent)
    version = await Store().add_memory_version(user.id, str(memory_id), body.content.strip(), body.sensitive, consented_at)
    return {"version_no": version}


@app.put("/api/memories/{memory_id}/current", tags=["memory"])
async def choose_memory_version(memory_id: UUID, body: VersionChoice, user: AuthenticatedUser = Depends(current_user)):
    ok = await Store().select_memory_version(user.id, str(memory_id), body.version_no)
    if not ok:
        raise HTTPException(status_code=404, detail="No existe ese recuerdo o esa versión.")
    return {"selected_version": body.version_no}


@app.delete("/api/memories/{memory_id}", tags=["memory"])
async def delete_memory(memory_id: UUID, user: AuthenticatedUser = Depends(current_user)):
    await Store().delete_memory(user.id, str(memory_id))
    return {"deleted": True}


@app.get("/api/journal", tags=["journal"])
async def journal(user: AuthenticatedUser = Depends(current_user)):
    return await Store().list_journal(user.id)


@app.delete("/api/journal", tags=["journal"])
async def delete_all_journal(user: AuthenticatedUser = Depends(current_user)):
    await Store().delete_all_journal(user.id)
    return {"deleted": True}


@app.post("/api/journal", tags=["journal"])
async def create_journal(body: JournalCreate, user: AuthenticatedUser = Depends(current_user)):
    consented_at = require_sensitive_consent(body.sensitive, body.consent)
    store = Store()
    result = await store.create_journal(user.id, body.category, body.title.strip(), body.body.strip(), body.sensitive, consented_at)
    return {"id": result, "created": True}


@app.post("/api/journal/{entry_id}/versions", tags=["journal"])
async def add_journal_version(entry_id: UUID, body: JournalVersion, user: AuthenticatedUser = Depends(current_user)):
    consented_at = require_sensitive_consent(body.sensitive, body.consent)
    store = Store()
    version = await store.add_journal_version(user.id, str(entry_id), body.body.strip(), body.sensitive, consented_at)
    return {"version_no": version}


@app.put("/api/journal/{entry_id}/current", tags=["journal"])
async def choose_journal_version(entry_id: UUID, body: VersionChoice, user: AuthenticatedUser = Depends(current_user)):
    ok = await Store().select_journal_version(user.id, str(entry_id), body.version_no)
    if not ok:
        raise HTTPException(status_code=404, detail="No existe esa entrada o esa versión.")
    return {"selected_version": body.version_no}


@app.delete("/api/journal/{entry_id}", tags=["journal"])
async def delete_journal_entry(entry_id: UUID, user: AuthenticatedUser = Depends(current_user)):
    await Store().delete_journal(user.id, str(entry_id))
    return {"deleted": True}


@app.get("/api/preferences", tags=["preferences"])
async def preferences(user: AuthenticatedUser = Depends(current_user)):
    return await Store().get_preferences(user.id)


@app.patch("/api/preferences", tags=["preferences"])
async def update_preferences(body: PreferencesUpdate, user: AuthenticatedUser = Depends(current_user)):
    values = body.model_dump(exclude_unset=True, exclude_none=True)
    if not values:
        return await Store().get_preferences(user.id)
    if values.get("auto_save_non_sensitive") is True:
        raise HTTPException(status_code=409, detail="El guardado automático aún no está disponible; los recuerdos se guardan manualmente.")
    return await Store().update_preferences(user.id, values)


@app.get("/api/rating", tags=["rating"])
async def rating(user: AuthenticatedUser = Depends(current_user)):
    """Media de escudos, número de valoraciones y mi voto."""
    return await Store().rating_summary(user.id)


@app.put("/api/rating", tags=["rating"])
async def set_rating(body: RatingUpdate, user: AuthenticatedUser = Depends(current_user)):
    """Vota de 1 a 5 escudos de Aragón; un voto por usuario, se puede cambiar."""
    return await Store().set_rating(user.id, body.shields)


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
