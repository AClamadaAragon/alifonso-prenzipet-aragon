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
