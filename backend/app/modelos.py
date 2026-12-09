"""Modelos Pydantic compartidos (contrato). Dueño: agente principal.

Secciones:
  1. Hechos del sistema experto (entrada de se/)
  2. Salidas del LLM (JSON Schema para `format` de Ollama)
  3. Contrato REST (§5 de 01_ARQUITECTURA_SE.md)
  4. Registro de la entrevista y resultados
  5. Mensajes WebSocket (§6)

Nombres de campo en español y snake_case. Ver docs/CONTRATO_API.md.
"""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

# --------------------------------------------------------------------------
# Tipos cerrados
# --------------------------------------------------------------------------
TipoRequisito = Literal["obligatorio", "deseable"]
CategoriaRequisito = Literal["tecnico", "formacion", "experiencia", "idioma", "otro"]
VistaPrevia = Literal["cumple", "parcial", "falta", "sin_cv"]
EstadoCobertura = Literal["cubierto", "inferido", "parcial", "omision"]
ChipConclusion = Literal["Cubierto", "Inferido", "Parcial", "Obligatorio", "Deseable"]
EtiquetaCompat = Literal["Baja", "Moderada", "Alta"]
Dictamen = Literal["Apta", "Apta con brechas", "Con brechas críticas"]
NivelPregunta = Literal["Sólida", "Parcial", "Insuficiente"]
NivelArea = Literal["Sólido", "En desarrollo", "Por reforzar"]
ObjetivoPregunta = Literal["cubierta", "brecha", "proyecto"]
OrigenRespuesta = Literal["voz", "texto"]
AiMode = Literal["real", "mock"]


# --------------------------------------------------------------------------
# 1. Hechos (memoria de trabajo del sistema experto)
# --------------------------------------------------------------------------
class Formacion(BaseModel):
    carrera: str | None = None
    institucion: str | None = None
    estatus: str | None = None  # "estudiante", "pasante", "titulado", texto libre
    anio_egreso: int | None = None


class Habilidad(BaseModel):
    """Hecho verificado: solo entra si la evidencia existe literalmente en el CV."""
    competencia_id: str | None  # None = no catalogado
    termino: str
    evidencia: str  # oración del CV, ≤ 200 caracteres
    verificada: bool = True
    origen: Literal["alias", "llm"]


class Proyecto(BaseModel):
    nombre: str
    descripcion: str = ""
    tecnologias: list[str] = []


class Experiencia(BaseModel):
    rol: str
    organizacion: str = ""
    descripcion: str = ""


class PerfilCV(BaseModel):
    """Hechos del CV ya normalizados y verificados (salida de se.construir_perfil)."""
    texto: str = Field(repr=False)  # solo en memoria; nunca a logs
    nombre: str | None = None
    formacion: Formacion = Formacion()
    habilidades: list[Habilidad] = []
    proyectos: list[Proyecto] = []
    experiencia: list[Experiencia] = []
    idiomas: list[str] = []
    avisos: list[str] = []


class RequisitoVacante(BaseModel):
    id: str  # "REQ01", "REQ02"…
    termino: str
    competencia_id: str | None = None
    tipo: TipoRequisito
    categoria: CategoriaRequisito
    texto_original: str
    vista_previa: VistaPrevia = "sin_cv"


# --------------------------------------------------------------------------
# 2. Salidas del LLM (se pasan como JSON Schema en `format`; temperature=0)
# --------------------------------------------------------------------------
class HabilidadLLM(BaseModel):
    termino: str = Field(max_length=80)
    cita: str = Field(max_length=160, description="Copia EXACTA de un fragmento del CV")


class ExtraccionCV(BaseModel):
    nombre: str | None = None
    carrera: str | None = None
    institucion: str | None = None
    estatus: str | None = None
    anio_egreso: int | None = None
    habilidades: list[HabilidadLLM] = Field(default=[], max_length=30)
    proyectos: list[Proyecto] = Field(default=[], max_length=10)
    experiencia: list[Experiencia] = Field(default=[], max_length=10)
    idiomas: list[str] = Field(default=[], max_length=10)


class RequisitoLLM(BaseModel):
    termino: str = Field(max_length=80)
    tipo: TipoRequisito
    categoria: CategoriaRequisito
    texto_original: str = Field(max_length=300)


class ExtraccionVacante(BaseModel):
    puesto: str | None = None
    empresa: str | None = None
    modalidad: str | None = None
    ubicacion: str | None = None
    acepta_pasantes: bool = False
    requisitos: list[RequisitoLLM] = Field(default=[], max_length=40)

    @field_validator("requisitos", mode="before")
    @classmethod
    def _recortar(cls, v):
        # Un requisito de más no debe tirar toda la extracción y forzar un reintento de ~1 min.
        return v[:40] if isinstance(v, list) else v


class RespuestaModelo(BaseModel):
    texto: str
    codigo: str | None = None
    lenguaje: str | None = None
    archivo: str | None = None


class EvaluacionLLM(BaseModel):
    """Calificación de una respuesta contra la rúbrica cerrada (§3.8)."""
    tema: str = Field(max_length=60)
    conceptos_cubiertos: list[str] = []  # ids de la rúbrica; los inventados se descartan
    correccion: int = Field(ge=0, le=2)
    especificidad: int = Field(ge=0, le=2)
    errores_conceptuales: list[str] = []
    que_estuvo_bien: str
    que_falto: str
    respuesta_modelo: RespuestaModelo


class ResumenLLM(BaseModel):
    resumen: str = Field(max_length=400)


# --------------------------------------------------------------------------
# 3. Contrato REST
# --------------------------------------------------------------------------
class Salud(BaseModel):
    ok: bool
    ai_mode: AiMode
    modelo: str
    modelo_en_gpu: bool | None  # None si no se pudo consultar
    stt: str  # p. ej. "faster-whisper small (cpu, int8)" o "mock"
    tts: str  # p. ej. "piper es_MX-claude-high" o "mock"
    llm_disponible: bool  # Ollama responde (siempre True en mock)
    preguntas: int  # INTERVIEW_QUESTIONS
    ttl_min: int
    max_audio_s: int  # duración máxima de una respuesta por voz
    max_texto: int  # caracteres máximos de una respuesta por texto (2000)


class EstadoSesion(BaseModel):
    """GET /api/sesiones/{id}: para el stepper, las redirecciones y recargar Analizar."""
    expira_en: str
    candidato: CandidatoResumen | None
    vacante: VacanteResumen | None
    texto_vacante: str | None = Field(default=None, repr=False)
    diagnostico_listo: bool
    entrevista: Literal["ninguna", "activa", "interrumpida", "terminada"]
    respondidas: int  # preguntas del plan con al menos una respuesta
    resultados_listos: bool


class SesionCreada(BaseModel):
    session_id: str
    expira_en: str  # ISO 8601


class ArchivoInfo(BaseModel):
    nombre: str
    tamano_kb: int
    paginas: int
    paginas_con_texto: int
    paginas_con_texto_pct: int


class HabilidadResumen(BaseModel):
    termino: str
    competencia_id: str | None
    evidencia: str


class CandidatoResumen(BaseModel):
    archivo: ArchivoInfo
    nombre: str | None
    formacion: Formacion
    habilidades: list[HabilidadResumen]
    avisos: list[str] = []  # solo del CV; los que dependen de la vacante van en VacanteResumen.avisos
    extraccion_parcial: bool = False  # el LLM falló dos veces y solo hubo barrido por alias
    vacante: VacanteResumen | None = None  # vacante guardada recalculada con el SE (sin LLM) si ya existía


class VacanteEntrada(BaseModel):
    texto: str = Field(min_length=1, max_length=8000)


class VacanteResumen(BaseModel):
    puesto: str | None
    empresa: str | None
    modalidad: str | None
    ubicacion: str | None
    referencia: str  # "VAC-{AAAA}-{hash6}"
    caracteres: int
    suficiente: bool  # ≥ 300 caracteres y ≥ 3 requisitos
    acepta_pasantes: bool = False
    requisitos: list[RequisitoVacante]
    avisos: list[str] = []  # CV contra vacante, p. ej. "No se detectaron menciones de Docker ni AWS"; [] sin CV
    extraccion_parcial: bool = False


class Ejemplo(BaseModel):
    cv: CandidatoResumen
    vacante: VacanteResumen
    texto_vacante: str  # para rellenar el textarea


class Conclusion(BaseModel):
    requisito_id: str
    titulo: str
    competencia_id: str | None
    tipo: TipoRequisito
    estado: EstadoCobertura
    fc: float
    chip: ChipConclusion
    evidencia: str | None  # literal del CV (verificada) cuando existe
    explicacion: str
    reglas: list[str]  # ["R02", "R07"]


class Consejo(BaseModel):
    titulo: str
    texto: str
    competencia_id: str | None = None


class PasoTraza(BaseModel):
    orden: int
    regla_id: str
    regla_nombre: str
    si: list[str]
    entonces: str
    fc: float | None = None


class Grados(BaseModel):
    baja: float
    moderada: float
    alta: float


class Concepto(BaseModel):
    id: str
    texto: str


class PreguntaPlan(BaseModel):
    indice: int  # 1..N
    id: str  # f"Q{indice:02d}-{competencia_id.upper()}"
    competencia_id: str  # "proyecto" para la pregunta abierta final
    competencia: str  # nombre legible
    area_id: str | None  # None para "proyecto" (alimenta Comunicación técnica)
    objetivo: ObjetivoPregunta
    evidencia_cv: str | None = None
    guia: str
    conceptos: list[Concepto]
    pregunta_semilla: str  # usada por el modo simulado y como respaldo si el LLM falla


class PlanEntrevista(BaseModel):
    total: int
    preguntas: list[PreguntaPlan]


class Diagnostico(BaseModel):
    fecha: str  # ISO date; el frontend la formatea "17 de noviembre de 2026"
    archivo_cv: str
    candidato: str | None
    vacante: VacanteResumen
    porcentaje: int
    etiqueta: EtiquetaCompat
    grados: Grados
    dictamen: Dictamen
    resumen: str
    resumen_origen: Literal["llm", "plantilla"]
    cumplidos: list[Conclusion]
    faltantes: list[Conclusion]
    consejos: list[Consejo]
    traza: list[PasoTraza]
    formula: str
    plan: PlanEntrevista


class ErrorApi(BaseModel):
    """Cuerpo de todo 4xx/5xx: {"detail": {"codigo": "...", "mensaje": "..."}}."""
    codigo: str
    mensaje: str


# --------------------------------------------------------------------------
# 4. Registro de la entrevista y resultados
# --------------------------------------------------------------------------
class Palabra(BaseModel):
    texto: str
    inicio: float  # s, relativo al inicio del audio de esa respuesta
    fin: float


class RespuestaRegistrada(BaseModel):
    """Una intervención del candidato (en memoria). Si hubo repregunta, hay dos por pregunta."""
    pregunta_id: str
    es_repregunta: bool
    texto_reclutador: str  # lo que dijo el reclutador antes de esta respuesta
    texto: str = Field(repr=False)
    origen: OrigenRespuesta
    palabras: list[Palabra] = []  # solo voz
    t: float  # s desde el inicio de la entrevista


class EncabezadoResultados(BaseModel):
    puesto: str | None
    empresa: str | None
    fecha: str
    duracion_min: int
    candidato: str | None


class CompatResultados(BaseModel):
    porcentaje: int
    cumplidos_n: int
    total_n: int
    nota: str


class DesempenoResultados(BaseModel):
    puntaje: int
    preguntas_n: int
    resumen: str
    resumen_origen: Literal["llm", "plantilla"]


class AreaResultado(BaseModel):
    id: str  # "comunicacion" para Comunicación técnica
    nombre: str
    descripcion: str
    puntaje: int
    nivel: NivelArea


class PreguntaResultado(BaseModel):
    indice: int
    id: str
    tema: str
    nivel: NivelPregunta
    puntaje: int
    pregunta: str
    repregunta: str | None  # texto de la repregunta, si la hubo
    extracto_respuesta: str
    que_estuvo_bien: str
    que_falto: str
    respuesta_modelo: RespuestaModelo | None
    conceptos_cubiertos: list[Concepto]
    conceptos_faltantes: list[Concepto]
    sin_respuesta: bool
    evaluacion_origen: Literal["llm", "simulada", "ninguna"]  # "simulada" = mock o respaldo por alias


class PausaLarga(BaseModel):
    pregunta_indice: int
    duracion_s: float
    antes_de_responder: bool


class MuletillaConteo(BaseModel):
    texto: str
    veces: int


class Habla(BaseModel):
    """None en Resultados si no hubo respuestas por voz."""
    ppm: int
    rango_ideal: str = "110–160 ppm"
    ritmo_nota: str  # "Ritmo dentro del rango ideal", "Ritmo rápido…"
    muletillas_total: int
    muletillas_por_min: float
    muletillas_nivel: str  # "Frecuencia baja" | "Frecuencia moderada" | "Frecuencia alta"
    muletillas_top: list[MuletillaConteo]
    pausas_largas: int
    pausas_en_preguntas: list[int]
    detalle_pausas: list[PausaLarga] = []
    respuestas_voz_n: int
    respuestas_texto_n: int  # > 0 ⇒ aviso "Algunas respuestas fueron por texto y no cuentan aquí"
    recomendacion: str


class BrechaPlan(BaseModel):
    competencia: str
    tipo: Literal["obligatorio", "deseable", "por_reforzar"]
    accion: str
    mini_proyecto: str


AVISO_IA = (
    "Evaluación generada por un modelo de IA local. Úsala como referencia para practicar, "
    "no como calificación definitiva."
)


class Resultados(BaseModel):
    encabezado: EncabezadoResultados
    compatibilidad: CompatResultados
    desempeno: DesempenoResultados
    areas: list[AreaResultado]
    preguntas: list[PreguntaResultado]
    habla: Habla | None
    plan_brechas: list[BrechaPlan]  # todas; la vista muestra 3, el PDF todas
    aviso_ia: str = AVISO_IA


class EvaluacionProgreso(BaseModel):
    tipo: Literal["progreso"] = "progreso"
    actual: int
    total: int


class EvaluacionFin(BaseModel):
    tipo: Literal["resultado"] = "resultado"
    datos: Resultados


class EvaluacionError(BaseModel):
    """Error a mitad del stream NDJSON (p. ej. Ollama cayó y no hubo respaldo posible)."""
    tipo: Literal["error"] = "error"
    codigo: str
    mensaje: str


# --------------------------------------------------------------------------
# 5. Mensajes WebSocket (/ws/sesiones/{id}/entrevista)
# --------------------------------------------------------------------------
# Cliente → servidor (además de frames binarios de audio webm/ogg ≤ MAX_AUDIO_MB)
class WsStart(BaseModel):
    """`nueva` borra respuestas y resultados (Repetir entrevista); `reanudar` sigue desde la
    primera pregunta sin respuesta (recarga o reconexión). Sin entrevista previa son iguales."""
    type: Literal["start"]
    modo: Literal["nueva", "reanudar"] = "reanudar"


class WsTextAnswer(BaseModel):
    type: Literal["text_answer"]
    text: str = Field(min_length=1, max_length=2000)


class WsEnd(BaseModel):
    type: Literal["end"]


WsCliente = Annotated[WsStart | WsTextAnswer | WsEnd, Field(discriminator="type")]


# Servidor → cliente
class WsSesion(BaseModel):
    type: Literal["sesion"] = "sesion"
    total: int
    modo: AiMode
    modelo: str
    candidato: str | None
    puesto: str | None
    empresa: str | None
    indice_inicial: int  # 1 salvo al reanudar
    # t=0 de todos los campos `t` = envío de este mensaje (en reanudar, se conserva el t=0 original)


class WsPregunta(BaseModel):
    type: Literal["pregunta"] = "pregunta"
    indice: int
    total: int
    id: str
    competencia: str
    guia: str
    pregunta_semilla: str  # respaldo para la tarjeta si el LLM falla
    es_repregunta: bool  # en la repregunta, `indice` e `id` no cambian


class WsEstado(BaseModel):
    type: Literal["estado"] = "estado"
    valor: Literal["reclutador_hablando", "transcribiendo", "pensando"]


class WsTextoReclutador(BaseModel):
    """Va seguido de UN frame binario WAV con el audio de esta oración."""
    type: Literal["texto_reclutador"] = "texto_reclutador"
    seq: int  # consecutivo por entrevista
    texto: str
    t: float
    con_audio: bool  # False si falló el TTS de esta oración: NO sigue frame binario


class WsTranscripcion(BaseModel):
    type: Literal["transcripcion"] = "transcripcion"
    texto: str
    t: float  # inicio de la respuesta = recepción − duracion_s
    duracion_s: float | None  # None en texto
    origen: OrigenRespuesta


class WsLatencias(BaseModel):
    type: Literal["latencias"] = "latencias"
    stt_s: float | None  # None en respuestas por texto
    llm_primera_oracion_s: float
    tts_s: float  # TTS de la primera oración


class WsFinTurno(BaseModel):
    type: Literal["fin_turno"] = "fin_turno"


class WsFinEntrevista(BaseModel):
    type: Literal["fin_entrevista"] = "fin_entrevista"
    motivo: Literal["completada", "terminada_por_usuario"]
    respondidas: int  # preguntas del plan con al menos una respuesta


class WsError(BaseModel):
    """`sigue_fin_turno=True` ⇒ el servidor manda `fin_turno` a continuación y el cliente vuelve
    a "esperando respuesta". False ⇒ el estado del servidor no cambió (mensaje rechazado)."""
    type: Literal["error"] = "error"
    codigo: Literal[
        "sin_voz", "audio_grande", "audio_largo", "texto_invalido", "no_iniciada", "ya_iniciada",
        "ocupado", "llm_no_disponible", "stt_fallo", "tts_fallo", "mensaje_invalido", "interno",
    ]
    mensaje: str
    sigue_fin_turno: bool


CandidatoResumen.model_rebuild()
EstadoSesion.model_rebuild()
