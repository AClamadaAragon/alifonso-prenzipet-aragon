"""El aragonés de Alifonso no puede ser flojo (Jose, 2026-12-18)."""
from app.aragones import corregir_aragones, parece_aragones, respuesta_en_aragones
from app.personality import instructions_for_language, instructions_for_mode


def test_prompt_lleva_reglas_estrictas():
    prompt = instructions_for_mode("conversation")
    for forma in ("bi ha", "bi habió", "aber-bi", "imachen", "achustes",
                  "grazias", "uei", "l'aragones", "s'ha feito", "-tz"):
        assert forma in prompt
    assert "SIEMPRE en aragonés" in instructions_for_language("an")


def test_filtro_corrige_calcos():
    sucio = ("Hola, gracias. Hoy hay mucha gente en la ciudad y también "
             "niños. La imagen es bonita y el diccionario es muy bueno. "
             "Después de la noche, vamos a la casa del pueblo.")
    limpio = corregir_aragones(sucio)
    for calco in ("Hola", "gracias", "Hoy", "hay", "gente", "ciudad",
                  "también", "niños", "imagen", "diccionario", "Después",
                  "noche", "vamos", "pueblo"):
        assert calco not in limpio, limpio
    for forma in ("Ola", "grazias", "Uei", "bi ha", "chen", "ziudat",
                  "tamién", "zagalons", "imachen", "dizionario", "ye",
                  "Dimpués", "nueix", "imos", "lugar"):
        assert forma in limpio, limpio


def test_filtro_no_duplica_bi():
    assert corregir_aragones("Bi hay chen.") == "Bi ha chen."


def test_deteccion_de_aragones():
    assert parece_aragones("Ola, ¿qué amenestes uei?")
    assert not parece_aragones("Hola, ¿qué necesitas hoy?")
    assert respuesta_en_aragones("an", "Hola", "")
    assert not respuesta_en_aragones("es", "Ola", "Ola")
    assert respuesta_en_aragones("auto", "Charra-me en aragonés", "")
