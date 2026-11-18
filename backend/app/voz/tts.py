"""Texto a voz. Piper por defecto; VoiceStudio (OpenAI-compatible) opcional; FakeTTS en mock.

Basado en referencia/simulador-voz/app/tts.py. Piper corre en CPU dentro de asyncio.to_thread
y se carga de forma perezosa (la primera síntesis o el precalentamiento).
"""
from __future__ import annotations

import asyncio
import io
import logging
import threading
import wave
from typing import Protocol

import httpx

from app.config import Settings

log = logging.getLogger("simulador.tts")


class TTSProvider(Protocol):
    etiqueta: str

    async def synthesize(self, text: str) -> bytes:
        """Regresa WAV que el navegador pueda decodificar."""
        ...

    async def precalentar(self) -> None: ...

    async def aclose(self) -> None: ...


class PiperTTS:
    def __init__(self, model_path, length_scale: float = 1.0):
        self.model_path = model_path
        self.length_scale = length_scale
        self.etiqueta = f"piper {getattr(model_path, 'stem', str(model_path))}"
        self._voice = None
        self._syn = None
        self._carga = threading.Lock()

    def _cargar(self):
        with self._carga:
            if self._voice is None:
                from piper import PiperVoice
                from piper.config import SynthesisConfig

                log.info("Cargando voz de Piper: %s", self.etiqueta)
                self._voice = PiperVoice.load(str(self.model_path))
                self._syn = SynthesisConfig(length_scale=self.length_scale)
        return self._voice

    def _synth(self, text: str) -> bytes:
        voice = self._cargar()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            voice.synthesize_wav(text, wav_file, syn_config=self._syn)
        return buf.getvalue()

    async def synthesize(self, text: str) -> bytes:
        return await asyncio.to_thread(self._synth, text)

    async def precalentar(self) -> None:
        await asyncio.to_thread(self._cargar)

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
        self.etiqueta = f"voicestudio {voice or model}".strip()

    async def synthesize(self, text: str) -> bytes:
        payload = {"input": text, "response_format": "wav"}
        if self.model:
            payload["model"] = self.model
        if self.voice:
            payload["voice"] = self.voice
        response = await self.client.post("/audio/speech", json=payload)
        response.raise_for_status()
        return response.content

    async def precalentar(self) -> None:
        return None

    async def aclose(self) -> None:
        await self.client.aclose()


def wav_silencio(ms: int = 300, rate: int = 22050) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * ms / 1000))
    return buf.getvalue()


class FakeTTS:
    etiqueta = "mock"

    def __init__(self):
        self._wav = wav_silencio(300)

    async def synthesize(self, text: str) -> bytes:
        return self._wav

    async def precalentar(self) -> None:
        return None

    async def aclose(self) -> None:
        return None


class KokoroTTS:
    """Kokoro-82M con ONNX Runtime en CPU (kokoro-onnx). Más natural que Piper, ~5× más lento."""

    def __init__(self, model_path, voices_path, voice: str, speed: float = 1.0):
        self.model_path, self.voices_path, self.voice, self.speed = model_path, voices_path, voice, speed
        self.etiqueta = f"kokoro {voice}"
        self._k = None
        self._lock = threading.Lock()  # ponytail: una síntesis a la vez; la CPU ya la comparte Whisper

    def _synth(self, text: str) -> bytes:
        import numpy as np

        with self._lock:
            if self._k is None:
                from kokoro_onnx import Kokoro

                log.info("Cargando Kokoro: %s", self.etiqueta)
                self._k = Kokoro(str(self.model_path), str(self.voices_path))
            if not text:
                return b""
            audio, sr = self._k.create(text, voice=self.voice, speed=self.speed, lang="es")
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
        return buf.getvalue()

    async def synthesize(self, text: str) -> bytes:
        return await asyncio.to_thread(self._synth, text)

    async def precalentar(self) -> None:
        await asyncio.to_thread(self._synth, "")

    async def aclose(self) -> None:
        return None


def build_tts(s: Settings) -> TTSProvider:
    if s.mock:
        return FakeTTS()
    if s.tts_provider == "voicestudio":
        return OpenAICompatibleTTS(s.voicestudio_base_url, s.voicestudio_model, s.voicestudio_voice,
                                   s.voicestudio_api_key)
    if s.tts_provider == "kokoro":
        d = s.piper_model_path.parent / "kokoro"
        return KokoroTTS(d / "kokoro-v1.0.onnx", d / "voices-v1.0.bin", s.kokoro_voice, s.kokoro_speed)
    if s.tts_provider == "piper":
        return PiperTTS(s.piper_model_path, s.piper_length_scale)
    raise ValueError(f"TTS_PROVIDER desconocido: {s.tts_provider}")
