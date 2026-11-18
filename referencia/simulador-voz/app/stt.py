"""Voz a texto con faster-whisper."""
import io
import logging

from faster_whisper import WhisperModel

from .config import Settings

log = logging.getLogger(__name__)


class SpeechToText:
    def __init__(self, settings: Settings):
        log.info(
            "Cargando Whisper '%s' en %s (%s)",
            settings.whisper_model, settings.whisper_device, settings.whisper_compute_type,
        )
        self.model = WhisperModel(
            settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
            cpu_threads=settings.whisper_cpu_threads,
        )
        self.beam_size = settings.whisper_beam_size

    def transcribe(self, audio: bytes, initial_prompt: str | None = None) -> str:
        """Bloqueante: llamar con asyncio.to_thread. Acepta webm/ogg/wav (decodifica PyAV)."""
        segments, _info = self.model.transcribe(
            io.BytesIO(audio),
            language="es",
            beam_size=self.beam_size,
            vad_filter=True,
            initial_prompt=initial_prompt,
            condition_on_previous_text=False,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
