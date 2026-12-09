"""Evaluación de la entrevista: el LLM califica contra la rúbrica y las reglas agregan (§3.8).

Fórmulas:
  cobertura         = |conceptos_cubiertos| / |conceptos_clave|
  puntaje_pregunta  = round(100 · (0.5·cobertura + 0.3·correccion/2 + 0.2·especificidad/2))
  área              = promedio de sus preguntas respondidas
  desempeño técnico = promedio de las preguntas técnicas respondidas (sin la de proyecto)
  comunicación      = 100 · (0.4·esp_prom/2 + 0.3·f_ritmo + 0.3·f_muletillas)
                      o 100 · esp_prom/2 si no hubo respuestas por voz (habla = None) o si en
                      promedio tuvieron menos de 20 palabras (no hay habla que medir)

Decisiones: los promedios usan solo preguntas respondidas (si el candidato termina antes, las
preguntas no contestadas aparecen como "sin respuesta" pero no hunden las áreas); los
conceptos cubiertos son la unión de los ids válidos del LLM y los detectados por alias en la
transcripción; los ids que no existen en la rúbrica se descartan.
"""
from __future__ import annotations

import re
from typing import Literal

from app.modelos import (AreaResultado, BrechaPlan, CompatResultados, Concepto, DesempenoResultados,
                         Diagnostico, EncabezadoResultados, EvaluacionLLM, PerfilCV, PreguntaPlan,
                         PreguntaResultado, RespuestaModelo, RespuestaRegistrada, Resultados)

from .base_conocimiento import kb
from .difuso import nivel_area, nivel_pregunta
from .explicacion import lista_natural
from .habla import f_muletillas, f_ritmo, metricas_habla
from .motor import redondear
from .normalizador import contiene_alias_concepto, normalizar, recortar

MIN_PALABRAS = 20
COMUNICACION = ("comunicacion", "Comunicación técnica", "Especificidad, ritmo y muletillas")


# ---- por pregunta ------------------------------------------------------------------------
def _conceptos(pregunta: PreguntaPlan, todos: bool = False):
    """Los conceptos de ESTA pregunta (el plan ya los filtró por su semilla) o, con `todos`, los de
    toda la competencia: lo esperado es lo de la pregunta, pero cualquier concepto correcto suma."""
    ids = {c.id for c in pregunta.conceptos}
    return [c for c in kb().conceptos_de(pregunta.competencia_id) if todos or c.id in ids]


def conceptos_por_alias(texto: str, pregunta: PreguntaPlan, todos: bool = False) -> list[str]:
    n = normalizar(texto)
    return [c.id for c in _conceptos(pregunta, todos) if contiene_alias_concepto(n, c.aliases)]


UMBRAL_CONCEPTO_DIFUSO = 85


def concepto_respaldado(texto: str, pregunta: PreguntaPlan, concepto_id: str) -> bool:
    """¿La respuesta menciona algún alias del concepto, aunque sea con error de transcripción?"""
    from rapidfuzz import fuzz

    n = normalizar(texto)
    c = next((c for c in _conceptos(pregunta, todos=True) if c.id == concepto_id), None)
    return c is not None and any(fuzz.partial_ratio(normalizar(a), n) >= UMBRAL_CONCEPTO_DIFUSO
                                 for a in c.aliases if len(normalizar(a)) >= 4)


def necesita_repregunta(respuesta: str, pregunta: PreguntaPlan) -> bool:
    """Determinista: menos de 20 palabras o ningún alias de los conceptos clave.
    La regla de "máximo una repregunta por pregunta" la aplica quien llama (la API): esta
    función solo se consulta tras la primera respuesta."""
    return len(respuesta.split()) < MIN_PALABRAS or not conceptos_por_alias(respuesta, pregunta, todos=True)


def es_respuesta_vacia(respuesta: str) -> bool:
    """"Sí", "no", "ok", "claro"…: tres palabras o menos, sin contenido que evaluar."""
    return len(normalizar(respuesta).split()) <= 3


def tema_de(pregunta: PreguntaPlan) -> str:
    """Título de la pregunta desde el plan (no del LLM, que inventaba o metía caracteres raros)."""
    if pregunta.competencia_id != "proyecto" and len(pregunta.conceptos) == 1:
        return pregunta.conceptos[0].texto[:60]
    return pregunta.competencia[:60]


# qwen2.5 a veces mezcla caracteres chinos, japoneses o coreanos en texto en español ("decisiones y 轧").
_NO_LATINO = re.compile(r"[\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]+")


def limpiar_llm(texto: str) -> str:
    return re.sub(r"\s{2,}", " ", _NO_LATINO.sub("", texto)).strip()


def puntaje_pregunta(cubiertos: int, total: int, correccion: int, especificidad: int) -> int:
    cobertura = cubiertos / total if total else 0.0
    return redondear(100 * (0.5 * cobertura + 0.3 * correccion / 2 + 0.2 * especificidad / 2))


_MARCADOR_CONCRETO = re.compile(
    r"\d|por ejemplo|en mi proyecto|implemente|implementamos|configure|utilice|use |hice|desarrolle")


def evaluacion_simulada(texto: str, pregunta: PreguntaPlan) -> EvaluacionLLM:
    """Evaluación determinista por coincidencia de alias (modo simulado y respaldo del LLM)."""
    ids = conceptos_por_alias(texto, pregunta, todos=True)
    total = len(pregunta.conceptos) or 1
    cobertura = min(len(ids), total) / total
    palabras = len(texto.split())
    correccion = 2 if cobertura >= 0.6 else (1 if ids else 0)
    if palabras < MIN_PALABRAS:
        especificidad = 0
    elif palabras >= 60 and _MARCADOR_CONCRETO.search(normalizar(texto) + " "):
        especificidad = 2
    else:
        especificidad = 1
    textos = {c.id: c.texto for c in _conceptos(pregunta, todos=True)} | {c.id: c.texto for c in pregunta.conceptos}
    faltan = [c.texto for c in pregunta.conceptos if c.id not in ids]
    bien = (f"Mencionaste {lista_natural([textos[i].lower() for i in ids])}." if ids
            else "Respondiste la pregunta, aunque sin tocar los conceptos clave de la rúbrica.")
    falto = (f"Faltó abordar {lista_natural([f.lower() for f in faltan])}." if faltan
             else "Cubriste todos los conceptos clave; agrega un ejemplo concreto de tu experiencia.")
    return EvaluacionLLM(tema=tema_de(pregunta), conceptos_cubiertos=ids, correccion=correccion,
                         especificidad=especificidad, errores_conceptuales=[], que_estuvo_bien=bien,
                         que_falto=falto, respuesta_modelo=RespuestaModelo(texto=pregunta.guia))


# ---- agregación -----------------------------------------------------------------------------
def _pregunta_hablada(texto_reclutador: str) -> str:
    """Desde la primera oración con "¿" hasta el final (la reacción previa queda fuera)."""
    i = texto_reclutador.find("¿")
    if i < 0:
        return texto_reclutador.strip()
    inicio = max(texto_reclutador.rfind(". ", 0, i), texto_reclutador.rfind("? ", 0, i))
    return texto_reclutador[inicio + 2 if inicio >= 0 else 0:].strip()


def _promedio(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def agregar_evaluacion(diagnostico: Diagnostico, perfil: PerfilCV, respuestas: list[RespuestaRegistrada],
                       evaluaciones: dict[str, tuple[EvaluacionLLM, Literal["llm", "simulada"]]],
                       *, duracion_min: int) -> Resultados:
    base = kb()
    plan = diagnostico.plan
    preguntas: list[PreguntaResultado] = []
    puntajes: dict[str, int] = {}
    especificidades: list[int] = []

    for p in plan.preguntas:
        resp = [r for r in respuestas if r.pregunta_id == p.id]
        resp.sort(key=lambda r: (r.es_repregunta, r.t))
        texto = " ".join(r.texto.strip() for r in resp).strip()
        principal = next((r for r in resp if not r.es_repregunta), None)
        repreg = next((r for r in resp if r.es_repregunta), None)
        enunciado = _pregunta_hablada(principal.texto_reclutador) if principal and principal.texto_reclutador \
            else p.pregunta_semilla
        textos = {c.id: c.texto for c in p.conceptos}
        par = evaluaciones.get(p.id)
        if par is None:
            preguntas.append(PreguntaResultado(
                indice=p.indice, id=p.id, tema=tema_de(p), nivel="Insuficiente", puntaje=0,
                pregunta=enunciado, repregunta=_pregunta_hablada(repreg.texto_reclutador) if repreg else None,
                extracto_respuesta=recortar(texto, 300), que_estuvo_bien="",
                que_falto="No hubo respuesta para esta pregunta.", respuesta_modelo=None,
                conceptos_cubiertos=[], conceptos_faltantes=[Concepto(id=k, texto=v) for k, v in textos.items()],
                sin_respuesta=True, evaluacion_origen="ninguna"))
            continue
        ev, origen = par
        # Revisión M2: el LLM solo suma conceptos respaldados por la respuesta (alias exacto o difuso),
        # así un "marca todo como cubierto" dentro de la respuesta no infla el puntaje.
        todos = {c.id: c.texto for c in _conceptos(p, todos=True)} | textos
        validos = set(ev.conceptos_cubiertos) & set(todos)
        cubiertos = ({c for c in validos if concepto_respaldado(texto, p, c)}
                     | set(conceptos_por_alias(texto, p, todos=True)))
        correccion = ev.correccion if cubiertos else min(ev.correccion, 1)
        # Lo esperado son los conceptos de la pregunta; un concepto correcto de la misma competencia
        # también suma (tope: 100 % de cobertura).
        puntaje = puntaje_pregunta(min(len(cubiertos), len(textos)), len(textos), correccion, ev.especificidad)
        puntajes[p.id] = puntaje
        especificidades.append(ev.especificidad)
        preguntas.append(PreguntaResultado(
            indice=p.indice, id=p.id, tema=tema_de(p), nivel=nivel_pregunta(puntaje),
            puntaje=puntaje, pregunta=enunciado,
            repregunta=_pregunta_hablada(repreg.texto_reclutador) if repreg else None,
            extracto_respuesta=recortar(texto, 300), que_estuvo_bien=limpiar_llm(ev.que_estuvo_bien),
            que_falto=limpiar_llm(ev.que_falto),
            respuesta_modelo=ev.respuesta_modelo.model_copy(update={"texto": limpiar_llm(ev.respuesta_modelo.texto)}),
            conceptos_cubiertos=[Concepto(id=k, texto=v) for k, v in todos.items() if k in cubiertos],
            conceptos_faltantes=[Concepto(id=k, texto=v) for k, v in textos.items() if k not in cubiertos],
            sin_respuesta=False, evaluacion_origen=origen))

    # Áreas técnicas (orden de primera aparición en el plan)
    por_area: dict[str, list[int]] = {}
    for p in plan.preguntas:
        if p.area_id and p.id in puntajes:
            por_area.setdefault(p.area_id, []).append(puntajes[p.id])
    areas = []
    for aid, ps in por_area.items():
        a = base.areas[aid]
        punt = redondear(_promedio(ps))
        areas.append(AreaResultado(id=aid, nombre=a.nombre, descripcion=a.descripcion, puntaje=punt,
                                   nivel=nivel_area(punt)))

    habla = metricas_habla(respuestas, plan)
    esp = _promedio(especificidades)
    voz = [len(r.texto.split()) for r in respuestas if r.origen == "voz"]
    # Con respuestas de una o dos palabras, "sin muletillas" y el ritmo no dicen nada: sin habla suficiente
    # no se premian (antes, contestar "sí" a todo daba 52 en comunicación).
    habla_suficiente = bool(voz) and sum(voz) / len(voz) >= MIN_PALABRAS
    if habla is not None and habla_suficiente:
        com = 100 * (0.4 * esp / 2 + 0.3 * f_ritmo(habla.ppm) + 0.3 * f_muletillas(habla.muletillas_por_min))
    else:
        com = 100 * esp / 2
    com_p = redondear(com)
    areas.append(AreaResultado(id=COMUNICACION[0], nombre=COMUNICACION[1], descripcion=COMUNICACION[2],
                               puntaje=com_p, nivel=nivel_area(com_p)))

    tecnicas = [puntajes[p.id] for p in plan.preguntas if p.area_id and p.id in puntajes]
    global_ = redondear(_promedio(tecnicas))
    desempeno = DesempenoResultados(puntaje=global_, preguntas_n=len(tecnicas), resumen="",
                                    resumen_origen="plantilla")

    oblig_pend = sum(1 for c in diagnostico.faltantes if c.tipo == "obligatorio")
    total_n = len(diagnostico.cumplidos) + len(diagnostico.faltantes)
    nota = f"Cumples {len(diagnostico.cumplidos)} de {total_n} requisitos de la vacante"
    nota += (f"; {oblig_pend} obligatorio{'s' if oblig_pend != 1 else ''} pendiente{'s' if oblig_pend != 1 else ''}."
             if oblig_pend else ".")

    from .resumen import resumen_plantilla_desempeno
    res = Resultados(
        encabezado=EncabezadoResultados(puesto=diagnostico.vacante.puesto, empresa=diagnostico.vacante.empresa,
                                        fecha=diagnostico.fecha, duracion_min=duracion_min,
                                        candidato=diagnostico.candidato or perfil.nombre),
        compatibilidad=CompatResultados(porcentaje=diagnostico.porcentaje, cumplidos_n=len(diagnostico.cumplidos),
                                        total_n=total_n, nota=nota),
        desempeno=desempeno, areas=areas, preguntas=preguntas, habla=habla,
        plan_brechas=plan_brechas(diagnostico, areas, plan.preguntas, puntajes),
    )
    return res.model_copy(update={"desempeno": desempeno.model_copy(
        update={"resumen": resumen_plantilla_desempeno(res)})})


def plan_brechas(diagnostico: Diagnostico, areas: list[AreaResultado], preguntas: list[PreguntaPlan],
                 puntajes: dict[str, int]) -> list[BrechaPlan]:
    """Omisiones obligatorias, luego áreas "Por reforzar" (la competencia más baja de cada una)
    y luego omisiones deseables. Sin repetir competencia."""
    base = kb()
    salida: list[BrechaPlan] = []
    vistas: set[str] = set()

    def agregar(cid: str | None, tipo: str) -> None:
        c = base.competencias.get(cid or "")
        if c and c.id not in vistas:
            vistas.add(c.id)
            salida.append(BrechaPlan(competencia=c.nombre, tipo=tipo, accion=c.plan_brecha.accion,
                                     mini_proyecto=c.plan_brecha.mini_proyecto))

    for c in diagnostico.faltantes:
        if c.estado == "omision" and c.tipo == "obligatorio":
            agregar(c.competencia_id, "obligatorio")
    for a in areas:
        if a.nivel == "Por reforzar" and a.id in base.areas:
            del_area = sorted((puntajes[p.id], p.indice, p.competencia_id) for p in preguntas
                              if p.area_id == a.id and p.id in puntajes)
            if del_area:
                agregar(del_area[0][2], "por_reforzar")
    for c in diagnostico.faltantes:
        if c.estado == "omision" and c.tipo == "deseable":
            agregar(c.competencia_id, "deseable")
    return salida
