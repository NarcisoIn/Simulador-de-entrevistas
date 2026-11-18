"""FakeSTT (AI_MODE=mock): la duración es la del audio recibido, no la del texto de ejemplo."""
import io
import os

import av
import numpy as np
import pytest

from app.config import Settings
from app.voz.stt import AudioIlegible, AudioLargo, FakeSTT, duracion_audio


def _webm_opus(segundos: float, rate: int = 48000) -> bytes:
    """Webm/Opus en memoria, como el que graba MediaRecorder (sin duración en la cabecera)."""
    buf = io.BytesIO()
    with av.open(buf, mode="w", format="webm") as cont:
        st = cont.add_stream("libopus", rate=rate)
        st.layout = "mono"
        t = np.arange(int(segundos * rate)) / rate
        pcm = (np.sin(2 * np.pi * 220 * t) * 8000).astype(np.int16)
        for i in range(0, len(pcm), 960):
            fr = av.AudioFrame.from_ndarray(pcm[None, i:i + 960], format="s16", layout="mono")
            fr.sample_rate = rate
            for pkt in st.encode(fr):
                cont.mux(pkt)
        for pkt in st.encode(None):
            cont.mux(pkt)
    return buf.getvalue()


@pytest.fixture
def stt(monkeypatch):
    monkeypatch.setenv("SIMULADOR_NO_DOTENV", "1")
    monkeypatch.setenv("AI_MODE", "mock")
    return FakeSTT(Settings())


def test_mock_usa_duracion_real_de_webm(stt):
    audio = _webm_opus(1.8)
    assert duracion_audio(audio) == pytest.approx(1.8, abs=0.1)
    r = stt.transcribir(audio)
    assert r.texto and r.duracion_s == pytest.approx(1.8, abs=0.1)
    # Las marcas sintéticas caben dentro de la duración real y van en orden
    assert r.palabras and r.palabras[-1].fin <= r.duracion_s
    assert all(a.inicio <= b.inicio for a, b in zip(r.palabras, r.palabras[1:]))


def test_mock_audio_no_medible_no_inventa_duracion(stt):
    assert duracion_audio(os.urandom(4000)) is None
    with pytest.raises(AudioIlegible):  # el WS lo convierte en stt_fallo, como con faster-whisper
        stt.transcribir(os.urandom(4000))


def test_mock_webm_largo(stt):
    with pytest.raises(AudioLargo):
        stt.transcribir(_webm_opus(stt.s.max_audio_s + 2))


def test_stt_real_rechaza_audio_largo_sin_cargar_whisper(monkeypatch):
    """Revisión A2: el tope de duración se aplica antes de que faster-whisper decodifique todo."""
    from app.voz.stt import SpeechToText

    monkeypatch.setenv("MAX_AUDIO_S", "2")
    real = SpeechToText(Settings())
    monkeypatch.setattr(real, "cargar", lambda: pytest.fail("no debe cargar Whisper"))
    with pytest.raises(AudioLargo):
        real.transcribir(_webm_opus(3.0))
    with pytest.raises(AudioIlegible):
        real.transcribir(os.urandom(5000))
