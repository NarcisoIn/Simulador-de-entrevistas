"""Esqueleto de FastAPI (Fase 1): rutas del contrato con fixtures, para que exista /openapi.json.

El agente api-voz reemplaza este archivo con la implementación real (Fase 2).
"""
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi import FastAPI, File, UploadFile, WebSocket
from fastapi.responses import Response

from app.modelos import (
    ArchivoInfo, CandidatoResumen, Concepto, Conclusion, Diagnostico, Ejemplo, Formacion, Grados,
    HabilidadResumen, PasoTraza, PlanEntrevista, PreguntaPlan, RequisitoVacante, Resultados, Salud,
    SesionCreada, VacanteEntrada, VacanteResumen, EstadoSesion,
)

app = FastAPI(title="Simulador de Entrevistas Técnicas", version="0.1.0")

from app.api import esquemas  # noqa: E402

esquemas.instalar(app)

_CV = CandidatoResumen(
    archivo=ArchivoInfo(nombre="cv_ejemplo.pdf", tamano_kb=80, paginas=1, paginas_con_texto=1, paginas_con_texto_pct=100),
    nombre="Rodrigo Mendoza Ramos",
    formacion=Formacion(carrera="Ingeniería en Sistemas Computacionales", institucion="TecNM", estatus="pasante", anio_egreso=2026),
    habilidades=[HabilidadResumen(termino="FastAPI", competencia_id="fastapi", evidencia="APIs RESTful con FastAPI.")],
)
_VAC = VacanteResumen(
    puesto="Desarrollador backend jr.", empresa="Empresa", modalidad="Híbrido", ubicacion="CDMX",
    referencia="VAC-2026-000000", caracteres=900, suficiente=True,
    requisitos=[RequisitoVacante(id="REQ01", termino="Python", competencia_id="python", tipo="obligatorio",
                                 categoria="tecnico", texto_original="Python 3", vista_previa="cumple")],
)
_PLAN = PlanEntrevista(total=1, preguntas=[PreguntaPlan(
    indice=1, id="Q01-FASTAPI", competencia_id="fastapi", competencia="FastAPI", area_id="apis",
    objetivo="cubierta", guia="…", conceptos=[Concepto(id="pydantic", texto="Validación con Pydantic")],
    pregunta_semilla="¿Cómo validas la entrada de un endpoint en FastAPI?")])
_DIAG = Diagnostico(
    fecha=date.today().isoformat(), archivo_cv="cv_ejemplo.pdf", candidato="Rodrigo Mendoza Ramos", vacante=_VAC, porcentaje=100,
    etiqueta="Alta", grados=Grados(baja=0, moderada=0, alta=1), dictamen="Apta", resumen="…",
    resumen_origen="plantilla",
    cumplidos=[Conclusion(requisito_id="REQ01", titulo="Python", competencia_id="python", tipo="obligatorio",
                          estado="inferido", fc=0.7, chip="Inferido", evidencia="APIs RESTful con FastAPI.",
                          explicacion="FastAPI implica Python", reglas=["R02"])],
    faltantes=[], consejos=[],
    traza=[PasoTraza(orden=1, regla_id="R02", regla_nombre="Implicación semántica", si=["…"], entonces="…", fc=0.7)],
    formula="round(100 · 1.4 / 2) = 70", plan=_PLAN,
)


@app.get("/api/salud", response_model=Salud)
def salud():
    return Salud(ok=True, ai_mode="mock", modelo="qwen2.5:7b", modelo_en_gpu=None, stt="mock", tts="mock",
                 llm_disponible=True, preguntas=8, ttl_min=120, max_audio_s=120, max_texto=2000)


@app.post("/api/sesiones", response_model=SesionCreada, status_code=201)
def crear_sesion():
    exp = datetime.now(timezone.utc) + timedelta(hours=2)
    return SesionCreada(session_id=str(uuid4()), expira_en=exp.isoformat())


@app.get("/api/sesiones/{session_id}", response_model=EstadoSesion)
def estado_sesion(session_id: str):
    return EstadoSesion(expira_en=datetime.now(timezone.utc).isoformat(), candidato=None, vacante=None,
                        diagnostico_listo=False, entrevista="ninguna", respondidas=0, resultados_listos=False)


@app.delete("/api/sesiones/{session_id}", status_code=204)
def borrar_sesion(session_id: str):
    return Response(status_code=204)


@app.post("/api/sesiones/{session_id}/cv", response_model=CandidatoResumen)
async def subir_cv(session_id: str, archivo: UploadFile = File(...)):
    return _CV


@app.post("/api/sesiones/{session_id}/vacante", response_model=VacanteResumen)
def vacante(session_id: str, entrada: VacanteEntrada):
    return _VAC


@app.post("/api/sesiones/{session_id}/ejemplo", response_model=Ejemplo)
def ejemplo(session_id: str):
    return Ejemplo(cv=_CV, vacante=_VAC, texto_vacante="…")


@app.post("/api/sesiones/{session_id}/diagnostico", response_model=Diagnostico)
def diagnosticar(session_id: str):
    return _DIAG


@app.get("/api/sesiones/{session_id}/diagnostico", response_model=Diagnostico)
def leer_diagnostico(session_id: str):
    return _DIAG


@app.post("/api/sesiones/{session_id}/evaluacion",
          responses={200: {"content": {"application/x-ndjson": {}}}})
def evaluar(session_id: str):
    return Response(media_type="application/x-ndjson")


@app.get("/api/sesiones/{session_id}/resultados", response_model=Resultados)
def resultados(session_id: str):
    raise NotImplementedError


@app.websocket("/ws/sesiones/{session_id}/entrevista")
async def entrevista(ws: WebSocket, session_id: str):
    await ws.close(code=4409)
