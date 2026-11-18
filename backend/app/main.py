"""FastAPI del simulador: REST (/api), WebSocket (/ws) y, con SERVE_FRONTEND=1, el build de Astro.

Arranque: `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --ws-max-size 10485760`
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import errores, esquemas, rutas, ws
from app.api.servicios import crear_servicios
from app.config import Settings, get_settings
from app.ia.se_puente import SE_REAL

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("simulador")
for _ruidoso in ("httpx", "httpx2", "httpcore"):
    logging.getLogger(_ruidoso).setLevel(logging.WARNING)


class _SinDetalleExcepcion(logging.Filter):
    """Privacidad: el mensaje de una excepción puede traer texto del CV o de la respuesta (p. ej. el
    `input_value` de Pydantic). En logs solo queda el tipo, nunca el mensaje ni el traceback."""

    def filter(self, r: logging.LogRecord) -> bool:
        if r.exc_info and r.exc_info[0]:
            r.msg, r.args = f"{r.getMessage()} ({r.exc_info[0].__name__})", ()
            r.exc_info, r.exc_text = None, None
        return True


for _nombre in ("uvicorn.error", "uvicorn", "fastapi", "starlette", ""):
    for _h in logging.getLogger(_nombre).handlers:
        _h.addFilter(_SinDetalleExcepcion())
    logging.getLogger(_nombre).addFilter(_SinDetalleExcepcion())


async def _precargar(app: FastAPI) -> None:
    """Carga Whisper, Piper y el LLM sin bloquear el arranque. Los fallos solo se registran."""
    v = app.state.srv
    pasos = (("Whisper", lambda: asyncio.to_thread(v.stt.cargar)), ("TTS", v.tts.precalentar),
             ("LLM", v.llm.precalentar))
    for nombre, paso in pasos:
        try:
            await paso()
            log.info("%s listo", nombre)
        except Exception as exc:  # noqa: BLE001 - Ollama apagado no debe impedir el arranque
            log.warning("No se pudo precargar %s (%s). ¿Está corriendo Ollama?", nombre, type(exc).__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        v = app.state.srv
        v.sesiones.iniciar_limpieza(60)
        log.info("AI_MODE=%s, modelo=%s, SE %s", s.ai_mode, v.llm.modelo, "real" if SE_REAL else "STUB")
        tarea = asyncio.create_task(_precargar(app)) if (not s.mock and s.precargar_modelos) else None
        yield
        if tarea and not tarea.done():
            tarea.cancel()
        await v.sesiones.detener()
        await v.tts.aclose()
        await v.llm.aclose()

    app = FastAPI(title="Simulador de Entrevistas Técnicas", version="0.2.0", lifespan=lifespan)
    app.state.srv = crear_servicios(s)

    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_methods=["GET", "POST", "DELETE"],
                       allow_headers=["Content-Type"], allow_credentials=False)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=s.allowed_hosts)

    @app.middleware("http")
    async def cabeceras(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        if request.url.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    errores.instalar(app)
    app.include_router(rutas.router)
    app.include_router(ws.router)
    esquemas.instalar(app)

    if s.serve_frontend:
        if s.frontend_dist.is_dir():
            app.mount("/", StaticFiles(directory=s.frontend_dist, html=True), name="frontend")
        else:
            log.warning("SERVE_FRONTEND=1 pero no existe %s; corre el build de Astro", s.frontend_dist)
    return app


app = create_app()
