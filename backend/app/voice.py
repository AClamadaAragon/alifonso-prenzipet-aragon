"""Voz neural gratuita de Alifonso (Microsoft Edge TTS, sin clave ni tarjeta).

La TTS del dispositivo sonaba robótica y sin alma (Jose, 2026-12-18).
Aquí se sintetiza con una voz neural joven y alegre (es-ES-AlvaroNeural,
tono ligeramente subido para acercarla a un chico de 13-14 años) y
prosodia conversacional: frases cortas, ritmo que varía según la frase
y pausas de respiración. Si el servicio externo falla, el cliente cae
a la mejor voz del dispositivo.
"""
from __future__ import annotations

import hashlib
import re

VOICE = "es-ES-AlvaroNeural"
_cache: dict[str, bytes] = {}
_CACHE_MAX = 64

# Pronunciación aragonesa para la voz española.
_ARAGONES_VOZ = [
    (r"\bimachens\b", "imáchens"),
    (r"\bimachen\b", "imáchen"),
    (r"\buei\b", "güei"),
    (r"\bUesca\b", "Güesca"),
    (r"\buesca\b", "güesca"),
]


def preparar_texto(texto: str, idioma: str) -> str:
    t = re.sub(r"[*_#>`]", "", texto)
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if idioma == "an":
        for patron, reemplazo in _ARAGONES_VOZ:
            t = re.sub(patron, reemplazo, t, flags=re.IGNORECASE)
    return t[:1200]


def prosodia(frase: str) -> tuple[str, str]:
    """(rate, pitch) con alma: pregunta sube, exclamación anima,
    frase larga respira más despacio. Nada de lectura plana."""
    f = frase.strip()
    if f.endswith("?"):
        return "-2%", "+16Hz"
    if f.endswith("!"):
        return "+3%", "+18Hz"
    if len(f) > 140:
        return "-8%", "+10Hz"
    if len(f) < 40:
        return "+1%", "+14Hz"
    return "-4%", "+12Hz"


async def sintetizar(texto: str, idioma: str = "es") -> bytes:
    """MP3 de una frase. Lanza excepción si el servicio no responde."""
    import edge_tts  # dependencia ligera, sin clave

    frase = preparar_texto(texto, idioma)
    if not frase:
        raise ValueError("texto vacío")
    clave = hashlib.sha256(f"{idioma}|{frase}".encode()).hexdigest()
    if clave in _cache:
        return _cache[clave]
    rate, pitch = prosodia(frase)
    comunicador = edge_tts.Communicate(
        frase, voice=VOICE, rate=rate, pitch=pitch, volume="+6%"
    )
    audio = bytearray()
    async for trozo in comunicador.stream():
        if trozo["type"] == "audio":
            audio.extend(trozo["data"])
    if len(audio) < 1000:
        raise RuntimeError("TTS sin audio")
    if len(_cache) >= _CACHE_MAX:
        _cache.pop(next(iter(_cache)))
    _cache[clave] = bytes(audio)
    return bytes(audio)
