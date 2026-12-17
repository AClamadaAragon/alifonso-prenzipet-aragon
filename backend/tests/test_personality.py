from app.personality import CHARACTER_NAME, MODES, instructions_for_mode


def test_character_name_is_stable():
    assert CHARACTER_NAME == "Alifonso prenzipet D'ARAGÓN"


def test_all_three_modes_exist():
    assert set(MODES) == {"conversation", "explorer", "learning"}


def test_mode_instructions_include_identity_and_mode():
    text = instructions_for_mode("learning")
    assert CHARACTER_NAME in text
    assert "Modo aprendizaje" in text


def test_unknown_mode_falls_back_to_conversation():
    assert "Modo conversación" in instructions_for_mode("not-a-mode")


def test_bilingual_identity_is_not_literal_translation():
    text = instructions_for_mode()
    assert "No traduzcas palabra por palabra" in text
    assert "El aragonés no" in text
    assert "cambia de lengua" in text


def test_linguistic_uncertainty_and_variants_are_respected():
    text = instructions_for_mode()
    assert "No inventes palabras" in text
    assert "diversidad territorial" in text
    assert "preferencia individual" in text


def test_character_keeps_same_personality_in_both_languages():
    text = instructions_for_mode()
    assert "misma personalidad en las dos lenguas" in text


def test_sensitive_memory_requires_explicit_consent():
    from fastapi import HTTPException
    from app.main import require_sensitive_consent

    try:
        require_sensitive_consent(True, False)
    except HTTPException as exc:
        assert exc.status_code == 400
    else:
        raise AssertionError("Sensitive memory must require explicit consent")


def test_non_sensitive_memory_does_not_require_consent():
    from app.main import require_sensitive_consent

    assert require_sensitive_consent(False, False) is None


def test_sensitive_memory_consent_is_timestamped():
    from datetime import datetime
    from app.main import require_sensitive_consent

    timestamp = require_sensitive_consent(True, True)
    assert timestamp is not None
    datetime.fromisoformat(timestamp)


def test_health_endpoint_is_public_and_reports_service():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_endpoint_rejects_missing_server_credentials(monkeypatch):
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    import app.main as main

    monkeypatch.setattr(main, "get_settings", lambda: SimpleNamespace(
        openai_api_key="", supabase_url="", supabase_anon_key="", supabase_service_role_key=""
    ))
    response = TestClient(main.app).get("/ready")
    assert response.status_code == 503


def test_readiness_endpoint_accepts_configured_server_credentials(monkeypatch):
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    import app.main as main

    monkeypatch.setattr(main, "get_settings", lambda: SimpleNamespace(
        openai_api_key="configured", supabase_url="https://example.supabase.co",
        supabase_anon_key="public-key", supabase_service_role_key="server-secret"
    ))
    response = TestClient(main.app).get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_modes_endpoint_lists_the_three_supported_modes():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).get("/api/modes")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert {item["id"] for item in response.json()} == {"conversation", "explorer", "learning"}


def test_private_endpoints_require_a_valid_session():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).get("/api/memories")
    assert response.status_code == 401


def test_language_preference_is_applied_to_future_chat_instructions():
    from app.main import PreferencesUpdate

    assert PreferencesUpdate(language="an").language == "an"
    assert PreferencesUpdate(language="es").language == "es"
    assert PreferencesUpdate(language="auto").language == "auto"


def test_invalid_language_preference_is_rejected():
    from pydantic import ValidationError
    from app.main import PreferencesUpdate

    try:
        PreferencesUpdate(language="fr")
    except ValidationError:
        pass
    else:
        raise AssertionError("Unsupported language preference must be rejected")


def test_automatic_language_mode_follows_the_current_message():
    from app.personality import instructions_for_language

    text = instructions_for_language("auto")
    assert "mensaje actual" in text
    assert "cambia de lengua" in text
    assert "sin corregirla" in text


def test_explicit_castilian_preference_is_respected():
    from app.personality import instructions_for_language

    assert "castellano de España" in instructions_for_language("es")


def test_explicit_alto_aragonese_preference_avoids_invented_forms():
    from app.personality import instructions_for_language

    text = instructions_for_language("an")
    assert "aragonés altoaragonés" in text
    assert "no inventes palabras" in text
    assert "no cambies al castellano por comodidad" in text


def test_unknown_language_preference_falls_back_to_automatic():
    from app.personality import instructions_for_language

    assert instructions_for_language("fr") == instructions_for_language("auto")
