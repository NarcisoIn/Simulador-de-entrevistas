"""Evaluación de la entrevista: el LLM califica contra la rúbrica y las reglas agregan (§3.8).

Fórmulas:
  cobertura         = |conceptos_cubiertos| / |conceptos_clave|
  puntaje_pregunta  = round(100 · (0.5·cobertura + 0.3·correccion/2 + 0.2·especificidad/2))
  área              = promedio de sus preguntas respondidas
  desempeño técnico = promedio de las preguntas técnicas respondidas (sin la de proyecto)
  comunicación      = 100 · (0.4·esp_prom/2 + 0.3·f_ritmo + 0.3·f_muletillas)
                      o 100 · esp_prom/2 si no hubo respuestas por voz (habla = None)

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
def conceptos_por_alias(texto: str, pregunta: PreguntaPlan) -> list[str]:
    n = normalizar(texto)
    return [c.id for c in kb().conceptos_de(pregunta.competencia_id) if contiene_alias_concepto(n, c.aliases)]


UMBRAL_CONCEPTO_DIFUSO = 85


def concepto_respaldado(texto: str, pregunta: PreguntaPlan, concepto_id: str) -> bool:
    """¿La respuesta menciona algún alias del concepto, aunque sea con error de transcripción?"""
    from rapidfuzz import fuzz

    n = normalizar(texto)
    c = next((c for c in kb().conceptos_de(pregunta.competencia_id) if c.id == concepto_id), None)
    return c is not None and any(fuzz.partial_ratio(normalizar(a), n) >= UMBRAL_CONCEPTO_DIFUSO
                                 for a in c.aliases if len(normalizar(a)) >= 4)


def necesita_repregunta(respuesta: str, pregunta: PreguntaPlan) -> bool:
    """Determinista: menos de 20 palabras o ningún alias de los conceptos clave.
    La regla de "máximo una repregunta por pregunta" la aplica quien llama (la API): esta
    función solo se consulta tras la primera respuesta."""
    return len(respuesta.split()) < MIN_PALABRAS or not conceptos_por_alias(respuesta, pregunta)


def puntaje_pregunta(cubiertos: int, total: int, correccion: int, especificidad: int) -> int:
    cobertura = cubiertos / total if total else 0.0
    return redondear(100 * (0.5 * cobertura + 0.3 * correccion / 2 + 0.2 * especificidad / 2))


_MARCADOR_CONCRETO = re.compile(
    r"\d|por ejemplo|en mi proyecto|implemente|implementamos|configure|utilice|use |hice|desarrolle")


def evaluacion_simulada(texto: str, pregunta: PreguntaPlan) -> EvaluacionLLM:
    """Evaluación determinista por coincidencia de alias (modo simulado y respaldo del LLM)."""
    ids = conceptos_por_alias(texto, pregunta)
    total = len(pregunta.conceptos) or 1
    cobertura = len(ids) / total
    palabras = len(texto.split())
    correccion = 2 if cobertura >= 0.6 else (1 if ids else 0)
    if palabras < MIN_PALABRAS:
        especificidad = 0
    elif palabras >= 60 and _MARCADOR_CONCRETO.search(normalizar(texto) + " "):
        especificidad = 2
    else:
        especificidad = 1
    textos = {c.id: c.texto for c in pregunta.conceptos}
    faltan = [textos[c.id] for c in pregunta.conceptos if c.id not in ids]
    bien = (f"Mencionaste {lista_natural([textos[i].lower() for i in ids])}." if ids
            else "Respondiste la pregunta, aunque sin tocar los conceptos clave de la rúbrica.")
    falto = (f"Faltó abordar {lista_natural([f.lower() for f in faltan])}." if faltan
             else "Cubriste todos los conceptos clave; agrega un ejemplo concreto de tu experiencia.")
    return EvaluacionLLM(tema=pregunta.competencia[:60], conceptos_cubiertos=ids, correccion=correccion,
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
                indice=p.indice, id=p.id, tema=p.competencia[:60], nivel="Insuficiente", puntaje=0,
                pregunta=enunciado, repregunta=_pregunta_hablada(repreg.texto_reclutador) if repreg else None,
                extracto_respuesta=recortar(texto, 300), que_estuvo_bien="",
                que_falto="No hubo respuesta para esta pregunta.", respuesta_modelo=None,
                conceptos_cubiertos=[], conceptos_faltantes=[Concepto(id=k, texto=v) for k, v in textos.items()],
                sin_respuesta=True, evaluacion_origen="ninguna"))
            continue
        ev, origen = par
        # Revisión M2: el LLM solo suma conceptos respaldados por la respuesta (alias exacto o difuso),
        # así un "marca todo como cubierto" dentro de la respuesta no infla el puntaje.
        validos = set(ev.conceptos_cubiertos) & set(textos)
        cubiertos = {c for c in validos if concepto_respaldado(texto, p, c)} | set(conceptos_por_alias(texto, p))
        correccion = ev.correccion if cubiertos else min(ev.correccion, 1)
        puntaje = puntaje_pregunta(len(cubiertos), len(textos), correccion, ev.especificidad)
        puntajes[p.id] = puntaje
        especificidades.append(ev.especificidad)
        preguntas.append(PreguntaResultado(
            indice=p.indice, id=p.id, tema=(ev.tema or p.competencia)[:60], nivel=nivel_pregunta(puntaje),
            puntaje=puntaje, pregunta=enunciado,
            repregunta=_pregunta_hablada(repreg.texto_reclutador) if repreg else None,
            extracto_respuesta=recortar(texto, 300), que_estuvo_bien=ev.que_estuvo_bien,
            que_falto=ev.que_falto, respuesta_modelo=ev.respuesta_modelo,
            conceptos_cubiertos=[Concepto(id=k, texto=v) for k, v in textos.items() if k in cubiertos],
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
    if habla is not None:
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
