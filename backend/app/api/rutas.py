"""Rutas REST del contrato (CONTRATO_API.md §1)."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import time
from collections.abc import AsyncIterator
from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response, StreamingResponse

from app.api.errores import ApiError, entrevista_activa, llm_no_disponible, sesion_no_encontrada
from app.api.servicios import Servicios, srv
from app.documentos import extraer_texto, leer_archivo_multipart, nombre_seguro
from app.ia.llm import LlmNoDisponible
from app.ia.se_puente import se
from app.modelos import (
    ArchivoInfo, CandidatoResumen, Diagnostico, Ejemplo, ErrorApi, EstadoSesion, EvaluacionError,
    EvaluacionFin, EvaluacionLLM, EvaluacionProgreso, HabilidadResumen, Resultados, Salud, SesionCreada,
    VacanteEntrada, VacanteResumen,
)
from app.sesiones import Sesion

log = logging.getLogger("simulador.api")
router = APIRouter(prefix="/api")

AVISO_EXTRACCION_PARCIAL = ("Extracción parcial: el modelo de IA no devolvió datos válidos y solo se detectaron "
                            "habilidades por palabras clave.")
MAX_CACHE_VACANTES = 8

_E = {code: {"model": ErrorApi} for code in (404, 409, 413, 415, 422, 503)}


def _sesion(sid: str, srv_: Servicios) -> Sesion:
    s = srv_.sesiones.obtener(sid)
    if s is None:
        raise sesion_no_encontrada()
    return s


def _sin_entrevista_activa(s: Sesion) -> None:
    if s.ws_activo:
        raise entrevista_activa()


# ------------------------------------------------------------------ salud y sesiones
@router.get("/salud", response_model=Salud)
async def salud(request: Request):
    v = srv(request)
    disponible = await v.llm.disponible()
    return Salud(ok=True, ai_mode=v.llm.modo, modelo=v.llm.modelo,
                 modelo_en_gpu=(await v.llm.modelo_en_gpu()) if disponible else None,
                 stt=v.stt.etiqueta, tts=v.tts.etiqueta, llm_disponible=disponible,
                 preguntas=v.s.interview_questions, ttl_min=v.s.session_ttl_min, max_audio_s=v.s.max_audio_s,
                 max_texto=v.s.max_texto)


@router.post("/sesiones", response_model=SesionCreada, status_code=201)
async def crear_sesion(v: Servicios = Depends(srv)):
    s = v.sesiones.crear()
    return SesionCreada(session_id=s.id, expira_en=s.expira_en)


@router.get("/sesiones/{sid}", response_model=EstadoSesion, responses=_E)
async def estado_sesion(sid: str, v: Servicios = Depends(srv)):
    s = _sesion(sid, v)
    return EstadoSesion(expira_en=s.expira_en, candidato=s.candidato, vacante=s.vacante,
                        texto_vacante=s.texto_vacante, diagnostico_listo=s.diagnostico is not None,
                        entrevista=s.entrevista, respondidas=s.respondidas(),
                        resultados_listos=s.resultados is not None)


@router.delete("/sesiones/{sid}", status_code=204)
async def borrar_sesion(sid: str, v: Servicios = Depends(srv)):
    s = v.sesiones.obtener(sid, tocar=False)
    if s is not None:
        v.sesiones.eliminar(s.id)
    return Response(status_code=204)


# ------------------------------------------------------------------ CV y vacante
async def _procesar_cv(v: Servicios, s: Sesion, nombre: str, datos: bytes) -> CandidatoResumen:
    t0 = time.perf_counter()
    doc = await asyncio.to_thread(extraer_texto, nombre, datos, v.s.max_pdf_paginas)
    texto = doc.texto[:v.s.max_cv_chars]
    try:
        ext, parcial = await v.llm.extraer_cv(texto)
    except LlmNoDisponible as exc:
        raise llm_no_disponible(exc.mensaje)
    perfil = se.construir_perfil(texto, ext)
    _sin_entrevista_activa(s)
    avisos = list(perfil.avisos)
    if parcial and AVISO_EXTRACCION_PARCIAL not in avisos:
        avisos.append(AVISO_EXTRACCION_PARCIAL)
    archivo = ArchivoInfo(nombre=nombre, tamano_kb=max(1, math.ceil(len(datos) / 1024)), paginas=doc.paginas,
                          paginas_con_texto=doc.paginas_con_texto,
                          paginas_con_texto_pct=round(100 * doc.paginas_con_texto / max(1, doc.paginas)))
    s.invalidar_diagnostico()
    s.perfil, s.archivo = perfil, archivo
    vacante = None
    if s.texto_vacante:
        ext_v, parcial_v = s.cache_vacante.get(_sha(s.texto_vacante), (None, False))
        vacante = se.resumir_vacante(s.texto_vacante, ext_v, perfil).model_copy(
            update={"extraccion_parcial": parcial_v})
        s.vacante = vacante
    candidato = CandidatoResumen(
        archivo=archivo, nombre=perfil.nombre, formacion=perfil.formacion,
        habilidades=[HabilidadResumen(termino=h.termino, competencia_id=h.competencia_id, evidencia=h.evidencia)
                     for h in perfil.habilidades],
        avisos=avisos, extraccion_parcial=parcial, vacante=vacante)
    s.candidato = candidato.model_copy(update={"vacante": None})
    log.info("CV procesado: %d KB, %d páginas, %d habilidades, parcial=%s, %.2f s", archivo.tamano_kb,
             doc.paginas, len(perfil.habilidades), parcial, time.perf_counter() - t0)
    return candidato


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


async def _procesar_vacante(v: Servicios, s: Sesion, texto: str) -> VacanteResumen:
    texto = texto.strip()
    if len(texto) < 50:
        raise ApiError(422, "vacante_corta", "La vacante es demasiado corta. Pega el texto completo.")
    _sin_entrevista_activa(s)
    s.vacante_seq += 1
    mi_seq = s.vacante_seq
    sha = _sha(texto)
    t0 = time.perf_counter()
    if sha in s.cache_vacante:
        ext, parcial = s.cache_vacante[sha]
    else:
        try:
            ext, parcial = await v.llm.extraer_vacante(texto[:v.s.max_vacante_chars])
        except LlmNoDisponible as exc:
            raise llm_no_disponible(exc.mensaje)
        if len(s.cache_vacante) >= MAX_CACHE_VACANTES:
            s.cache_vacante.pop(next(iter(s.cache_vacante)))
        s.cache_vacante[sha] = (ext, parcial)
    vac = se.resumir_vacante(texto, ext, s.perfil).model_copy(update={"extraccion_parcial": parcial})
    if mi_seq == s.vacante_seq:  # gana la última extracción en vuelo
        _sin_entrevista_activa(s)
        if texto != s.texto_vacante:
            s.invalidar_diagnostico()
        s.texto_vacante, s.vacante = texto, vac
    log.info("Vacante procesada: %d caracteres, %d requisitos, %.2f s", len(texto), len(vac.requisitos),
             time.perf_counter() - t0)
    return vac


@router.post("/sesiones/{sid}/cv", response_model=CandidatoResumen, responses=_E,
             openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
                 "type": "object", "required": ["archivo"],
                 "properties": {"archivo": {"type": "string", "format": "binary"}}}}}}})
async def subir_cv(sid: str, request: Request):
    v = srv(request)
    s = _sesion(sid, v)
    _sin_entrevista_activa(s)
    archivo = await leer_archivo_multipart(request, "archivo", v.s.max_upload_bytes)
    return await _procesar_cv(v, s, archivo.nombre, archivo.datos)


@router.post("/sesiones/{sid}/vacante", response_model=VacanteResumen, responses=_E)
async def subir_vacante(sid: str, entrada: VacanteEntrada, v: Servicios = Depends(srv)):
    s = _sesion(sid, v)
    return await _procesar_vacante(v, s, entrada.texto)


@router.post("/sesiones/{sid}/ejemplo", response_model=Ejemplo, responses=_E)
async def ejemplo(sid: str, v: Servicios = Depends(srv)):
    s = _sesion(sid, v)
    _sin_entrevista_activa(s)
    fx = v.s.fixtures_dir
    pdf, txt, vac = fx / "cv_ejemplo.pdf", fx / "cv_ejemplo.txt", fx / "vacante_ejemplo.txt"
    cv_ruta = pdf if pdf.exists() else txt
    if not cv_ruta.exists() or not vac.exists():
        raise ApiError(500, "ejemplo_no_disponible",
                       "No se encontró el ejemplo. Corre make setup para generarlo.")
    texto_vacante = vac.read_text(encoding="utf-8").strip()
    cv = await _procesar_cv(v, s, nombre_seguro(cv_ruta.name), cv_ruta.read_bytes())
    vacante = await _procesar_vacante(v, s, texto_vacante)
    return Ejemplo(cv=cv.model_copy(update={"vacante": None}), vacante=vacante, texto_vacante=texto_vacante)


# ------------------------------------------------------------------ diagnóstico
@router.post("/sesiones/{sid}/diagnostico", response_model=Diagnostico, responses=_E)
async def diagnosticar(sid: str, v: Servicios = Depends(srv)):
    s = _sesion(sid, v)
    _sin_entrevista_activa(s)
    if s.perfil is None or s.archivo is None:
        raise ApiError(409, "falta_cv", "Primero sube tu CV.")
    if s.vacante is None:
        raise ApiError(409, "falta_vacante", "Primero pega la vacante.")
    if not s.vacante.suficiente:
        raise ApiError(409, "vacante_insuficiente",
                       "La vacante tiene poco detalle. Agrega más requisitos para un diagnóstico confiable.")
    t0 = time.perf_counter()
    d = se.diagnosticar(s.perfil, s.vacante, fecha=date.today().isoformat(), archivo_cv=s.archivo.nombre,
                        n_preguntas=v.s.interview_questions)
    resumen = await v.llm.resumen_diagnostico(d)
    if resumen:
        d = d.model_copy(update={"resumen": resumen, "resumen_origen": "llm"})
    _sin_entrevista_activa(s)
    s.invalidar_diagnostico()
    s.diagnostico = d
    log.info("Diagnóstico: %d %%, %d preguntas, %.2f s", d.porcentaje, d.plan.total, time.perf_counter() - t0)
    return d


@router.get("/sesiones/{sid}/diagnostico", response_model=Diagnostico, responses=_E)
async def leer_diagnostico(sid: str, v: Servicios = Depends(srv)):
    s = _sesion(sid, v)
    if s.diagnostico is None:
        raise ApiError(409, "sin_diagnostico", "Todavía no hay diagnóstico para esta sesión.")
    return s.diagnostico


# ------------------------------------------------------------------ evaluación y resultados
def _linea(m) -> bytes:
    return (m.model_dump_json() + "\n").encode("utf-8")


async def _evaluar_stream(v: Servicios, s: Sesion) -> AsyncIterator[bytes]:
    try:
        d, perfil = s.diagnostico, s.perfil
        plan = [p for p in d.plan.preguntas if any(r.pregunta_id == p.id for r in s.respuestas)]
        total = len(plan)
        evaluaciones: dict[str, tuple[EvaluacionLLM, str]] = {}
        t0 = time.perf_counter()
        for i, p in enumerate(plan, 1):
            rs = [r for r in s.respuestas if r.pregunta_id == p.id]
            texto = " ".join(r.texto for r in rs)[:v.s.max_texto]
            dicha = s.textos_pregunta.get(p.id) or rs[0].texto_reclutador
            evaluaciones[p.id] = await v.llm.evaluar(p, dicha, texto)
            yield _linea(EvaluacionProgreso(actual=i, total=total))
        res = se.agregar_evaluacion(d, perfil, list(s.respuestas), evaluaciones,
                                    duracion_min=max(1, math.ceil(s.duracion_s / 60)))
        resumen = await v.llm.resumen_desempeno(res)
        if resumen:
            res = res.model_copy(update={"desempeno": res.desempeno.model_copy(
                update={"resumen": resumen, "resumen_origen": "llm"})})
        if s.diagnostico is d:  # nadie invalidó mientras evaluábamos
            s.resultados = res
        log.info("Evaluación: %d preguntas en %.2f s", total, time.perf_counter() - t0)
        yield _linea(EvaluacionFin(datos=res))
    except Exception as exc:  # noqa: BLE001 - el stream ya empezó: se informa con EvaluacionError
        log.error("Evaluación falló: %s", type(exc).__name__)
        yield _linea(EvaluacionError(codigo="interno", mensaje="No se pudo completar la evaluación. "
                                                                "Intenta de nuevo."))
    finally:
        s.evaluando = 0.0


@router.post("/sesiones/{sid}/evaluacion", responses={**_E, 200: {
    "description": "NDJSON: EvaluacionProgreso… y al final EvaluacionFin o EvaluacionError",
    "content": {"application/x-ndjson": {}}}})
async def evaluar(sid: str, v: Servicios = Depends(srv)):
    s = _sesion(sid, v)
    _sin_entrevista_activa(s)
    headers = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
    if s.resultados is not None:
        return StreamingResponse(iter([_linea(EvaluacionFin(datos=s.resultados))]),
                                 media_type="application/x-ndjson", headers=headers)
    if s.diagnostico is None or s.respondidas() == 0:
        raise ApiError(409, "sin_respuestas", "No hay respuestas para evaluar.")
    if s.evaluando and time.monotonic() - s.evaluando < 600:
        raise ApiError(409, "evaluacion_en_curso", "La evaluación ya está en curso.")
    s.evaluando = time.monotonic()
    return StreamingResponse(_evaluar_stream(v, s), media_type="application/x-ndjson", headers=headers)


@router.get("/sesiones/{sid}/resultados", response_model=Resultados, responses=_E)
async def resultados(sid: str, v: Servicios = Depends(srv)):
    s = _sesion(sid, v)
    if s.resultados is None:
        raise ApiError(409, "sin_resultados", "Todavía no hay resultados. Termina la entrevista y evalúala.")
    return s.resultados

