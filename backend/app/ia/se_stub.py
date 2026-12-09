"""STUB temporal del sistema experto con las firmas de CONTRATO_API.md §3.

Solo se usa mientras `app/se/__init__.py` no exponga la API pública (ver app/ia/se_puente.py).
Es deliberadamente simple: no implementa el motor de reglas real.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date
from typing import Literal

from app.modelos import (
    AreaResultado, CompatResultados, Concepto, Conclusion, DesempenoResultados, Diagnostico,
    EncabezadoResultados, EvaluacionLLM, ExtraccionCV, ExtraccionVacante, Formacion, Grados,
    Habilidad, Habla, PerfilCV, PlanEntrevista, PreguntaPlan, PreguntaResultado, RequisitoVacante,
    RespuestaModelo, RespuestaRegistrada, Resultados, VacanteResumen,
)

_KB = {
    "python": ("Python", ["python"]),
    "fastapi": ("FastAPI", ["fastapi"]),
    "pytest": ("Pruebas automatizadas con pytest", ["pytest", "pruebas unitarias"]),
    "docker": ("Docker", ["docker"]),
    "postgresql": ("PostgreSQL", ["postgresql", "postgres"]),
    "sql": ("SQL", ["sql"]),
    "git": ("Git", ["git", "github"]),
    "linux": ("Linux", ["linux", "ubuntu"]),
    "javascript": ("JavaScript", ["javascript"]),
    "aws": ("AWS", ["aws"]),
}
_CONCEPTOS = [Concepto(id="definicion", texto="Explica el concepto"),
              Concepto(id="ejemplo", texto="Da un ejemplo concreto"),
              Concepto(id="practica", texto="Menciona buenas prácticas")]
_ALIAS_CONCEPTOS = {"definicion": ["es", "sirve"], "ejemplo": ["ejemplo", "proyecto"],
                    "practica": ["prueba", "valid", "seguridad"]}


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip()


def _oraciones(texto: str) -> list[str]:
    return [o.strip() for o in re.split(r"(?<=[.!?])\s+|\n+", texto) if o.strip()]


def barrer_alias(texto: str) -> list[Habilidad]:
    out: list[Habilidad] = []
    oraciones = _oraciones(texto)
    for cid, (nombre, aliases) in _KB.items():
        for o in oraciones:
            on = normalizar(o)
            if any(re.search(rf"(?<![\w]){re.escape(a)}(?![\w])", on) for a in aliases):
                out.append(Habilidad(competencia_id=cid, termino=nombre, evidencia=o[:200], origen="alias"))
                break
    return out


def construir_perfil(texto_cv: str, ext: ExtraccionCV | None) -> PerfilCV:
    habs = barrer_alias(texto_cv)
    ext = ext or ExtraccionCV()
    return PerfilCV(texto=texto_cv, nombre=ext.nombre,
                    formacion=Formacion(carrera=ext.carrera, institucion=ext.institucion,
                                        estatus=ext.estatus, anio_egreso=ext.anio_egreso),
                    habilidades=habs, proyectos=ext.proyectos, experiencia=ext.experiencia,
                    idiomas=ext.idiomas)


def resumir_vacante(texto: str, ext: ExtraccionVacante | None, perfil: PerfilCV | None) -> VacanteResumen:
    tiene = {h.competencia_id for h in perfil.habilidades} if perfil else set()
    reqs = []
    for i, h in enumerate(barrer_alias(texto), 1):
        vp = "sin_cv" if perfil is None else ("cumple" if h.competencia_id in tiene else "falta")
        reqs.append(RequisitoVacante(id=f"REQ{i:02d}", termino=h.termino, competencia_id=h.competencia_id,
                                     tipo="obligatorio", categoria="tecnico", texto_original=h.evidencia,
                                     vista_previa=vp))
    sha = hashlib.sha256(texto.encode()).hexdigest()[:6]
    ext = ext or ExtraccionVacante()
    return VacanteResumen(puesto=ext.puesto, empresa=ext.empresa, modalidad=ext.modalidad,
                          ubicacion=ext.ubicacion, referencia=f"VAC-{date.today().year}-{sha}",
                          caracteres=len(texto), suficiente=len(texto) >= 300 and len(reqs) >= 3,
                          acepta_pasantes=ext.acepta_pasantes, requisitos=reqs)


def terminos_whisper(perfil: PerfilCV | None, vacante: VacanteResumen | None) -> list[str]:
    t = [h.termino for h in (perfil.habilidades if perfil else [])]
    t += [r.termino for r in (vacante.requisitos if vacante else [])]
    return list(dict.fromkeys(t))


def _pregunta(i: int, cid: str, nombre: str, objetivo) -> PreguntaPlan:
    return PreguntaPlan(indice=i, id=f"Q{i:02d}-{cid.upper()}", competencia_id=cid, competencia=nombre,
                        area_id=None if cid == "proyecto" else "apis", objetivo=objetivo,
                        guia=f"Explica {nombre} con un ejemplo concreto.", conceptos=_CONCEPTOS,
                        pregunta_semilla=f"¿Qué experiencia tienes con {nombre} y cómo lo aplicarías?")


def planificar(conclusiones: list[Conclusion], perfil: PerfilCV, n: int) -> PlanEntrevista:
    cands = [(c.competencia_id, c.titulo, "cubierta" if c.estado in ("cubierto", "inferido") else "brecha")
             for c in conclusiones if c.competencia_id]
    if not cands:
        cands = [("python", "Python", "brecha")]
    m = n - 1 if n >= 5 else n
    preguntas = [_pregunta(i + 1, *cands[i % len(cands)]) for i in range(m)]
    if n >= 5:
        preguntas.append(_pregunta(n, "proyecto", "Proyecto destacado", "proyecto"))
    return PlanEntrevista(total=len(preguntas), preguntas=preguntas)


def diagnosticar(perfil: PerfilCV, vacante: VacanteResumen, *, fecha: str, archivo_cv: str,
                 n_preguntas: int) -> Diagnostico:
    tiene = {h.competencia_id: h for h in perfil.habilidades}
    concl = []
    for r in vacante.requisitos:
        h = tiene.get(r.competencia_id)
        concl.append(Conclusion(requisito_id=r.id, titulo=r.termino, competencia_id=r.competencia_id,
                                tipo=r.tipo, estado="cubierto" if h else "omision", fc=1.0 if h else 0.0,
                                chip="Cubierto" if h else "Obligatorio", evidencia=h.evidencia if h else None,
                                explicacion="stub", reglas=["R01" if h else "R08"]))
    total = len(concl) or 1
    pct = round(100 * sum(c.fc for c in concl) / total)
    etiqueta = "Alta" if pct >= 80 else "Moderada" if pct >= 50 else "Baja"
    d = Diagnostico(fecha=fecha, archivo_cv=archivo_cv, candidato=perfil.nombre, vacante=vacante,
                    porcentaje=pct, etiqueta=etiqueta, grados=Grados(baja=0, moderada=0, alta=0),
                    dictamen="Apta" if etiqueta == "Alta" else "Apta con brechas", resumen="",
                    resumen_origen="plantilla", cumplidos=[c for c in concl if c.fc >= 0.7],
                    faltantes=[c for c in concl if c.fc < 0.7], consejos=[], traza=[],
                    formula=f"round(100 · {sum(c.fc for c in concl):g} / {total}) = {pct}",
                    plan=planificar(concl, perfil, n_preguntas))
    d.resumen = resumen_plantilla_diagnostico(d)
    return d


def resumen_plantilla_diagnostico(d: Diagnostico) -> str:
    return f"Compatibilidad {d.etiqueta.lower()} ({d.porcentaje} %) con {len(d.faltantes)} brechas."


def necesita_repregunta(respuesta: str, pregunta: PreguntaPlan) -> bool:
    return len(respuesta.split()) < 20 or not conceptos_por_alias(respuesta, pregunta)


def es_respuesta_vacia(respuesta: str) -> bool:
    return len(normalizar(respuesta).split()) <= 3


def conceptos_por_alias(texto: str, pregunta: PreguntaPlan) -> list[str]:
    t = normalizar(texto)
    return [c.id for c in pregunta.conceptos if any(a in t for a in _ALIAS_CONCEPTOS.get(c.id, []))]


def evaluacion_simulada(texto: str, pregunta: PreguntaPlan) -> EvaluacionLLM:
    ids = conceptos_por_alias(texto, pregunta)
    return EvaluacionLLM(tema=pregunta.competencia[:60], conceptos_cubiertos=ids,
                         correccion=min(2, len(ids)), especificidad=1 if len(texto.split()) > 30 else 0,
                         que_estuvo_bien="Respuesta registrada.", que_falto="Agrega un ejemplo concreto.",
                         respuesta_modelo=RespuestaModelo(texto=pregunta.guia))


def metricas_habla(respuestas: list[RespuestaRegistrada], plan: PlanEntrevista) -> Habla | None:
    voz = [r for r in respuestas if r.origen == "voz" and r.palabras]
    if not voz:
        return None
    n = sum(len(r.palabras) for r in voz)
    dur = sum(r.palabras[-1].fin - r.palabras[0].inicio for r in voz) or 1
    return Habla(ppm=round(n / (dur / 60)), ritmo_nota="stub", muletillas_total=0, muletillas_por_min=0,
                 muletillas_nivel="Frecuencia baja", muletillas_top=[], pausas_largas=0,
                 pausas_en_preguntas=[], respuestas_voz_n=len(voz),
                 respuestas_texto_n=sum(1 for r in respuestas if r.origen == "texto"), recomendacion="stub")


def agregar_evaluacion(diagnostico: Diagnostico, perfil: PerfilCV, respuestas: list[RespuestaRegistrada],
                       evaluaciones: dict[str, tuple[EvaluacionLLM, Literal["llm", "simulada"]]],
                       *, duracion_min: int) -> Resultados:
    pr = []
    for p in diagnostico.plan.preguntas:
        ev = evaluaciones.get(p.id)
        textos = [r.texto for r in respuestas if r.pregunta_id == p.id]
        if ev:
            e, origen = ev
            punt = round(100 * (0.5 * len(e.conceptos_cubiertos) / max(1, len(p.conceptos))
                                + 0.3 * e.correccion / 2 + 0.2 * e.especificidad / 2))
        else:
            e, origen, punt = None, "ninguna", 0
        pr.append(PreguntaResultado(
            indice=p.indice, id=p.id, tema=e.tema if e else p.competencia,
            nivel="Sólida" if punt >= 75 else "Parcial" if punt >= 55 else "Insuficiente", puntaje=punt,
            pregunta=p.pregunta_semilla, repregunta=None, extracto_respuesta=" ".join(textos)[:200],
            que_estuvo_bien=e.que_estuvo_bien if e else "", que_falto=e.que_falto if e else "",
            respuesta_modelo=e.respuesta_modelo if e else None,
            conceptos_cubiertos=[c for c in p.conceptos if e and c.id in e.conceptos_cubiertos],
            conceptos_faltantes=[c for c in p.conceptos if not (e and c.id in e.conceptos_cubiertos)],
            sin_respuesta=e is None, evaluacion_origen=origen))
    prom = round(sum(x.puntaje for x in pr) / max(1, len(pr)))
    v = diagnostico.vacante
    return Resultados(
        encabezado=EncabezadoResultados(puesto=v.puesto, empresa=v.empresa, fecha=date.today().isoformat(),
                                        duracion_min=duracion_min, candidato=perfil.nombre),
        compatibilidad=CompatResultados(porcentaje=diagnostico.porcentaje,
                                        cumplidos_n=len(diagnostico.cumplidos),
                                        total_n=len(diagnostico.cumplidos) + len(diagnostico.faltantes),
                                        nota="stub"),
        desempeno=DesempenoResultados(puntaje=prom, preguntas_n=len(pr), resumen="stub",
                                      resumen_origen="plantilla"),
        areas=[AreaResultado(id="comunicacion", nombre="Comunicación técnica", descripcion="stub",
                             puntaje=prom, nivel="En desarrollo")],
        preguntas=pr, habla=metricas_habla(respuestas, diagnostico.plan), plan_brechas=[])
