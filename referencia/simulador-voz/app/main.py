"""Simulador de entrevistas por voz: STT (faster-whisper) -> LLM (Ollama) -> TTS (Piper/VoiceStudio)."""
import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError

from .config import get_settings
from .llm import InterviewLLM
from .prompts import (
    OPENING_CUE,
    build_system_prompt,
    build_whisper_prompt,
    clean_for_tts,
    pop_sentences,
)
from .stt import SpeechToText
from .tts import build_tts

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("simulador")

settings = get_settings()
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class StartMessage(BaseModel):
    type: str = "start"
    perfil: str = Field(min_length=1)
    vacante: str = Field(min_length=1)
    faltantes: list[str] = []
    palabras_clave: list[str] = []


@dataclass
class InterviewSession:
    system_prompt: str
    whisper_prompt: str | None
    history: list[dict] = field(default_factory=list)

    def messages(self) -> list[dict]:
        window = self.history[-settings.history_turns * 2:]
        return [{"role": "system", "content": self.system_prompt}, *window]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.stt = SpeechToText(settings)
    app.state.tts = build_tts(settings)
    app.state.llm = InterviewLLM(settings)
    # Un solo turno de inferencia a la vez: con 8 GB de VRAM no hay margen para concurrencia.
    app.state.inference_lock = asyncio.Lock()
    try:
        await app.state.llm.warm_up()
        log.info("Modelo %s cargado", settings.ollama_model)
    except Exception as exc:  # Ollama apagado no debe impedir que arranque la app
        log.warning("No se pudo precargar el modelo (%s). ¿Está corriendo Ollama?", exc)
    yield
    await app.state.tts.aclose()


app = FastAPI(title="Simulador de entrevistas por voz", lifespan=lifespan)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health() -> dict:
    return {"ok": True, "modelo": settings.ollama_model, "tts": settings.tts_provider}


async def send_status(ws: WebSocket, state: str) -> None:
    await ws.send_json({"type": "status", "state": state})


async def run_assistant_turn(ws: WebSocket, session: InterviewSession) -> None:
    """Genera la respuesta en streaming y la manda a voz oración por oración.

    El LLM (GPU) sigue generando mientras el TTS (CPU) sintetiza la oración anterior.
    """
    llm: InterviewLLM = app.state.llm
    tts = app.state.tts
    queue: asyncio.Queue[str | None] = asyncio.Queue()
    t0 = time.perf_counter()

    async def producer() -> None:
        buffer = ""
        try:
            async for piece in llm.stream_reply(session.messages()):
                buffer += piece
                sentences, buffer = pop_sentences(buffer)
                for sentence in sentences:
                    await queue.put(sentence)
            if buffer.strip():
                await queue.put(buffer.strip())
        finally:
            await queue.put(None)

    async with app.state.inference_lock:
        await send_status(ws, "pensando")
        task = asyncio.create_task(producer())
        spoken: list[str] = []
        try:
            while (sentence := await queue.get()) is not None:
                text = clean_for_tts(sentence)
                if not text:
                    continue
                audio = await tts.synthesize(text)
                if not spoken:
                    log.info("Primera oración lista en %.2f s", time.perf_counter() - t0)
                await ws.send_json({"type": "assistant_text", "text": text})
                await ws.send_bytes(audio)
                spoken.append(text)
            await task  # propaga errores del LLM
        finally:
            if not task.done():
                task.cancel()

    if spoken:
        session.history.append({"role": "assistant", "content": " ".join(spoken)})
    log.info("Turno completo en %.2f s", time.perf_counter() - t0)
    await ws.send_json({"type": "turn_end"})


async def handle_audio(ws: WebSocket, session: InterviewSession, audio: bytes) -> None:
    if len(audio) > settings.max_audio_bytes:
        await ws.send_json({"type": "error", "message": "El audio es demasiado largo. Responde en fragmentos más cortos."})
        return

    await send_status(ws, "transcribiendo")
    t0 = time.perf_counter()
    text = await asyncio.to_thread(app.state.stt.transcribe, audio, session.whisper_prompt)
    log.info("STT en %.2f s: %r", time.perf_counter() - t0, text[:80])

    if not text:
        await ws.send_json({"type": "error", "message": "No se detectó voz. Mantén presionado el botón mientras hablas."})
        await ws.send_json({"type": "turn_end"})
        return

    await ws.send_json({"type": "transcript", "text": text})
    session.history.append({"role": "user", "content": text})
    await run_assistant_turn(ws, session)


@app.websocket("/ws/entrevista")
async def entrevista(ws: WebSocket) -> None:
    await ws.accept()
    session: InterviewSession | None = None
    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            try:
                if message.get("text") is not None:
                    start = StartMessage.model_validate(json.loads(message["text"]))
                    session = InterviewSession(
                        system_prompt=build_system_prompt(
                            start.perfil, start.vacante, start.faltantes, settings.max_context_chars
                        ),
                        whisper_prompt=build_whisper_prompt(start.palabras_clave + start.faltantes),
                        history=[{"role": "user", "content": OPENING_CUE}],
                    )
                    await run_assistant_turn(ws, session)
                elif message.get("bytes") is not None:
                    if session is None:
                        await ws.send_json({"type": "error", "message": "Primero inicia la entrevista."})
                        continue
                    await handle_audio(ws, session, message["bytes"])
            except (json.JSONDecodeError, ValidationError):
                await ws.send_json({"type": "error", "message": "Faltan el perfil o la vacante para iniciar."})
            except WebSocketDisconnect:
                raise
            except Exception:
                log.exception("Error en el turno")
                await ws.send_json({
                    "type": "error",
                    "message": "Falló el turno. Revisa que Ollama esté corriendo y mira la terminal del backend.",
                })
                await ws.send_json({"type": "turn_end"})
    except (WebSocketDisconnect, RuntimeError):
        pass
    log.info("Sesión cerrada")
