"""Acceso único al sistema experto: `from app.ia.se_puente import se`.

Usa `app.se` (API pública de CONTRATO_API.md §3). Solo cae al stub local si el paquete o su API
todavía no existen; si existe y falla al cargar (p. ej. YAML inválido), el error se propaga y la app
no arranca. `SE_STUB=1` fuerza el stub (solo para desarrollo en paralelo).
"""
from __future__ import annotations

import logging
import os
from types import ModuleType

log = logging.getLogger("simulador.se")

API = (
    "barrer_alias", "construir_perfil", "resumir_vacante", "terminos_whisper", "diagnosticar",
    "necesita_repregunta", "evaluacion_simulada", "metricas_habla", "agregar_evaluacion",
)


def _cargar() -> tuple[ModuleType, bool]:
    if os.getenv("SE_STUB") != "1":
        try:
            from app import se as real
        except ModuleNotFoundError as exc:
            if exc.name not in ("app.se",):
                raise
            real = None
        if real is not None and all(hasattr(real, n) for n in API):
            return real, True
        log.warning("app.se no expone la API pública todavía; se usa el STUB")
    from app.ia import se_stub
    return se_stub, False


se, SE_REAL = _cargar()
