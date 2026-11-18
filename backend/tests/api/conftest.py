"""Fixtures de las pruebas de API: app en AI_MODE=mock con TestClient (sin Ollama ni GPU)."""
import io
import os

os.environ["SIMULADOR_NO_DOTENV"] = "1"

import pymupdf  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

ORIGEN = "http://localhost:4321"

CV_TEXTO = """Ana Prueba Ficticia
Ingeniería en Sistemas Computacionales, Instituto Tecnológico Ficticio, pasante, egreso 2026.

EXPERIENCIA
- Desarrollo de APIs RESTful con FastAPI y PostgreSQL para un sistema escolar de inscripciones.
- Automatización de despliegues con Docker en un servidor Linux con Ubuntu Server.
- Pruebas unitarias con pytest y control de versiones con Git y GitHub.

PROYECTOS
- Sistema de inventario en Python con FastAPI, SQLAlchemy y PostgreSQL.
- Página personal con JavaScript y HTML.
"""

VACANTE_TEXTO = """Desarrollador backend jr. en Empresa Ficticia S.A. Modalidad híbrida en Ciudad de México.
Buscamos a una persona recién egresada o pasante de Ingeniería en Sistemas.
Requisitos:
- Experiencia con Python y FastAPI para construir APIs REST.
- Manejo de bases de datos PostgreSQL y SQL.
- Uso de Git para control de versiones.
- Conocimientos de Docker y Linux.
Deseable:
- Experiencia con AWS (EC2, S3).
- Pruebas automatizadas con pytest.
"""


def _env_mock(monkeypatch, **extra):
    base = {"AI_MODE": "mock", "PRECARGAR_MODELOS": "0", "CORS_ORIGINS": ORIGEN, "INTERVIEW_QUESTIONS": "5"}
    base.update(extra)
    for k, v in base.items():
        monkeypatch.setenv(k, v)


@pytest.fixture
def client(monkeypatch):
    _env_mock(monkeypatch)
    with TestClient(create_app(Settings()), base_url="http://localhost") as c:
        yield c


@pytest.fixture
def client_real_sin_ollama(monkeypatch):
    _env_mock(monkeypatch, AI_MODE="real", OLLAMA_HOST="http://127.0.0.1:9")
    with TestClient(create_app(Settings()), base_url="http://localhost") as c:
        yield c


def pdf_bytes(texto: str | None = CV_TEXTO, paginas: int = 1, cifrado: bool = False) -> bytes:
    doc = pymupdf.open()
    for _ in range(paginas):
        page = doc.new_page()
        if texto:
            page.insert_textbox(pymupdf.Rect(50, 50, 560, 800), texto, fontsize=10)
        else:
            page.draw_rect(pymupdf.Rect(100, 100, 300, 300), color=(0, 0, 0), fill=(0.5, 0.5, 0.5))
    buf = io.BytesIO()
    if cifrado:
        doc.save(buf, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    else:
        doc.save(buf)
    doc.close()
    return buf.getvalue()


def nueva_sesion(c) -> str:
    r = c.post("/api/sesiones")
    assert r.status_code == 201
    return r.json()["session_id"]


def subir_cv(c, sid, datos: bytes = None, nombre="cv.pdf"):
    datos = pdf_bytes() if datos is None else datos
    return c.post(f"/api/sesiones/{sid}/cv", files={"archivo": (nombre, datos, "application/pdf")})


def sesion_con_diagnostico(c) -> tuple[str, dict]:
    sid = nueva_sesion(c)
    assert subir_cv(c, sid).status_code == 200
    assert c.post(f"/api/sesiones/{sid}/vacante", json={"texto": VACANTE_TEXTO}).status_code == 200
    r = c.post(f"/api/sesiones/{sid}/diagnostico")
    assert r.status_code == 200, r.text
    return sid, r.json()
