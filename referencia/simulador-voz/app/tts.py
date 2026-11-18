"""Texto a voz. Piper por defecto; VoiceStudio como proveedor alterno."""
import asyncio
import io
import logging
import wave
from typing import Protocol

import httpx

from .config import Settings

log = logging.getLogger(__name__)


class TTSProvider(Protocol):
    async def synthesize(self, text: str) -> bytes:
        """Regresa audio (WAV/MP3) que el navegador pueda decodificar."""
        ...

    async def aclose(self) -> None: ...


class PiperTTS:
    def __init__(self, model_path: str, length_scale: float = 1.0):
        from piper import PiperVoice
        from piper.config import SynthesisConfig

        log.info("Cargando voz de Piper: %s", model_path)
        self.voice = PiperVoice.load(model_path)
        self.syn_config = SynthesisConfig(length_scale=length_scale)

    def _synth(self, text: str) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            self.voice.synthesize_wav(text, wav_file, syn_config=self.syn_config)
        return buf.getvalue()

    async def synthesize(self, text: str) -> bytes:
        return await asyncio.to_thread(self._synth, text)

    async def aclose(self) -> None:
        return None


class OpenAICompatibleTTS:
    """VoiceStudio u otro servidor con POST {base_url}/audio/speech estilo OpenAI."""

    def __init__(self, base_url: str, model: str, voice: str, api_key: str = ""):
        if not base_url or "PUERTO" in base_url:
            raise ValueError("Configura VOICESTUDIO_BASE_URL en .env con el puerto real de VoiceStudio")
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.client = httpx.AsyncClient(base_url=base_url.rstrip("/"), headers=headers, timeout=60)
        self.model = model
        self.voice = voice

    async def synthesize(self, text: str) -> bytes:
        payload = {"input": text, "response_format": "wav"}
        if self.model:
            payload["model"] = self.model
        if self.voice:
            payload["voice"] = self.voice
        response = await self.client.post("/audio/speech", json=payload)
        response.raise_for_status()
        return response.content

    async def aclose(self) -> None:
        await self.client.aclose()


def build_tts(settings: Settings) -> TTSProvider:
    if settings.tts_provider == "voicestudio":
        return OpenAICompatibleTTS(
            settings.voicestudio_base_url,
            settings.voicestudio_model,
            settings.voicestudio_voice,
            settings.voicestudio_api_key,
        )
    if settings.tts_provider == "piper":
        return PiperTTS(settings.piper_model_path, settings.piper_length_scale)
    raise ValueError(f"TTS_PROVIDER desconocido: {settings.tts_provider}")
