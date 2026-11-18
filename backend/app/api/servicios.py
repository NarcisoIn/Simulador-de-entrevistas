"""Contenedor de servicios compartidos (vive en app.state.srv)."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request, WebSocket

from app.config import Settings
from app.ia.llm import ServicioLLM, crear_llm
from app.sesiones import AlmacenSesiones
from app.voz.stt import crear_stt
from app.voz.tts import TTSProvider, build_tts


@dataclass
class Servicios:
    s: Settings
    sesiones: AlmacenSesiones
    llm: ServicioLLM
    stt: object  # SpeechToText | FakeSTT (misma interfaz: etiqueta, cargar, transcribir)
    tts: TTSProvider


def crear_servicios(s: Settings) -> Servicios:
    return Servicios(s=s, sesiones=AlmacenSesiones(s.session_ttl_min), llm=crear_llm(s), stt=crear_stt(s),
                     tts=build_tts(s))


def srv(request: Request) -> Servicios:
    return request.app.state.srv


def srv_ws(ws: WebSocket) -> Servicios:
    return ws.app.state.srv
