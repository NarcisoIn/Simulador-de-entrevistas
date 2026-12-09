"""Sistema experto: API pública (docs/CONTRATO_API.md §3).

Python puro y determinista, sin red ni disco salvo la lectura del YAML al importar (y el año
actual en la referencia de la vacante). Componentes:

  base_conocimiento  ontología de competencias validada con Pydantic
  normalizador       normalización y barrido por alias
  evidencia          verificación antialucinación de las citas del LLM
  perfil, vacante    adquisición de hechos del CV y de la vacante
  hechos, reglas     memoria de trabajo y reglas de producción R01–R10
  motor              encadenamiento hacia adelante con agenda, refracción y punto fijo; MYCIN
  difuso             etiquetas difusas trapezoidales
  explicacion        traza "SI … ENTONCES …" y fórmula con números sustituidos
  planificador       orden de preguntas y repregunta
  evaluacion, habla  agregación de la evaluación y métricas de habla
"""
from __future__ import annotations

from app.modelos import PerfilCV, VacanteResumen

from .base_conocimiento import BaseConocimiento, ErrorBaseConocimiento, kb
from .evaluacion import (agregar_evaluacion, conceptos_por_alias, evaluacion_simulada,
                         necesita_repregunta, es_respuesta_vacia)
from .habla import metricas_habla
from .inferencia import diagnosticar
from .normalizador import normalizar
from .perfil import barrer_alias, construir_perfil
from .planificador import planificar
from .resumen import resumen_plantilla_diagnostico
from .vacante import resumir_vacante

kb()  # carga y valida el YAML al importar: si está roto, la app no arranca

MAX_TERMINOS_WHISPER = 40


def terminos_whisper(perfil: PerfilCV | None, vacante: VacanteResumen | None) -> list[str]:
    """Términos técnicos para el `initial_prompt` de Whisper: primero los de la vacante, luego
    los del CV; sin repetir y como máximo 40 (el prompt total ronda 200 tokens)."""
    terminos: list[str] = []
    if vacante is not None:
        terminos += [r.termino for r in vacante.requisitos if r.categoria == "tecnico"]
    if perfil is not None:
        terminos += [h.termino for h in perfil.habilidades]
    return list(dict.fromkeys(t for t in terminos if t))[:MAX_TERMINOS_WHISPER]


__all__ = [
    "BaseConocimiento", "ErrorBaseConocimiento", "kb", "normalizar", "barrer_alias", "construir_perfil",
    "resumir_vacante", "terminos_whisper", "diagnosticar", "planificar", "necesita_repregunta", "es_respuesta_vacia",
    "conceptos_por_alias", "evaluacion_simulada", "metricas_habla", "agregar_evaluacion",
    "resumen_plantilla_diagnostico",
]
