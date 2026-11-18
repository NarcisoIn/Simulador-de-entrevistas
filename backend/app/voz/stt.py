"""Voz a texto con faster-whisper (CPU, int8), basado en referencia/simulador-voz/app/stt.py.

Añade `word_timestamps=True` (métricas de habla), carga perezosa y tope de duración.
Todo en memoria: el audio llega como bytes y se decodifica desde BytesIO (PyAV).
"""
from __future__ import annotations

import io
import logging
import struct
import threading
from dataclasses import dataclass, field
from pathlib import Path

from app.config import Settings
from app.modelos import Palabra

log = logging.getLogger("simulador.stt")


class AudioLargo(Exception):
    def __init__(self, duracion_s: float):
        super().__init__(f"{duracion_s:.1f} s")
        self.duracion_s = duracion_s


@dataclass(repr=False)
class ResultadoSTT:
    texto: str = field(repr=False)
    palabras: list[Palabra]
    duracion_s: float


class SpeechToText:
    def __init__(self, s: Settings):
        self.s = s
        self._model = None
        self._carga = threading.Lock()
        self.etiqueta = f"faster-whisper {s.whisper_model} ({s.whisper_device}, {s.whisper_compute_type})"

    def cargar(self):
        """Bloqueante. La primera vez descarga el modelo (~460 MB para `small`)."""
        with self._carga:
            if self._model is None:
                from faster_whisper import WhisperModel

                log.info("Cargando Whisper '%s' en %s (%s)", self.s.whisper_model, self.s.whisper_device,
                         self.s.whisper_compute_type)
                self._model = WhisperModel(self.s.whisper_model, device=self.s.whisper_device,
                                           compute_type=self.s.whisper_compute_type,
                                           cpu_threads=self.s.whisper_cpu_threads)
        return self._model

    def transcribir(self, audio: bytes, initial_prompt: str | None = None) -> ResultadoSTT:
        """Bloqueante: llamar con asyncio.to_thread. Acepta webm/ogg/wav."""
        model = self.cargar()
        segments, info = model.transcribe(
            io.BytesIO(audio), language="es", beam_size=self.s.whisper_beam_size, vad_filter=True,
            word_timestamps=True, initial_prompt=initial_prompt, condition_on_previous_text=False)
        if info.duration > self.s.max_audio_s:
            raise AudioLargo(info.duration)
        textos, palabras = [], []
        for seg in segments:  # generador perezoso: aquí corre la inferencia
            textos.append(seg.text.strip())
            for w in seg.words or []:
                t = w.word.strip()
                if t:
                    palabras.append(Palabra(texto=t, inicio=round(w.start, 2), fin=round(w.end, 2)))
        return ResultadoSTT(texto=" ".join(textos).strip(), palabras=palabras, duracion_s=round(info.duration, 2))


def duracion_wav(audio: bytes) -> float | None:
    """Duración de un WAV PCM leyendo su cabecera (sin decodificar). None si no es WAV."""
    if len(audio) < 44 or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        return None
    pos, byte_rate, data_len = 12, None, None
    while pos + 8 <= len(audio):
        cid, size = audio[pos:pos + 4], struct.unpack("<I", audio[pos + 4:pos + 8])[0]
        if cid == b"fmt ":
            byte_rate = struct.unpack("<I", audio[pos + 16:pos + 20])[0]
        elif cid == b"data":
            data_len = min(size, len(audio) - pos - 8)
            break
        pos += 8 + size + (size & 1)
    if not byte_rate or data_len is None:
        return None
    return data_len / byte_rate


class FakeSTT:
    """AI_MODE=mock: devuelve tests/fixtures/respuesta.txt con palabras y tiempos sintéticos."""

    etiqueta = "mock"

    def __init__(self, s: Settings):
        self.s = s
        ruta: Path = s.fixtures_dir / "respuesta.txt"
        self.texto = (ruta.read_text(encoding="utf-8").strip() if ruta.exists() else
                      "Para validar la entrada uso modelos de Pydantic, eh, y en las pruebas uso fixtures de pytest "
                      "con un cliente de pruebas; por ejemplo, en mi proyecto escolar probé los errores 422.")

    def cargar(self):
        return None

    def transcribir(self, audio: bytes, initial_prompt: str | None = None) -> ResultadoSTT:
        dur = duracion_wav(audio)
        if dur is not None and dur > self.s.max_audio_s:
            raise AudioLargo(dur)
        if len(audio) < 1000:  # tratamos los fragmentos diminutos como silencio
            return ResultadoSTT(texto="", palabras=[], duracion_s=round(dur or 0.0, 2))
        palabras, t = [], 0.6
        for w in self.texto.split():
            palabras.append(Palabra(texto=w, inicio=round(t, 2), fin=round(t + 0.3, 2)))
            t += 0.4
        return ResultadoSTT(texto=self.texto, palabras=palabras, duracion_s=round(dur or t + 0.4, 2))


def crear_stt(s: Settings):
    return FakeSTT(s) if s.mock else SpeechToText(s)
