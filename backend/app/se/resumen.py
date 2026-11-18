"""Plantillas de resumen (respaldo cuando el LLM no redacta el resumen). Solo usan cifras ya
calculadas por el sistema experto."""
from __future__ import annotations

from app.modelos import Diagnostico, Resultados

from .base_conocimiento import kb
from .explicacion import lista_natural


def _corto(c) -> str:
    comp = kb().competencias.get(c.competencia_id or "")
    return comp.nombre_corto if comp else c.titulo


def resumen_plantilla_diagnostico(d: Diagnostico) -> str:
    total = len(d.cumplidos) + len(d.faltantes)
    texto = (f"Tu perfil cubre {len(d.cumplidos)} de {total} requisitos de la vacante "
             f"({d.porcentaje} %, compatibilidad {d.etiqueta.lower()}).")
    oblig = [_corto(c) for c in d.faltantes if c.tipo == "obligatorio"]
    deseab = [_corto(c) for c in d.faltantes if c.tipo == "deseable"]
    if oblig:
        texto += f" La brecha principal está en {lista_natural(oblig[:3])}"
        texto += f"; también conviene reforzar {lista_natural(deseab[:2])}." if deseab else "."
    elif deseab:
        texto += f" Cumples lo obligatorio; como plus podrías reforzar {lista_natural(deseab[:3])}."
    else:
        texto += " No se detectaron brechas frente a los requisitos."
    return texto


def resumen_plantilla_desempeno(r: Resultados) -> str:
    d = r.desempeno
    if d.preguntas_n == 0:
        return "No hubo respuestas técnicas para evaluar."
    texto = f"Promedio técnico de {d.puntaje}/100 en {d.preguntas_n} preguntas."
    tecnicas = [a for a in r.areas if a.id != "comunicacion"]
    if len(tecnicas) >= 2:
        mejor = max(tecnicas, key=lambda a: a.puntaje)
        peor = min(tecnicas, key=lambda a: a.puntaje)
        if mejor.puntaje != peor.puntaje:
            texto += f" Tu punto más fuerte fue «{mejor.nombre}» y el área por reforzar, «{peor.nombre}»."
    return texto
