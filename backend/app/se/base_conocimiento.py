"""Base de conocimientos: ontología de competencias (§3.2).

Se lee una sola vez desde `conocimiento/competencias.yaml` al importar el paquete y se valida
con Pydantic. Si el YAML está roto, la importación falla con `ErrorBaseConocimiento`: es mejor
no arrancar que razonar con una base inconsistente.

Validaciones:
  - ids únicos (competencias y conceptos dentro de cada competencia);
  - `area`, `implica` y `relacionadas` apuntan a ids existentes;
  - `implica` no tiene ciclos (la red semántica es un grafo dirigido acíclico);
  - cada competencia tiene de 3 a 6 conceptos clave;
  - un alias normalizado pertenece a una sola competencia (si no, el barrido sería ambiguo).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator

RUTA_YAML = Path(__file__).parent / "conocimiento" / "competencias.yaml"


class ErrorBaseConocimiento(ValueError):
    """El YAML de la base de conocimientos no es válido."""


class ConceptoClave(BaseModel):
    id: str
    texto: str
    aliases: list[str] = Field(min_length=1)


class ConsejoEntrevista(BaseModel):
    titulo: str
    texto: str


class PlanBrecha(BaseModel):
    accion: str
    mini_proyecto: str


class Area(BaseModel):
    nombre: str
    descripcion: str


class Competencia(BaseModel):
    id: str
    nombre: str
    etiqueta: str | None = None  # nombre corto para chips y avisos ("Docker", "AWS")
    area: str
    categoria: Literal["tecnico", "formacion", "idioma"] = "tecnico"
    entrevistable: bool = True  # False: no se pregunta en la entrevista (p. ej. formación)
    peso_base: float = Field(gt=0, le=1.0)
    aliases: list[str] = Field(min_length=1)
    alias_estrictos: list[str] = []
    implica: list[str] = []
    relacionadas: list[str] = []
    conceptos_clave: list[ConceptoClave] = Field(min_length=3, max_length=6)
    preguntas_semilla: list[str] = Field(min_length=1)
    guia: str
    consejo_entrevista: ConsejoEntrevista
    plan_brecha: PlanBrecha

    @property
    def nombre_corto(self) -> str:
        return self.etiqueta or self.nombre

    @model_validator(mode="after")
    def _conceptos_unicos(self) -> "Competencia":
        ids = [c.id for c in self.conceptos_clave]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{self.id}: ids de conceptos clave repetidos")
        if self.id in self.implica or self.id in self.relacionadas:
            raise ValueError(f"{self.id}: no puede implicarse ni relacionarse consigo misma")
        return self


class RubricaProyecto(BaseModel):
    """Rúbrica de la pregunta abierta final (no es competencia para R01–R03)."""
    nombre: str
    conceptos_clave: list[ConceptoClave] = Field(min_length=3, max_length=6)
    preguntas_semilla: list[str] = Field(min_length=1)
    guia: str


class BaseConocimiento(BaseModel):
    version: int
    areas: dict[str, Area]
    competencias: dict[str, Competencia]
    proyecto: RubricaProyecto
    habilidades_blandas: list[str] = []

    @model_validator(mode="before")
    @classmethod
    def _lista_a_dict(cls, datos: Any) -> Any:
        if not isinstance(datos, dict):
            raise ValueError("el YAML debe ser un mapeo con version, areas, competencias y proyecto")
        comps = datos.get("competencias")
        if isinstance(comps, list):
            vistos: dict[str, Any] = {}
            for c in comps:
                cid = c.get("id") if isinstance(c, dict) else None
                if cid in vistos:
                    raise ValueError(f"id de competencia repetido: {cid}")
                vistos[cid] = c
            datos = {**datos, "competencias": vistos}
        return datos

    @model_validator(mode="after")
    def _referencias(self) -> "BaseConocimiento":
        ids = set(self.competencias)
        for c in self.competencias.values():
            if c.area not in self.areas:
                raise ValueError(f"{c.id}: área inexistente '{c.area}'")
            for ref in c.implica + c.relacionadas:
                if ref not in ids:
                    raise ValueError(f"{c.id}: referencia a competencia inexistente '{ref}'")
        self._sin_ciclos()
        self._alias_unicos()
        return self

    def _sin_ciclos(self) -> None:
        """DFS con colores (blanco/gris/negro): un arco a un nodo gris es un ciclo."""
        color: dict[str, int] = {k: 0 for k in self.competencias}

        def visitar(n: str, camino: list[str]) -> None:
            color[n] = 1
            for m in self.competencias[n].implica:
                if color[m] == 1:
                    ciclo = " → ".join(camino[camino.index(m):] + [m]) if m in camino else m
                    raise ValueError(f"ciclo en 'implica': {ciclo}")
                if color[m] == 0:
                    visitar(m, camino + [m])
            color[n] = 2

        for k in sorted(self.competencias):
            if color[k] == 0:
                visitar(k, [k])

    def _alias_unicos(self) -> None:
        from .normalizador import normalizar  # import tardío: normalizador no depende de la KB

        duenos: dict[str, str] = {}
        for c in self.competencias.values():
            for a in c.aliases:
                n = normalizar(a)
                if not n:
                    raise ValueError(f"{c.id}: alias vacío tras normalizar ('{a}')")
                if n in duenos and duenos[n] != c.id:
                    raise ValueError(f"alias '{a}' repetido en {duenos[n]} y {c.id}")
                duenos[n] = c.id
            for k in c.conceptos_clave:
                if any(not normalizar(a) for a in k.aliases):
                    raise ValueError(f"{c.id}.{k.id}: alias de concepto vacío tras normalizar")

    # ---- consultas -------------------------------------------------------------
    def implicadas(self, origen: str, max_saltos: int = 2) -> dict[str, list[str]]:
        """Competencias alcanzables por `implica` desde `origen` (BFS, hasta `max_saltos`).

        Devuelve {destino: camino} con el camino más corto, p. ej.
        {"sql": ["sqlalchemy", "sql"]}. El orden de exploración sigue el YAML (determinista).
        """
        caminos: dict[str, list[str]] = {}
        frontera = [[origen]]
        for _ in range(max_saltos):
            nueva = []
            for camino in frontera:
                for m in self.competencias[camino[-1]].implica:
                    if m != origen and m not in caminos:
                        caminos[m] = camino + [m]
                        nueva.append(camino + [m])
            frontera = nueva
        return caminos

    def relacionadas_con(self, cid: str) -> set[str]:
        """Relación transferible SIMÉTRICA (MySQL ~ PostgreSQL vale en ambos sentidos)."""
        directa = set(self.competencias[cid].relacionadas)
        inversa = {k for k, c in self.competencias.items() if cid in c.relacionadas}
        return directa | inversa

    def conceptos_de(self, cid: str) -> list[ConceptoClave]:
        if cid == "proyecto":
            return self.proyecto.conceptos_clave
        c = self.competencias.get(cid)
        return c.conceptos_clave if c else []


def cargar_texto(texto: str) -> BaseConocimiento:
    """Parsea y valida un YAML. Lanza `ErrorBaseConocimiento` con un mensaje legible."""
    try:
        datos = yaml.safe_load(texto)
    except yaml.YAMLError as e:
        raise ErrorBaseConocimiento(f"YAML con sintaxis inválida: {e}") from e
    try:
        return BaseConocimiento.model_validate(datos)
    except ValidationError as e:
        raise ErrorBaseConocimiento(f"base de conocimientos inválida: {e}") from e


def cargar(ruta: Path = RUTA_YAML) -> BaseConocimiento:
    return cargar_texto(ruta.read_text(encoding="utf-8"))


_KB: BaseConocimiento | None = None


def kb() -> BaseConocimiento:
    global _KB
    if _KB is None:
        _KB = cargar()
    return _KB
