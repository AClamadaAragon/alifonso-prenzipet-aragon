"""Fuentes verificadas: recuperación, negaciones e invenciones."""
from app.knowledge import (
    ENTRADAS,
    bloque_fuentes,
    buscar,
    corregir_invenciones,
    es_pregunta_de_historia,
    respuesta_directa,
)


def test_base_con_entradas_y_certeza():
    assert len(ENTRADAS) >= 40
    assert all(e["body"] and e["certainty"] and e["source"] for e in ENTRADAS)


def test_chaca_no_es_provincia():
    titulos = [e["title"] for e in buscar("¿Jaca es una provincia?")]
    assert any("Chaca" in t for t in titulos)
    bloque = bloque_fuentes("¿Jaca es una provincia?", "explorer")
    assert "NO ye una provincia" in bloque


def test_uesca_sin_teatro_romano_ni_castillo_duda():
    bloque = bloque_fuentes("Háblame del Teatro Romano de Huesca", "explorer")
    assert "NO bi ha garra Teatro Romano" in bloque
    assert "Duda" in bloque


def test_petronila_y_alcoraz_se_recuperan():
    assert any("Petronila" in e["title"] for e in buscar("¿Quién fue Petronila?"))
    assert any("Alcoraz" in e["title"] for e in buscar("¿Qué pasó en Alcoraz?"))


def test_sin_fuente_pide_no_inventar():
    bloque = bloque_fuentes("¿Qué rey de Aragón vivió en Marte?", "explorer")
    assert "no consta" in bloque.lower()
    assert "NO inventes" in bloque


def test_conversacion_normal_no_lleva_fuentes():
    assert bloque_fuentes("Ola, ¿qué tal estás uei?", "conversation") == ""
    assert not es_pregunta_de_historia("Ola, ¿qué tal estás uei?", "conversation")


def test_respuesta_directa_biblioteca():
    assert respuesta_directa("¿Qué son las Glosas Emilianenses?")


def test_corregir_invenciones():
    salida = corregir_invenciones(
        "Uesca tiene un Teatro Romano precioso. También hay una catedral."
    )
    assert "Teatro Romano precioso" not in salida
    assert "catedral" in salida
    salida = corregir_invenciones("Jaca es la provincia de Jaca, muy bonita.")
    assert "provincia de Jaca" not in salida


def test_busqueda_web_como_reserva(monkeypatch):
    """Sin fuente propia se busca en la web; sin web, se dice no lo sé."""
    import asyncio

    import app.knowledge as k

    async def fake_web(message):
        return [{"title": "Castillo de Montearagón", "extract": "x" * 200,
                 "url": "https://es.wikipedia.org/wiki/Castillo_de_Montearagón",
                 "lang": "es"}]

    monkeypatch.setattr(k, "buscar_web", fake_web)
    bloque = asyncio.run(k.bloque_fuentes_completo(
        "¿Qué es el Monasterio de Montearagón?", "explorer"))
    assert "FUENTES DE LA WEB" in bloque
    assert "es.wikipedia.org" in bloque

    async def sin_web(message):
        return []

    monkeypatch.setattr(k, "buscar_web", sin_web)
    bloque = asyncio.run(k.bloque_fuentes_completo(
        "¿Qué rey de Aragón vivió en Marte?", "explorer"))
    assert "no lo sabes" in bloque
