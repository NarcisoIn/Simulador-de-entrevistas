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


class AudioIlegible(Exception):
    """El audio no se pudo decodificar (formato no reconocido o flujo corrupto)."""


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
        # faster-whisper decodifica TODO el audio antes de reportar la duración: un webm de pocos MB y
        # horas de duración agota la RAM. Se mide antes, decodificando como máximo hasta el tope.
        dur = duracion_audio(audio, tope_s=self.s.max_audio_s)
        if dur is None:
            raise AudioIlegible()
        if dur > self.s.max_audio_s:
            raise AudioLargo(dur)
        if dur < SIN_PROMPT_BAJO_S:
            # Con medio segundo de audio, el prompt de términos domina: "Sí" salía como "SIEM".
            initial_prompt = None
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


SIN_PROMPT_BAJO_S = 2.0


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


def duracion_audio(audio: bytes, tope_s: float | None = None) -> float | None:
    """Duración real del audio (wav/webm/ogg) decodificando en memoria con PyAV. None si no se puede medir.

    El webm de MediaRecorder no trae duración en la cabecera, así que se suman las muestras decodificadas.
    Con `tope_s` se deja de decodificar en cuanto se supera (basta para rechazar audio largo).
    """
    dur = duracion_wav(audio)
    if dur is not None:
        return dur
    try:
        import av

        with av.open(io.BytesIO(audio), mode="r") as cont:
            if not cont.streams.audio:
                return None
            total = 0.0
            for frame in cont.decode(audio=0):
                if frame.sample_rate:
                    total += frame.samples / frame.sample_rate
                if tope_s is not None and total > tope_s:
                    break
        return total if total > 0 else None
    except Exception as exc:  # noqa: BLE001  (formato no reconocido o flujo corrupto)
        log.debug("No se pudo medir el audio: %s", type(exc).__name__)
        return None


class FakeSTT:
    """AI_MODE=mock: devuelve tests/fixtures/respuesta.txt con palabras y tiempos sintéticos.

    La duración es la real del audio recibido; las marcas de las palabras se escalan a ella para que las
    métricas de habla sean coherentes. Si el audio no se puede decodificar se lanza AudioIlegible, igual que
    fallaría faster-whisper con el mismo audio: nunca se inventa una duración.
    """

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
        dur = duracion_audio(audio, tope_s=self.s.max_audio_s)
        if dur is not None and dur > self.s.max_audio_s:
            raise AudioLargo(dur)
        if len(audio) < 1000:  # tratamos los fragmentos diminutos como silencio
            return ResultadoSTT(texto="", palabras=[], duracion_s=round(dur or 0.0, 2))
        if dur is None:
            raise AudioIlegible("no se pudo decodificar el audio")
        dur = round(dur, 2)
        # Ritmo base (0.6 s de arranque, 0.3 s por palabra, 0.1 s de hueco) escalado a la duración real.
        tokens = self.texto.split()
        k = dur / (0.6 + 0.4 * len(tokens) + 0.3)
        palabras = []
        for i, w in enumerate(tokens):
            ini = (0.6 + 0.4 * i) * k
            palabras.append(Palabra(texto=w, inicio=round(ini, 2), fin=round(min(ini + 0.3 * k, dur), 2)))
        return ResultadoSTT(texto=self.texto, palabras=palabras, duracion_s=dur)


def crear_stt(s: Settings):
    return FakeSTT(s) if s.mock else SpeechToText(s)
