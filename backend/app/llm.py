"""Proveedor de IA: OpenAI si hay clave; si no, gratuito sin clave.

Jose decidió empezar gratis sin tarjeta (2026-12-18). La cadena es la misma
que usa el Achén de «TÚ Aragonés», verificada en vivo ese día:
api.free.ai (modelos auto y qwen3-8b, compatible con la API de OpenAI,
sin clave) y pollinations como reserva. Si algún día hay OPENAI_API_KEY,
OpenAI pasa a ser el primer proveedor sin tocar código.
"""
import urllib.parse

import httpx
from openai import AsyncOpenAI

from .aragones import ARAGONES_ESTRICTO, corregir_aragones
from .config import get_settings

FREE_BASE_URL = "https://api.free.ai/v1"
# Orden probado en vivo 2026-12-18: qwen3-8b escribió el aragonés más
# limpio; auto y auto-chat son alias del mismo motor y sirven de reserva
# (cada alias tiene su propio límite diario gratuito). deepseek-r1 se
# descartó: devuelve vacío porque gasta los tokens pensando.
FREE_MODELS = ("qwen3-8b", "auto", "auto-chat")


def _valid(text: str | None) -> bool:
    if not text:
        return False
    t = text.strip()
    if len(t) < 2 or t.startswith("{"):
        return False
    low = t.lower()
    return not any(s in low for s in ("invalid model", "free limit", "api key", '"error"'))


def _providers() -> list[tuple[AsyncOpenAI, str]]:
    settings = get_settings()
    providers: list[tuple[AsyncOpenAI, str]] = []
    if settings.openai_api_key:
        providers.append((AsyncOpenAI(api_key=settings.openai_api_key), settings.openai_model))
    for model in FREE_MODELS:
        providers.append((
            AsyncOpenAI(api_key="free", base_url=FREE_BASE_URL, timeout=60.0, max_retries=0),
            model,
        ))
    return providers


async def _pollinations(instructions: str, messages: list[dict]) -> str | None:
    """Reserva final sin herramientas: texto plano de pollinations."""
    prompt = "\n".join(f"{m['role']}: {m['content']}" for m in messages if m.get("content"))
    url = "https://text.pollinations.ai/" + urllib.parse.quote(prompt) + "?system=" + urllib.parse.quote(instructions)
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.get(url, headers={"User-Agent": "Alifonso/1.0"})
        if response.status_code == 200 and _valid(response.text):
            return response.text.strip()
    except Exception:
        pass
    return None


async def _complete_once(instructions: str, messages: list[dict], tools: list[dict] | None = None,
                         max_tokens: int = 1200) -> tuple[str, list]:
    """Una pasada por la cadena de proveedores hasta que uno responda."""
    chat_messages = [{"role": "system", "content": instructions}] + messages
    last_error: Exception | None = None
    for client, model in _providers():
        for _ in range(2):
            try:
                kwargs: dict = {"model": model, "messages": chat_messages, "max_tokens": max_tokens,
                                "temperature": 0.3}
                if tools:
                    kwargs["tools"] = tools
                    kwargs["tool_choice"] = "auto"
                response = await client.chat.completions.create(**kwargs)
                message = response.choices[0].message
                calls = list(message.tool_calls or [])
                if calls:
                    return (message.content or "").strip(), calls
                if _valid(message.content):
                    return message.content.strip(), []
            except Exception as exc:  # proveedor caído: siguiente intento/proveedor
                last_error = exc
    text = await _pollinations(instructions, messages)
    if text:
        return text, []
    raise RuntimeError("Ningún proveedor de IA respondió.") from last_error


async def _revisar_aragones(borrador: str) -> str:
    """Segunda pasada: el modelo reescribe su borrador en aragonés correcto.

    El modelo gratuito mezcla castellano en la primera pasada; obligarlo a
    revisar su propio texto con las reglas estrictas delante sube mucho la
    calidad (Jose, 2026-12-18). Si la revisión falla o se acorta demasiado,
    se conserva el borrador ya pasado por el filtro de calcos.
    """
    instrucciones = (
        "Eres un corrector experto de aragonés del Alto Aragón. Reescribe el "
        "texto del usuario en aragonés correcto y completo, con el mismo "
        "significado y la misma longitud aproximada, sin añadir ni quitar "
        "ideas. Devuelve SOLO el texto corregido, sin explicaciones ni "
        "comillas.\n\n" + ARAGONES_ESTRICTO
    )
    try:
        revisado, _ = await _complete_once(
            instrucciones, [{"role": "user", "content": borrador}], max_tokens=1400
        )
    except Exception:
        return corregir_aragones(borrador)
    revisado = corregir_aragones(revisado.strip())
    if revisado and len(revisado) >= 0.5 * len(borrador):
        return revisado
    return corregir_aragones(borrador)


async def complete(instructions: str, messages: list[dict], tools: list[dict] | None = None,
                   max_tokens: int = 1200, revisar_aragones: bool = False) -> tuple[str, list]:
    """Devuelve (texto, tool_calls).

    Si revisar_aragones, el texto final pasa por el filtro de calcos y por
    una pasada de corrección del modelo antes de mostrarse/guardarse.
    """
    texto, calls = await _complete_once(instructions, messages, tools, max_tokens)
    if revisar_aragones and texto and not calls:
        texto = await _revisar_aragones(texto)
    return texto, calls
