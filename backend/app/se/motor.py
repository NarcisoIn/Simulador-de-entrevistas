"""Motor de inferencia propio: encadenamiento hacia adelante con agenda (§3.5).

Ciclo reconocer → resolver conflictos → actuar, hasta el punto fijo (agenda vacía):

  1. Reconocer: cada regla evalúa su condición sobre la memoria de trabajo y devuelve sus
     ligaduras (instancias). Una activación es el par (regla, ligadura).
  2. Refracción: se descartan las activaciones ya disparadas; la clave es (regla.id,
     ligadura.clave), y la clave suele ser el id del requisito. Cada par se dispara una vez.
  3. Resolución de conflictos: gana la mayor prioridad (salience); en empate, el id de regla
     y luego la clave, en orden lexicográfico. Así el resultado es determinista.
  4. Actuar: la acción devuelve hechos nuevos, que se afirman en la memoria, y el disparo
     queda en la traza como un `PasoTraza` generado desde la plantilla de la regla.

Como la agenda se recalcula en cada ciclo, la prioridad estratifica el razonamiento: R07
(combinar) solo se dispara cuando ya no queda evidencia (R01–R06) por agregar a ningún requisito.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

from app.modelos import PasoTraza

from .hechos import MemoriaTrabajo

MAX_CICLOS = 10_000


@dataclass(frozen=True)
class Ligadura:
    clave: str  # para la refracción; normalmente el id del requisito
    datos: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)


@dataclass(frozen=True)
class Regla:
    id: str
    nombre: str
    prioridad: int
    condicion: Callable[[MemoriaTrabajo], list[Ligadura]]
    accion: Callable[[MemoriaTrabajo, Ligadura], list[object]]
    plantilla_si: tuple[str, ...]  # cada cadena se formatea con ligadura.datos
    plantilla_entonces: str

    def explicar(self, orden: int, lig: Ligadura) -> PasoTraza:
        d = lig.datos
        si = [p.format(**d) for p in self.plantilla_si if not p.startswith("?") ]
        # Las líneas opcionales empiezan con "?clave:" y solo aparecen si d[clave] es verdadero
        for p in self.plantilla_si:
            if p.startswith("?"):
                clave, texto = p[1:].split(":", 1)
                if d.get(clave):
                    si.append(texto.format(**d))
        return PasoTraza(orden=orden, regla_id=self.id, regla_nombre=self.nombre, si=si,
                         entonces=self.plantilla_entonces.format(**d), fc=d.get("fc"))


def ejecutar(memoria: MemoriaTrabajo, reglas: list[Regla]) -> list[PasoTraza]:
    """Corre el motor hasta el punto fijo y devuelve la traza de disparos."""
    disparadas: set[tuple[str, str]] = set()
    traza: list[PasoTraza] = []
    for _ in range(MAX_CICLOS):
        agenda = [(r, lig) for r in reglas for lig in r.condicion(memoria)
                  if (r.id, lig.clave) not in disparadas]
        if not agenda:
            return traza
        regla, lig = min(agenda, key=lambda a: (-a[0].prioridad, a[0].id, a[1].clave))
        disparadas.add((regla.id, lig.clave))
        for hecho in regla.accion(memoria, lig):
            memoria.afirmar(hecho)
        traza.append(regla.explicar(len(traza) + 1, lig))
    raise RuntimeError("el motor no alcanzó el punto fijo")  # pragma: no cover


# ---- incertidumbre --------------------------------------------------------------------
def combinar_fc(fcs: list[float]) -> float:
    """Combinación MYCIN de evidencias positivas: fc = fc1 + fc2·(1 − fc1), con tope 1.0.
    Es conmutativa y asociativa, así que el orden no altera el resultado."""
    total = 0.0
    for fc in fcs:
        total = total + fc * (1 - total)
    return round(min(total, 1.0), 4)


def redondear(x: float) -> int:
    """Redondeo aritmético (0.5 hacia arriba). `round()` de Python redondea al par (round(2.5)=2),
    lo que sería difícil de explicar en la defensa."""
    return int(math.floor(x + 0.5 + 1e-9))


PESOS = {"obligatorio": 2, "deseable": 1}


def porcentaje(terminos: list[tuple[str, float]]) -> int:
    """round(100 · Σ wᵣ·fcᵣ / Σ wᵣ), con w = 2 (obligatorio) y 1 (deseable). Sin requisitos ⇒ 0."""
    sw = sum(PESOS[t] for t, _ in terminos)
    if sw == 0:
        return 0
    return redondear(100 * sum(PESOS[t] * fc for t, fc in terminos) / sw)
