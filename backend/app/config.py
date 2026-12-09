"""Configuración leída de variables de entorno (.env en la raíz del repo).

Basado en referencia/simulador-voz/app/config.py, ampliado con §11 de 01_ARQUITECTURA_SE.md.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent

if os.getenv("SIMULADOR_NO_DOTENV") != "1":
    load_dotenv(REPO_DIR / ".env")
    load_dotenv(BACKEND_DIR / ".env")


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return default if value is None or value.strip() == "" else value.strip()


def _bool(value: str | None) -> bool | None:
    if value is None or value.strip() == "":
        return None
    return value.strip().lower() in {"1", "true", "yes", "si", "sí"}


def _lista(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def _ruta(value: str) -> Path:
    p = Path(value).expanduser()
    return p if p.is_absolute() else BACKEND_DIR / p


@dataclass(frozen=True)
class Settings:
    ai_mode: str = field(default_factory=lambda: _env("AI_MODE", "real").lower())

    ollama_host: str = field(default_factory=lambda: _env("OLLAMA_HOST", "http://127.0.0.1:11434"))
    ollama_model: str = field(default_factory=lambda: _env("OLLAMA_MODEL", "qwen2.5:7b"))
    ollama_num_ctx: int = field(default_factory=lambda: int(_env("OLLAMA_NUM_CTX", "8192")))
    ollama_keep_alive: str = field(default_factory=lambda: _env("OLLAMA_KEEP_ALIVE", "30m"))
    ollama_think: bool | None = field(default_factory=lambda: _bool(os.getenv("OLLAMA_THINK")))
    ollama_num_predict_extraccion: int = field(
        default_factory=lambda: int(_env("OLLAMA_NUM_PREDICT_EXTRACCION", "1500")))
    timeout_extraccion_s: float = field(default_factory=lambda: float(_env("TIMEOUT_EXTRACCION_S", "90")))
    timeout_turno_s: float = field(default_factory=lambda: float(_env("TIMEOUT_TURNO_S", "45")))
    timeout_evaluacion_s: float = field(default_factory=lambda: float(_env("TIMEOUT_EVALUACION_S", "60")))

    whisper_model: str = field(default_factory=lambda: _env("WHISPER_MODEL", "small"))
    whisper_device: str = field(default_factory=lambda: _env("WHISPER_DEVICE", "cpu"))
    whisper_compute_type: str = field(default_factory=lambda: _env("WHISPER_COMPUTE_TYPE", "int8"))
    whisper_cpu_threads: int = field(default_factory=lambda: int(_env("WHISPER_CPU_THREADS", "8")))
    whisper_beam_size: int = field(default_factory=lambda: int(_env("WHISPER_BEAM_SIZE", "1")))

    tts_provider: str = field(default_factory=lambda: _env("TTS_PROVIDER", "kokoro").lower())
    piper_model_path: Path = field(
        default_factory=lambda: _ruta(_env("PIPER_MODEL_PATH", "voces/es_MX-claude-high.onnx")))
    piper_length_scale: float = field(default_factory=lambda: float(_env("PIPER_LENGTH_SCALE", "1.0")))
    kokoro_voice: str = field(default_factory=lambda: _env("KOKORO_VOICE", "em_alex"))
    kokoro_speed: float = field(default_factory=lambda: float(_env("KOKORO_SPEED", "1.0")))
    voicestudio_base_url: str = field(default_factory=lambda: _env("VOICESTUDIO_BASE_URL", ""))
    voicestudio_model: str = field(default_factory=lambda: _env("VOICESTUDIO_MODEL", ""))
    voicestudio_voice: str = field(default_factory=lambda: _env("VOICESTUDIO_VOICE", ""))
    voicestudio_api_key: str = field(default_factory=lambda: _env("VOICESTUDIO_API_KEY", ""))

    interview_questions: int = field(default_factory=lambda: int(_env("INTERVIEW_QUESTIONS", "8")))
    session_ttl_min: int = field(default_factory=lambda: int(_env("SESSION_TTL_MIN", "120")))
    max_upload_mb: float = field(default_factory=lambda: float(_env("MAX_UPLOAD_MB", "5")))
    max_pdf_paginas: int = field(default_factory=lambda: int(_env("MAX_PDF_PAGINAS", "10")))
    max_audio_mb: float = field(default_factory=lambda: float(_env("MAX_AUDIO_MB", "10")))
    max_audio_s: int = field(default_factory=lambda: int(_env("MAX_AUDIO_S", "120")))
    max_texto: int = 2000
    max_cv_chars: int = 12_000
    max_vacante_chars: int = 8_000
    historial_turnos: int = field(default_factory=lambda: int(_env("HISTORY_TURNS", "6")))

    serve_frontend: bool = field(default_factory=lambda: _bool(os.getenv("SERVE_FRONTEND")) or False)
    frontend_dist: Path = field(default_factory=lambda: _ruta(_env("FRONTEND_DIST", "../frontend/dist")))
    cors_origins: list[str] = field(
        default_factory=lambda: _lista(_env("CORS_ORIGINS", "http://localhost:4321")))
    allowed_hosts: list[str] = field(
        default_factory=lambda: _lista(_env("ALLOWED_HOSTS", "localhost,127.0.0.1")))
    port: int = field(default_factory=lambda: int(_env("PORT", "8000")))
    fixtures_dir: Path = field(default_factory=lambda: _ruta(_env("FIXTURES_DIR", "tests/fixtures")))
    precargar_modelos: bool = field(
        default_factory=lambda: _bool(os.getenv("PRECARGAR_MODELOS")) is not False)

    @property
    def mock(self) -> bool:
        return self.ai_mode == "mock"

    @property
    def max_upload_bytes(self) -> int:
        return int(self.max_upload_mb * 1024 * 1024)

    @property
    def max_audio_bytes(self) -> int:
        return int(self.max_audio_mb * 1024 * 1024)

    @property
    def origenes_ws(self) -> set[str]:
        # localhost y 127.0.0.1 son el mismo origen para el usuario; el navegador los distingue.
        cors = {*self.cors_origins, *(o.replace("localhost", "127.0.0.1") for o in self.cors_origins)}
        return {f"http://localhost:{self.port}", f"http://127.0.0.1:{self.port}", *cors}


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.ai_mode not in {"real", "mock"}:
        raise ValueError("AI_MODE debe ser 'real' o 'mock'")
    return s
