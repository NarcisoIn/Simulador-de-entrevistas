"""Base de hechos (memoria de trabajo) del motor de inferencia (§3.3).

Hechos de entrada: el `PerfilCV` (Habilidad, Formacion, Proyecto, Experiencia) y los
`RequisitoVacante` de la vacante, ambos de `app.modelos`.
Hechos derivados por las reglas: `Cobertura`, `CoberturaFinal`, `Consejo` y `DictamenHecho`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.modelos import Consejo, Grados, PerfilCV, RequisitoVacante

from .base_conocimiento import BaseConocimiento


@dataclass(frozen=True)
class Cobertura:
    """Evidencia parcial de que el CV cubre un requisito, con su factor de certeza."""
    requisito_id: str
    fc: float
    regla_id: str
    evidencia: str | None
    explicacion: str


@dataclass(frozen=True)
class CoberturaFinal:
    requisito_id: str
    fc: float
    estado: str  # cubierto | inferido | parcial | omision
    reglas: tuple[str, ...]
    evidencia: str | None
    explicacion: str


@dataclass(frozen=True)
class DictamenHecho:
    porcentaje: int
    grados: Grados
    etiqueta: str
    dictamen: str
    omisiones_obligatorias: int
    formula: str


@dataclass
class MemoriaTrabajo:
    kb: BaseConocimiento
    perfil: PerfilCV
    requisitos: list[RequisitoVacante]
    acepta_pasantes: bool = False
    coberturas: list[Cobertura] = field(default_factory=list)
    finales: dict[str, CoberturaFinal] = field(default_factory=dict)
    consejos: list[Consejo] = field(default_factory=list)
    dictamen: DictamenHecho | None = None

    def afirmar(self, hecho: object) -> None:
        """Agrega un hecho. `CoberturaFinal` reemplaza a la anterior del mismo requisito."""
        if isinstance(hecho, Cobertura):
            self.coberturas.append(hecho)
        elif isinstance(hecho, CoberturaFinal):
            self.finales[hecho.requisito_id] = hecho
        elif isinstance(hecho, Consejo):
            self.consejos.append(hecho)
        elif isinstance(hecho, DictamenHecho):
            self.dictamen = hecho
        else:  # pragma: no cover - error de programación
            raise TypeError(f"hecho desconocido: {type(hecho).__name__}")

    def coberturas_de(self, requisito_id: str) -> list[Cobertura]:
        return [c for c in self.coberturas if c.requisito_id == requisito_id]

    def requisito(self, requisito_id: str) -> RequisitoVacante:
        return next(r for r in self.requisitos if r.id == requisito_id)

    def titulo(self, r: RequisitoVacante) -> str:
        c = self.kb.competencias.get(r.competencia_id or "")
        return c.nombre if c else r.termino
