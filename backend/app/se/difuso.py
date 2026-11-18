"""Lógica difusa con funciones de pertenencia trapezoidales (§3.5).

La etiqueta es la de mayor grado de pertenencia. En empate (p. ej. 42.5 → Baja 0.5 y
Moderada 0.5) gana la etiqueta SUPERIOR: decisión documentada, a favor del candidato.
"""
from __future__ import annotations

from app.modelos import Grados

COMPATIBILIDAD = {
    "Baja": (0, 0, 35, 50),
    "Moderada": (35, 50, 65, 80),
    "Alta": (65, 80, 100, 100),
}
# Mismos trapecios para preguntas (Insuficiente/Parcial/Sólida) y áreas (Por reforzar/…/Sólido)
DESEMPENO = ((0, 0, 45, 60), (45, 60, 70, 80), (70, 80, 100, 100))
NIVELES_PREGUNTA = ("Insuficiente", "Parcial", "Sólida")
NIVELES_AREA = ("Por reforzar", "En desarrollo", "Sólido")


def trap(x: float, a: float, b: float, c: float, d: float) -> float:
    """Trapecio (a, b, c, d): 0 fuera de [a, d], 1 en [b, c], lineal en los flancos.
    Con a == b (hombro izquierdo) o c == d (hombro derecho) el flanco desaparece."""
    if b <= x <= c:
        return 1.0
    if x <= a or x >= d:
        return 0.0
    if x < b:
        return (x - a) / (b - a)
    return (d - x) / (d - c)


def _mejor(grados: list[float], etiquetas: tuple[str, ...]) -> str:
    # max sobre (grado, índice): en empate gana la etiqueta de índice mayor (la superior)
    return etiquetas[max(range(len(grados)), key=lambda i: (grados[i], i))]


def grados_compatibilidad(porcentaje: float) -> Grados:
    g = {k: round(trap(porcentaje, *v), 2) for k, v in COMPATIBILIDAD.items()}
    return Grados(baja=g["Baja"], moderada=g["Moderada"], alta=g["Alta"])


def etiqueta_compatibilidad(porcentaje: float) -> str:
    g = grados_compatibilidad(porcentaje)
    return _mejor([g.baja, g.moderada, g.alta], ("Baja", "Moderada", "Alta"))


def grados_desempeno(puntaje: float) -> list[float]:
    return [round(trap(puntaje, *t), 2) for t in DESEMPENO]


def nivel_pregunta(puntaje: float) -> str:
    return _mejor(grados_desempeno(puntaje), NIVELES_PREGUNTA)


def nivel_area(puntaje: float) -> str:
    return _mejor(grados_desempeno(puntaje), NIVELES_AREA)
