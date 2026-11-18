"""Módulo de explicación (§3.6).

Los `PasoTraza` se generan en el motor a partir de la plantilla de cada regla
(`Regla.explicar`). Aquí viven las piezas de texto compartidas: la fórmula del porcentaje con
los números sustituidos y los grados difusos, y la unión natural de listas en español.
"""
from __future__ import annotations

from app.modelos import Grados

from .motor import PESOS


def lista_natural(items: list[str], conj: str = "y") -> str:
    """["a"] → "a"; ["a", "b"] → "a y b"; ["a", "b", "c"] → "a, b y c"."""
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + f" {conj} " + items[-1]


def formula_porcentaje(terminos: list[tuple[str, float]], porcentaje: int, grados: Grados,
                       etiqueta: str) -> str:
    """Ej.: "Porcentaje = round(100 · Σ wᵣ·fcᵣ / Σ wᵣ) = round(100 · (2·1.00 + 1·0.00) / 3)
    = round(100 · 2.00 / 3) = 67 %. w = 2 obligatorio, 1 deseable. Grados difusos: Baja 0.00,
    Moderada 0.87, Alta 0.13 ⇒ Moderada."""
    sw = sum(PESOS[t] for t, _ in terminos)
    if sw == 0:
        return "La vacante no tiene requisitos detectados: porcentaje = 0 %."
    num = sum(PESOS[t] * fc for t, fc in terminos)
    sumandos = " + ".join(f"{PESOS[t]}·{fc:.2f}" for t, fc in terminos) or "0"
    return (f"Porcentaje = round(100 · Σ wᵣ·fcᵣ / Σ wᵣ) = round(100 · ({sumandos}) / {sw}) "
            f"= round(100 · {num:.2f} / {sw}) = {porcentaje} %. "
            f"w = 2 obligatorio, 1 deseable. "
            f"Grados difusos: Baja {grados.baja:.2f}, Moderada {grados.moderada:.2f}, "
            f"Alta {grados.alta:.2f} ⇒ {etiqueta}.")
