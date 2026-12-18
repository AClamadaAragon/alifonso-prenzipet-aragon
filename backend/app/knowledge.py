"""Fuentes verificadas de historia y cultura de Aragón.

Jose decidió el 2026-12-18 darle a Alifonso fuentes verificadas para
que no invente: el modelo gratuito inventaba historia (Chaca como
provincia, un Teatro Romano en Uesca). La base vive en
data/conocimiento.json: la Biblioteca istorica de «TÚ Aragonés»
(material verificado de Jose) más hechos históricos documentados
curados, distinguiendo historia, debate y leyenda.

Ante una pregunta de historia, el backend recupera las entradas
relevantes y se las pasa al modelo como única fuente permitida.
"""
import json
import re
import unicodedata
from pathlib import Path

_DATA = json.loads(
    (Path(__file__).parent / "data" / "conocimiento.json").read_text(encoding="utf-8")
)
ENTRADAS: list[dict] = _DATA["entradas"]
RESPUESTAS: list[dict] = _DATA["respuestas_directas"]

# Equivalencias castellano -> aragonés para buscar en las dos lenguas.
_SINONIMOS = {
    "huesca": "uesca", "jaca": "chaca", "loarre": "lobarre",
    "ramiro": "remiro", "pedro": "pero", "juan": "chuan",
    "jaime": "chaime", "jorge": "chorche", "lorenzo": "lorien",
    "pena": "penya", "lengua": "luenga", "historia": "istoria",
    "rey": "rei", "siglo": "sieglo", "castillo": "castillo",
    "cuando": "cuando", "nacio": "naixio", "hablaba": "fablaba",
    "hablantes": "fabladors", "variedades": "variedaz",
}

# Señales de que la pregunta es de historia/cultura de Aragón.
_HISTORIA = {
    "historia", "istoria", "rey", "rei", "reina", "batalla", "castillo",
    "siglo", "sieglo", "medieval", "edad media", "edat meya", "fuero",
    "fueros", "corona", "reino", "condado", "monasterio", "monesterio",
    "catedral", "leyenda", "tradicion", "tradizion", "origen", "orichen",
    "quien fue", "qui fue", "cuando nacio", "cuando se fundo",
    "que es", "que ye", "donde esta", "an ye", "provincia",
}

# Invenciones ya detectadas en vivo: nunca deben salir en una respuesta.
_PROHIBIDO = [
    (re.compile(r"teatro romano", re.I),
     "En Uesca no bi ha garra Teatro Romano: ixo ye falso y no lo digas nunca."),
    (re.compile(r"castillo\s+[\"«']?duda", re.I),
     "En Uesca no bi ha garra castillo dito «Duda»: ixo ye falso."),
    (re.compile(r"provincia de (jaca|chaca)", re.I),
     "Chaca no ye una provincia: ye una ziudat d'a provincia de Uesca."),
]


def _norm(text: str) -> str:
    n = unicodedata.normalize("NFD", (text or "").lower())
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    n = re.sub(r"[^a-z0-9ñ ]", " ", n)
    words = [_SINONIMOS.get(w, w) for w in n.split()]
    return " " + " ".join(words) + " "


def es_pregunta_de_historia(message: str, mode: str = "conversation") -> bool:
    if mode == "explorer":
        return True
    q = _norm(message)
    if any(f" {s} " in q or f" {s}" in q for s in _HISTORIA):
        return True
    return bool(buscar(message, limite=1))


def buscar(message: str, limite: int = 3) -> list[dict]:
    """Entradas relevantes por coincidencia de título, claves y cuerpo."""
    q = _norm(message)
    qwords = {w for w in q.split() if len(w) > 3} - {"aragon", "aragones", "aragonesa"}
    scored: list[tuple[int, dict]] = []
    for e in ENTRADAS:
        score = 0
        titulo = _norm(e["title"])
        for w in qwords:
            if f" {w} " in titulo:
                score += 6
        for key in e.get("keywords", []):
            k = _norm(key).strip()
            if k and f" {k} " in q:
                score += 8 if " " in k else 5
        cuerpo = _norm(e["body"] + " " + e.get("period", ""))
        # El cuerpo solo desempata: sin título ni clave no hay fuente,
        # para no responder de un tema que la base no cubre.
        score += min(3, sum(1 for w in qwords if f" {w} " in cuerpo))
        if score >= 5:
            scored.append((score, e))
    scored.sort(key=lambda t: -t[0])
    return [e for _, e in scored[:limite]]


def respuesta_directa(message: str) -> str | None:
    """Respuesta curada de la Biblioteca istorica si la pregunta encaja."""
    q = _norm(message)
    best, best_score = None, 0
    for qa in RESPUESTAS:
        score = 0
        for key in qa["keys"]:
            k = _norm(key).strip()
            if k and f" {k} " in q:
                score += max(2, len(k))
        if score > best_score:
            best, best_score = qa, score
    return best["text"] if best and best_score >= 4 else None


def bloque_fuentes(message: str, mode: str = "conversation") -> str:
    """Bloque de instrucciones con las fuentes, o '' si no es historia."""
    if not es_pregunta_de_historia(message, mode):
        return ""
    entradas = buscar(message)
    directa = respuesta_directa(message)
    if not entradas and not directa:
        return (
            "\n\nFUENTES VERIFICADAS: no consta nada sobre esto en tu base "
            "verificada de historia de Aragón. Di con sencillez que no lo "
            "sabes o que no te consta, y ofrece preguntar por otro tema de "
            "Aragón. NO inventes ningún dato histórico, fecha, lugar ni "
            "personaje."
        )
    partes = [
        "\n\nFUENTES VERIFICADAS DE HISTORIA DE ARAGÓN (única fuente permitida):",
        "Responde SOLO con los datos de las fuentes de abajo. No añadas "
        "ningún dato, fecha, lugar, personaje ni detalle que no esté en "
        "ellas, aunque creas recordarlo. Si la pregunta pide algo que las "
        "fuentes no dicen, di que no te consta. Distingue historia "
        "documentada, debate y leyenda tal como lo marcan las fuentes. "
        "Al final, cita la fuente en una frase breve (por ejemplo: «Seguntes "
        "a Biblioteca istorica de TÚ Aragonés» o «Seguntes as fuents "
        "istoricas documentadas»).",
    ]
    if directa:
        partes.append(f"\n[Respuesta curada de la Biblioteca istorica]\n{directa}")
    for e in entradas:
        partes.append(
            f"\n[{e['title']} · {e.get('period', '')} · {e['source']}]\n"
            f"{e['body']}\nSeguridat: {e['certainty']}"
        )
    return "\n".join(partes)[:9000]


def corregir_invenciones(answer: str) -> str:
    """Si el modelo cuela una invención conocida, se sustituye la frase."""
    if not answer:
        return answer
    for patron, correccion in _PROHIBIDO:
        if patron.search(answer):
            frases = re.split(r"(?<=[.!?])\s+", answer)
            frases = [correccion if patron.search(f) else f for f in frases]
            answer = " ".join(frases)
    return answer


# --- Búsqueda web de reserva (Jose, 2026-12-18) ---
# Si la base propia no cubre la pregunta, Alifonso busca en la web en
# fuentes fiables antes de decir «no lo sé». Mecanismo verificado en
# vivo: API pública de Wikipedia en castellano y en aragonés, gratuita
# y sin clave (búsqueda + extracto introductorio).
import httpx

_WIKIS = ("es", "an")
_STOP = {
    "que", "qué", "quien", "quién", "cuando", "cuándo", "donde", "dónde",
    "como", "cómo", "cual", "cuál", "fue", "era", "es", "ye", "son",
    "del", "de", "la", "el", "los", "las", "una", "uno", "unos", "unas",
    "en", "y", "o", "a", "con", "por", "para", "ta", "dime", "cuentame",
    "cuéntame", "hablame", "háblame", "sobre", "aragon", "aragón",
}


def _terminos(message: str) -> list[str]:
    words = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ']+", message)
    return [w for w in words if w.lower() not in _STOP and len(w) > 2]


async def _wikipedia(lang: str, query: str, client: httpx.AsyncClient) -> list[dict]:
    base = f"https://{lang}.wikipedia.org/w/api.php"
    r = await client.get(base, params={
        "action": "query", "list": "search", "srsearch": query,
        "format": "json", "srlimit": 3,
    })
    r.raise_for_status()
    hits = r.json().get("query", {}).get("search", [])
    out = []
    for hit in hits[:2]:
        title = hit["title"]
        r2 = await client.get(base, params={
            "action": "query", "prop": "extracts", "explaintext": 1,
            "exintro": 1, "titles": title, "format": "json",
        })
        r2.raise_for_status()
        pages = r2.json().get("query", {}).get("pages", {})
        extract = next(iter(pages.values()), {}).get("extract", "").strip()
        if len(extract) > 120:
            out.append({
                "title": title,
                "extract": extract[:1800],
                "url": f"https://{lang}.wikipedia.org/wiki/" + title.replace(" ", "_"),
                "lang": lang,
            })
    return out


async def buscar_web(message: str) -> list[dict]:
    """Resultados fiables de Wikipedia (es/an) o [] si no hay nada sólido."""
    terminos = _terminos(message)
    if not terminos:
        return []
    query = " ".join(terminos)
    claves = {_norm(t).strip() for t in terminos if len(t) > 3}
    resultados: list[dict] = []
    try:
        async with httpx.AsyncClient(
            timeout=10.0, headers={"User-Agent": "Alifonso-prenzipet/1.0"}
        ) as client:
            for lang in _WIKIS:
                for res in await _wikipedia(lang, query, client):
                    texto = _norm(res["title"] + " " + res["extract"][:400])
                    # Relevancia: algún término clave debe aparecer de verdad.
                    if any(f" {c} " in texto or c in _norm(res["title"]) for c in claves):
                        resultados.append(res)
                if resultados:
                    break
    except Exception:
        return []
    return resultados[:3]


async def bloque_fuentes_completo(message: str, mode: str = "conversation") -> str:
    """Fuentes propias; si no cubren, búsqueda web; si tampoco, no lo sé."""
    bloque = bloque_fuentes(message, mode)
    if not bloque or "no consta nada" not in bloque:
        return bloque
    resultados = await buscar_web(message)
    if not resultados:
        return (
            "\n\nFUENTES: ni tu base verificada ni la búsqueda web en "
            "fuentes fiables dan una respuesta sólida a esto. Di con "
            "sencillez que no lo sabes, sin inventar ningún dato, y ofrece "
            "preguntar por otro tema de Aragón."
        )
    partes = [
        "\n\nFUENTES DE LA WEB (tu base propia no cubría esto; se ha buscado "
        "en Wikipedia, fuente fiable):",
        "Responde SOLO con los datos de los extractos de abajo, contrastando "
        "lo que coincida entre ellos. No añadas datos que no estén en los "
        "extractos. Distingue historia documentada y leyenda si los "
        "extractos lo marcan. Al final cita la fuente con su enlace, en una "
        "frase breve, copiando el enlace tal cual, sin cambiar ni una letra.",
    ]
    for r in resultados:
        partes.append(f"\n[{r['title']} · Wikipedia ({r['lang']}) · {r['url']}]\n{r['extract']}")
    return "\n".join(partes)[:9000]
