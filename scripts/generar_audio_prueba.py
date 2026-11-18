#!/usr/bin/env python3
"""Sintetiza con Piper una respuesta de ejemplo: backend/tests/fixtures/respuesta.wav (+ respuesta.txt).

respuesta.txt lo usa FakeSTT (AI_MODE=mock); respuesta.wav es el micrófono falso de Playwright
y la entrada de STT en `make smoke`. Uso: cd backend; and uv run python ../scripts/generar_audio_prueba.py
"""
import sys
import wave
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
FIX = BACKEND / "tests" / "fixtures"

TEXTO = (
    "Eh, para validar la entrada de un endpoint en FastAPI uso modelos de Pydantic, así el framework "
    "responde con un error cuatrocientos veintidós si falta un campo. Este... en las pruebas uso fixtures "
    "de pytest con el cliente de pruebas, y simulo la base de datos con un mock para que las pruebas "
    "unitarias queden aisladas. Por ejemplo, en mi proyecto escolar probé el inicio de sesión con "
    "credenciales inválidas y verifiqué que regresara un cuatrocientos uno."
)


def main() -> int:
    sys.path.insert(0, str(BACKEND))
    from app.config import Settings

    modelo = Settings().piper_model_path
    if not modelo.exists():
        print(f"No existe la voz {modelo}. Corre make setup primero.", file=sys.stderr)
        return 1
    from piper import PiperVoice

    voz = PiperVoice.load(str(modelo))
    FIX.mkdir(parents=True, exist_ok=True)
    with wave.open(str(FIX / "respuesta.wav"), "wb") as w:
        voz.synthesize_wav(TEXTO, w)
    (FIX / "respuesta.txt").write_text(TEXTO + "\n", encoding="utf-8")
    with wave.open(str(FIX / "respuesta.wav"), "rb") as w:
        dur = w.getnframes() / w.getframerate()
    print(f"respuesta.wav generado ({dur:.1f} s) y respuesta.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
