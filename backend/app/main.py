"""Authenticated conversational API for Alifonso."""
from fastapi import Depends, FastAPI, HTTPException
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from .auth import AuthenticatedUser, current_user
from .config import get_settings
from .personality import CHARACTER_NAME, MODES, instructions_for_mode
from .storage import Store

app = FastAPI(title=CHARACTER_NAME, description="API conversacional inicial de Alifonso.", version="0.2.0")


class ModeInfo(BaseModel):
    id: str
    description: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    conversation_id: str | None = None
    mode: str = Field(default="conversation", pattern="^(conversation|explorer|learning)$")


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    mode: str


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    return {"name": CHARACTER_NAME, "status": "backend-initial", "message": "API disponible. Consulta /health y /docs."}


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "alifonso-backend"}


@app.get("/api/modes", response_model=list[ModeInfo], tags=["assistant"])
async def get_modes() -> list[ModeInfo]:
    return [ModeInfo(id=key, description=value) for key, value in MODES.items()]


@app.post("/api/chat", response_model=ChatResponse, tags=["assistant"])
async def chat(body: ChatRequest, user: AuthenticatedUser = Depends(current_user)) -> ChatResponse:
    settings = get_settings()
    if not settings.openai_api_key:
        raise HTTPException(status_code=503, detail="El motor de IA aún no está configurado.")

    store = Store()
    if body.conversation_id:
        conversation = await store.get_conversation(user.id, body.conversation_id)
        conversation_id = conversation["id"]
    else:
        conversation = await store.create_conversation(user.id, body.message)
        conversation_id = conversation["id"]

    await store.add_message(user.id, conversation_id, "user", body.message)
    rows = await store.list_messages(user.id, conversation_id, settings.max_history_messages)
    rows.reverse()

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    try:
        result = await client.responses.create(
            model=settings.openai_model,
            instructions=instructions_for_mode(body.mode),
            input=[{"role": row["role"], "content": row["content"]} for row in rows],
        )
        reply = (result.output_text or "").strip()
        if not reply:
            raise HTTPException(status_code=502, detail="El motor de IA no devolvió una respuesta.")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail="No se pudo generar la respuesta. Inténtalo de nuevo.") from exc

    await store.add_message(user.id, conversation_id, "assistant", reply)
    return ChatResponse(conversation_id=conversation_id, reply=reply, mode=body.mode)
