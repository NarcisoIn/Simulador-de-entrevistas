"""Verificación de evidencia: la capa antialucinación (§3.4, paso 4).

Una habilidad propuesta por el LLM solo entra como hecho si:
  1. su cita existe en el CV: `fuzz.partial_ratio(normalizar(cita), normalizar(cv)) ≥ 90`, y
  2. la cita menciona la habilidad (un alias de la competencia o, si no está catalogada, el
     propio término). Esto evita que una cita real se use para "probar" otra cosa.
Si falla, se usa la evidencia del barrido por alias; si tampoco hay, la habilidad se descarta.
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz

from .normalizador import fragmento_con, fragmentos, indice, normalizar, recortar

UMBRAL_CITA = 90


def cita_en_texto(cita: str, texto: str) -> bool:
    nc, nt = normalizar(cita), normalizar(texto)
    if not nc or not nt:
        return False
    return fuzz.partial_ratio(nc, nt) >= UMBRAL_CITA


def cita_menciona(cita: str, termino: str, competencia_id: str | None) -> bool:
    if competencia_id is not None:
        return competencia_id in indice().buscar(cita)
    nt, nc = normalizar(termino), normalizar(cita)
    return bool(nt) and fuzz.partial_ratio(nt, nc) >= UMBRAL_CITA


def fragmento_literal(cita: str, texto_cv: str) -> str:
    """La oración o viñeta ORIGINAL del CV que mejor coincide con la cita. Así la evidencia
    mostrada siempre es literal del CV, aunque el LLM haya alterado un acento o un espacio."""
    nc = normalizar(cita)
    frags = fragmentos(texto_cv)
    mejor = max(frags, key=lambda f: (fuzz.partial_ratio(nc, normalizar(f)), -len(f)))
    return recortar(mejor)


def verificar(termino: str, cita: str, competencia_id: str | None, texto_cv: str,
              coincidencias=None) -> str | None:
    """Devuelve la evidencia aceptada (literal del CV, ≤ 200 caracteres) o None si se descarta."""
    if cita and cita_en_texto(cita, texto_cv) and cita_menciona(cita, termino, competencia_id):
        return fragmento_literal(cita, texto_cv)
    if competencia_id is not None:
        return fragmento_con(texto_cv, competencia_id, coincidencias)
    return fragmento_con_termino(texto_cv, termino)


def fragmento_con_termino(texto_cv: str, termino: str) -> str | None:
    """Habilidad fuera del catálogo con cita mal copiada ("Sistemas Operativos: Kali Linux"): vale si
    el término aparece tal cual (palabra completa) en una oración o viñeta del CV."""
    nt = normalizar(termino)
    if len(nt) < 2:
        return None
    patron = re.compile(r"(?<![a-z0-9])" + re.escape(nt) + r"(?![a-z0-9])")
    mejores = [f for f in fragmentos(texto_cv) if patron.search(normalizar(f))]
    return recortar(min(mejores, key=len)) if mejores else None
