"""WebSocket de la entrevista (CONTRATO_API.md §2).

Estados del servidor: lista → reclutador_hablando → esperando → (transcribiendo) → pensando → …
El bucle principal solo recibe; cada turno (STT + decisión + LLM + TTS) corre en una tarea que se
puede cancelar si el candidato se adelanta. Los pares texto_reclutador + WAV se envían bajo un
candado y protegidos con shield, así nunca queda un texto sin su audio.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import random
import re
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ValidationError

from app.api.servicios import Servicios, srv_ws
from app.ia import prompts
from app.ia.llm import LlmNoDisponible
from app.ia.se_puente import se
from app.modelos import (
    PreguntaPlan, RespuestaRegistrada, WsError, WsEstado, WsFinEntrevista, WsFinTurno, WsLatencias,
    WsPregunta, WsSesion, WsStart, WsTextAnswer, WsTextoReclutador, WsTranscripcion,
)
from app.sesiones import Sesion
from app.voz.stt import AudioLargo
from app.voz.texto import clean_for_tts, pop_sentences

log = logging.getLogger("simulador.ws")
router = APIRouter()

MENSAJES = {
    "sin_voz": "No se detectó voz. Mantén presionado el botón mientras hablas.",
    "audio_grande": "El audio es demasiado grande. Responde en fragmentos más cortos.",
    "audio_largo": "La respuesta supera la duración máxima. Responde en fragmentos más cortos.",
    "texto_invalido": "La respuesta escrita debe tener entre 1 y 2000 caracteres.",
    "no_iniciada": "Primero inicia la entrevista.",
    "ya_iniciada": "La entrevista ya está iniciada.",
    "ocupado": "Espera a que el entrevistador termine de procesar tu respuesta.",
    "llm_no_disponible": "El modelo de IA local no responde. Revisa que Ollama esté corriendo.",
    "stt_fallo": "No se pudo transcribir el audio. Intenta de nuevo o responde por texto.",
    "mensaje_invalido": "Mensaje no reconocido.",
    "interno": "Ocurrió un error interno en el turno. Intenta de nuevo.",
}
REPREGUNTA_RESPALDO = "¿Me puedes dar un ejemplo concreto de algo que hayas hecho relacionado con esto?"
# Respuestas vacías ("sí", "ok") seguidas a partir de las cuales ya no se reformula: con 4, las dos
# primeras preguntas contestadas con "sí" se reformulan una vez y las siguientes solo cierran el tema.
MAX_VACIAS_SEGUIDAS = 4


_PETICION = re.compile(r"\b(?:cu[eé]ntame|expl[ií]came|dime|plat[ií]came|descr[ií]beme|h[aá]blame|podr[ií]as|me gustar[ií]a que)\b",
                       re.IGNORECASE)


def sin_pregunta(oracion: str) -> str:
    """Quita la pregunta de una reacción del LLM y conserva lo previo: «Interesante, ¿puedes…?» → «Interesante.»
    Si no queda nada antes de la pregunta, devuelve "" (solo se dirá la pregunta del plan)."""
    m = _PETICION.search(oracion)  # «cuéntame más…» también es pedir, aunque no lleve signos
    i = min((k for k in (oracion.find("¿"), oracion.find("?"), m.start() if m else -1) if k >= 0), default=-1)
    if i < 0:
        return oracion
    previo = oracion[:i].rstrip(" ,;:.¡!")
    return previo + "." if previo else ""


class Entrevista:
    def __init__(self, ws: WebSocket, v: Servicios, s: Sesion):
        self.ws, self.v, self.s = ws, v, s
        self.estado = "lista"
        self._ultimo_estado: str | None = None
        self.tarea: asyncio.Task | None = None
        self.envio = asyncio.Lock()
        self.iniciada = False
        self.cerrada = False
        self.indice = 0
        self.es_repregunta = False
        self.vacia = False
        self.vacias_seguidas = 0
        self.dicho_turno: list[str] = []
        self.whisper_prompt: str | None = None

    # ------------------------------------------------------------- utilidades
    @property
    def plan(self) -> list[PreguntaPlan]:
        return self.s.diagnostico.plan.preguntas

    def t(self) -> float:
        return round(time.monotonic() - self.s.t0, 2) if self.s.t0 is not None else 0.0

    async def enviar(self, m: BaseModel) -> None:
        async with self.envio:
            await self.ws.send_text(m.model_dump_json())

    async def _par(self, m: WsTextoReclutador, wav: bytes | None) -> None:
        async with self.envio:
            await self.ws.send_text(m.model_dump_json())
            if wav is not None:
                await self.ws.send_bytes(wav)

    async def set_estado(self, valor: str) -> None:
        self.estado = valor
        if valor in ("reclutador_hablando", "transcribiendo", "pensando") and valor != self._ultimo_estado:
            self._ultimo_estado = valor
            await self.enviar(WsEstado(valor=valor))

    async def error(self, codigo: str, sigue_fin_turno: bool) -> None:
        await self.enviar(WsError(codigo=codigo, mensaje=MENSAJES[codigo], sigue_fin_turno=sigue_fin_turno))
        if sigue_fin_turno:
            await self.fin_turno()

    async def fin_turno(self) -> None:
        await self.enviar(WsFinTurno())
        self._ultimo_estado = None
        self.estado = "esperando"

    async def cancelar_turno(self) -> None:
        if self.tarea and not self.tarea.done():
            self.tarea.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self.tarea
        self.tarea = None

    def _lanzar(self, coro) -> None:
        self.tarea = asyncio.create_task(coro)

    # ------------------------------------------------------------- bucle de recepción
    async def bucle(self) -> None:
        while not self.cerrada:
            msg = await self.ws.receive()
            if msg["type"] == "websocket.disconnect":
                return
            self.v.sesiones.obtener(self.s.id)  # renueva el TTL
            if msg.get("bytes") is not None:
                await self.on_respuesta("voz", msg["bytes"])
            elif msg.get("text") is not None:
                await self.on_texto(msg["text"])

    async def on_texto(self, raw: str) -> None:
        try:
            data = json.loads(raw)
            tipo = data.get("type") if isinstance(data, dict) else None
        except (json.JSONDecodeError, ValueError):
            tipo = None
        if tipo == "start":
            try:
                start = WsStart.model_validate(data)
            except ValidationError:
                return await self.error("mensaje_invalido", False)
            if self.iniciada:
                return await self.error("ya_iniciada", False)
            return await self.iniciar(start.modo)
        if tipo == "text_answer":
            try:
                texto = WsTextAnswer.model_validate(data).text.strip()
            except ValidationError:
                texto = ""
            if not texto:
                if not self.iniciada:
                    return await self.error("no_iniciada", False)
                if self.estado in ("transcribiendo", "pensando"):
                    return await self.error("ocupado", False)
                if self.estado == "terminada":
                    return
                await self.cancelar_turno()
                return await self.error("texto_invalido", True)
            return await self.on_respuesta("texto", texto)
        if tipo == "end":
            return await self.terminar()
        await self.error("mensaje_invalido", False)

    async def on_respuesta(self, origen: str, payload) -> None:
        if not self.iniciada:
            return await self.error("no_iniciada", False)
        if self.estado in ("transcribiendo", "pensando"):
            return await self.error("ocupado", False)
        if self.estado == "terminada":
            return
        await self.cancelar_turno()  # adelantarse: corta al reclutador
        # Estado ocupado desde ya (set_estado lo anuncia dentro de la tarea), para que otra respuesta
        # que llegue antes de que arranque la tarea reciba `ocupado`.
        self.estado = "transcribiendo" if origen == "voz" else "pensando"
        self._lanzar(self.procesar(origen, payload))

    # ------------------------------------------------------------- inicio y fin
    async def iniciar(self, modo: str) -> None:
        s = self.s
        if modo == "nueva" or s.entrevista == "ninguna":
            s.reiniciar_entrevista()
            # Plan nuevo en cada entrevista: el diagnóstico (y su porcentaje) no cambia, pero el orden y
            # las preguntas varían y no se repiten las ya hechas en la sesión.
            d = s.diagnostico
            plan = se.planificar(d.cumplidos + d.faltantes, s.perfil, d.plan.total or self.v.s.interview_questions,
                                 azar=random.Random(), evitar=s.semillas_usadas)
            s.diagnostico = d.model_copy(update={"plan": plan})
            s.semillas_usadas |= {p.pregunta_semilla for p in plan.preguntas}
        contestadas = {r.pregunta_id for r in s.respuestas}
        pendiente = next((i for i, p in enumerate(self.plan) if p.id not in contestadas), None)
        self.iniciada = True
        s.entrevista = "activa"
        if s.t0 is None:
            s.t0 = time.monotonic()
        d = s.diagnostico
        await self.enviar(WsSesion(total=len(self.plan), modo=self.v.llm.modo, modelo=self.v.llm.modelo,
                                   candidato=d.candidato, puesto=d.vacante.puesto, empresa=d.vacante.empresa,
                                   indice_inicial=(pendiente if pendiente is not None else len(self.plan) - 1) + 1))
        log.info("Entrevista %s: modo=%s, inicia en %s/%d", s.id[:8], modo,
                 None if pendiente is None else pendiente + 1, len(self.plan))
        if pendiente is None:
            return await self.finalizar("completada")
        self.whisper_prompt = prompts.prompt_whisper(se.terminos_whisper(s.perfil, s.vacante))
        self.indice, self.es_repregunta = pendiente, False
        self._lanzar(self.turno(stt_s=None, primera=not s.respuestas))

    async def finalizar(self, motivo: str) -> None:
        s = self.s
        if self.iniciada or s.entrevista != "ninguna":
            s.entrevista = "terminada"
        if s.t0 is not None:
            s.duracion_s = max(s.duracion_s, self.t())
        self.estado = "terminada"
        await self.enviar(WsFinEntrevista(motivo=motivo, respondidas=s.respondidas()))
        self.cerrada = True
        log.info("Entrevista %s terminada (%s), respondidas=%d", s.id[:8], motivo, s.respondidas())
        with contextlib.suppress(Exception):
            await self.ws.close(code=1000)

    async def terminar(self) -> None:
        await self.cancelar_turno()
        await self.finalizar("terminada_por_usuario")

    # ------------------------------------------------------------- turno del reclutador
    async def hablar(self, texto: str) -> float:
        """Sintetiza una oración y la manda con su WAV. Regresa el tiempo de TTS."""
        t = time.perf_counter()
        try:
            wav = await self.v.tts.synthesize(texto)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            log.warning("TTS falló: %s", type(exc).__name__)
            wav = None
        tts_s = time.perf_counter() - t
        if self.estado != "reclutador_hablando":
            await self.set_estado("reclutador_hablando")
        self.s.seq_audio += 1
        msg = WsTextoReclutador(seq=self.s.seq_audio, texto=texto, t=self.t(), con_audio=wav is not None)
        await asyncio.shield(self._par(msg, wav))
        self.dicho_turno.append(texto)
        return tts_s

    def _mensajes(self, p: PreguntaPlan, primera: bool) -> list[dict]:
        s = self.s
        historial = s.historial[-self.v.s.historial_turnos:]
        instruccion = prompts.instruccion_turno(p, es_repregunta=self.es_repregunta, primera=primera,
                                                total=len(self.plan), vacia=self.vacia)
        return [{"role": "system", "content": prompts.sistema_entrevistador(s.perfil, s.vacante, p)},
                *historial, {"role": "user", "content": instruccion}]

    async def turno(self, *, stt_s: float | None, primera: bool) -> None:
        p = self.plan[self.indice]
        es_rep = self.es_repregunta
        self.dicho_turno = []
        try:
            await self.enviar(WsPregunta(indice=p.indice, total=len(self.plan), id=p.id, competencia=p.competencia,
                                         guia=p.guia, pregunta_semilla=p.pregunta_semilla, es_repregunta=es_rep))
            await self.set_estado("pensando")
            if primera:
                await self.hablar(prompts.saludo(len(self.plan)))
            # Pregunta nueva: el LLM solo reacciona y la pregunta del plan se dice textual al final (así no
            # cambia de tema y lo que se califica es lo que se preguntó). Repregunta: la redacta el LLM.
            fija = not es_rep
            cola: asyncio.Queue[str | None] = asyncio.Queue()
            t0 = time.perf_counter()

            async def productor() -> None:
                buffer = ""
                if primera and fija:  # aún no hay respuesta a la cual reaccionar
                    await cola.put(None)
                    return
                try:
                    async for pieza in self.v.llm.stream_turno(self._mensajes(p, primera), p,
                                                               es_repregunta=es_rep, primera=primera):
                        buffer += pieza
                        oraciones, buffer = pop_sentences(buffer)
                        for o in oraciones:
                            await cola.put(o)
                    if buffer.strip():
                        await cola.put(buffer.strip())
                finally:
                    await cola.put(None)

            tarea = asyncio.create_task(productor())
            llm_s: float | None = None
            tts_s: float | None = None
            try:
                while (oracion := await cola.get()) is not None:
                    texto = clean_for_tts(oracion)
                    if fija:
                        texto = sin_pregunta(texto)  # si el LLM coló una pregunta, se quita: la del plan va después
                    if not texto:
                        continue
                    if llm_s is None:
                        llm_s = time.perf_counter() - t0
                    d = await self.hablar(texto)
                    tts_s = d if tts_s is None else tts_s
                try:
                    await tarea
                except (LlmNoDisponible, Exception) as exc:  # noqa: BLE001
                    log.warning("LLM falló en el turno (%s); se usa la pregunta semilla", type(exc).__name__)
                    if llm_s is None and es_rep:  # el LLM no alcanzó a decir nada (el saludo fijo no cuenta)
                        llm_s = time.perf_counter() - t0
                        tts_s = await self.hablar(REPREGUNTA_RESPALDO)
            finally:
                if not tarea.done():
                    tarea.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await tarea
            if fija:
                llm_s = llm_s if llm_s is not None else time.perf_counter() - t0
                d = await self.hablar(p.pregunta_semilla)
                tts_s = d if tts_s is None else tts_s
            await self.enviar(WsLatencias(stt_s=stt_s, llm_primera_oracion_s=round(llm_s or 0.0, 2),
                                          tts_s=round(tts_s or 0.0, 2)))
            log.info("Turno %s%s: LLM 1.ª oración %.2f s, TTS %.2f s, STT %s", p.id, " (repregunta)" if es_rep else "",
                     llm_s or 0, tts_s or 0, "-" if stt_s is None else f"{stt_s:.2f} s")
            await self.fin_turno()
        except (WebSocketDisconnect, RuntimeError):
            self.cerrada = True
        finally:
            dicho = " ".join(self.dicho_turno)
            if dicho:
                self.s.historial.append({"role": "assistant", "content": dicho})
                if not es_rep:
                    self.s.textos_pregunta[p.id] = dicho

    # ------------------------------------------------------------- respuesta del candidato
    async def procesar(self, origen: str, payload) -> None:
        s, v = self.s, self.v
        try:
            p = self.plan[self.indice]
            es_rep = self.es_repregunta
            dicho = " ".join(self.dicho_turno)
            stt_s, palabras, dur = None, [], None
            if origen == "voz":
                if len(payload) > v.s.max_audio_bytes:
                    return await self.error("audio_grande", True)
                await self.set_estado("transcribiendo")
                t = time.perf_counter()
                try:
                    r = await asyncio.to_thread(v.stt.transcribir, payload, self.whisper_prompt)
                except AudioLargo:
                    return await self.error("audio_largo", True)
                except Exception as exc:  # noqa: BLE001
                    log.warning("STT falló: %s", type(exc).__name__)
                    return await self.error("stt_fallo", True)
                stt_s = round(time.perf_counter() - t, 2)
                log.info("STT %.2f s para %.1f s de audio (%d bytes)", stt_s, r.duracion_s, len(payload))
                if not r.texto:
                    return await self.error("sin_voz", True)
                texto, palabras, dur = r.texto[:v.s.max_texto], r.palabras, r.duracion_s
            else:
                texto = payload
            t_resp = round(max(0.0, self.t() - (dur or 0.0)), 2)
            await self.enviar(WsTranscripcion(texto=texto, t=t_resp, duracion_s=dur, origen=origen))
            s.respuestas.append(RespuestaRegistrada(pregunta_id=p.id, es_repregunta=es_rep, texto_reclutador=dicho,
                                                    texto=texto, origen=origen, palabras=palabras, t=t_resp))
            s.resultados = None
            s.historial.append({"role": "user", "content": prompts.respuesta_candidato(texto, v.s.max_texto)})
            s.duracion_s = self.t()
            await self.set_estado("pensando")
            self.vacia = se.es_respuesta_vacia(texto)
            self.vacias_seguidas = self.vacias_seguidas + 1 if self.vacia else 0
            # Un "sí" se reformula una vez; si el candidato ya encadena varios, solo se cierra el tema y se avanza.
            if self.vacia:
                repreguntar = self.vacias_seguidas < MAX_VACIAS_SEGUIDAS
            else:
                repreguntar = se.necesita_repregunta(texto, p)
            if not es_rep and p.id not in s.repreguntadas and repreguntar:
                s.repreguntadas.add(p.id)
                self.es_repregunta = True
            else:
                self.es_repregunta = False
                self.indice += 1
                if self.indice >= len(self.plan):
                    self.dicho_turno = []
                    await self.hablar(prompts.CIERRE)
                    return await self.finalizar("completada")
            await self.turno(stt_s=stt_s, primera=False)
        except asyncio.CancelledError:
            raise
        except (WebSocketDisconnect, RuntimeError):
            self.cerrada = True
        except Exception as exc:  # noqa: BLE001
            log.error("Error en el turno: %s", type(exc).__name__)
            with contextlib.suppress(Exception):
                await self.error("interno", True)


@router.websocket("/ws/sesiones/{sid}/entrevista")
async def entrevista_ws(ws: WebSocket, sid: str):
    v = srv_ws(ws)
    if ws.headers.get("origin") not in v.s.origenes_ws:
        await ws.close(code=1008)  # antes de accept(): el navegador ve el rechazo del handshake
        return
    await ws.accept()
    s = v.sesiones.obtener(sid)
    # Los cierres 44xx van después de accept() para que el navegador reciba el código.
    if s is None:
        return await ws.close(code=4404)
    if s.diagnostico is None:
        return await ws.close(code=4409)
    if s.ws_activo:
        return await ws.close(code=4429)
    s.ws_activo = True
    e = Entrevista(ws, v, s)
    try:
        await e.bucle()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        await e.cancelar_turno()
        s.ws_activo = False
        if s.entrevista == "activa":
            s.entrevista = "interrumpida"
            if s.t0 is not None:
                s.duracion_s = max(s.duracion_s, e.t())
        log.info("Socket cerrado %s (entrevista: %s)", s.id[:8], s.entrevista)
