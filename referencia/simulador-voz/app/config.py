"""Configuración leída de variables de entorno (.env)."""
import os
from dataclasses import dataclass, field
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


def _bool(value: str | None) -> bool | None:
    if value is None or value.strip() == "":
        return None
    return value.strip().lower() in {"1", "true", "yes", "si", "sí"}


@dataclass(frozen=True)
class Settings:
    ollama_host: str = field(default_factory=lambda: _env("OLLAMA_HOST", "http://127.0.0.1:11434"))
    ollama_model: str = field(default_factory=lambda: _env("OLLAMA_MODEL", "qwen2.5:7b"))
    ollama_num_ctx: int = field(default_factory=lambda: int(_env("OLLAMA_NUM_CTX", "4096")))
    ollama_keep_alive: str = field(default_factory=lambda: _env("OLLAMA_KEEP_ALIVE", "30m"))
    ollama_think: bool | None = field(default_factory=lambda: _bool(os.getenv("OLLAMA_THINK")))

    whisper_model: str = field(default_factory=lambda: _env("WHISPER_MODEL", "small"))
    whisper_device: str = field(default_factory=lambda: _env("WHISPER_DEVICE", "cpu"))
    whisper_compute_type: str = field(default_factory=lambda: _env("WHISPER_COMPUTE_TYPE", "int8"))
    whisper_cpu_threads: int = field(default_factory=lambda: int(_env("WHISPER_CPU_THREADS", "8")))
    whisper_beam_size: int = field(default_factory=lambda: int(_env("WHISPER_BEAM_SIZE", "1")))

    tts_provider: str = field(default_factory=lambda: _env("TTS_PROVIDER", "piper").lower())
    piper_model_path: str = field(default_factory=lambda: _env("PIPER_MODEL_PATH", "voces/es_MX-claude-high.onnx"))
    piper_length_scale: float = field(default_factory=lambda: float(_env("PIPER_LENGTH_SCALE", "1.0")))

    voicestudio_base_url: str = field(default_factory=lambda: _env("VOICESTUDIO_BASE_URL", ""))
    voicestudio_model: str = field(default_factory=lambda: _env("VOICESTUDIO_MODEL", ""))
    voicestudio_voice: str = field(default_factory=lambda: _env("VOICESTUDIO_VOICE", ""))
    voicestudio_api_key: str = field(default_factory=lambda: _env("VOICESTUDIO_API_KEY", ""))

    max_audio_bytes: int = field(default_factory=lambda: int(float(_env("MAX_AUDIO_MB", "10")) * 1024 * 1024))
    max_context_chars: int = field(default_factory=lambda: int(_env("MAX_CONTEXT_CHARS", "6000")))
    history_turns: int = field(default_factory=lambda: int(_env("HISTORY_TURNS", "8")))


@lru_cache
def get_settings() -> Settings:
    return Settings()
