"""Voz con alma: prosodia variada y pronunciación aragonesa."""
from app.voice import preparar_texto, prosodia


def test_pronunciacion_aragonesa():
    t = preparar_texto("Uei bi ha una imachen de Uesca", "an")
    assert "güei" in t.lower()
    assert "imáchen" in t
    assert "Güesca" in t


def test_prosodia_no_plana():
    assert prosodia("¿Qué quieres que te cuente?") != prosodia("Claro que sí.")
    assert prosodia("¡Qué alegría verte!")[1] > prosodia("Claro que sí.")[1]
    larga = " ".join(["palabra"] * 40) + "."
    assert prosodia(larga)[0] == "-8%"  # respira más despacio
