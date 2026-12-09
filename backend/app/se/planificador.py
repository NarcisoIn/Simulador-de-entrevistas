"""Planificador de la entrevista: heurística con restricciones (§3.7).

Orden:
  1. Calentamiento: la competencia cubierta por evidencia directa (R01) obligatoria con mayor
     `peso_base` (si no hay, la cubierta o inferida obligatoria de mayor peso; si no, cualquiera).
  2. Se intercalan brechas obligatorias (omisión o parcial) y cubiertas obligatorias,
     empezando por una brecha. Si una lista se agota, sigue la otra.
  3. Brechas deseables y, al final, cubiertas deseables.
  4. Sin repetir competencia mientras haya candidatas; solo competencias catalogadas y
     entrevistables (la formación no se pregunta). Si faltan candidatas para llenar N, se
     repite la secuencia en el mismo orden con la siguiente pregunta semilla NO usada en este plan;
     una competencia sin semillas nuevas se salta. Después se usan las habilidades del CV que la
     vacante no pide. Si aun así no alcanza, el plan queda más corto: nunca se repite una pregunta.
  Cada pregunta se califica solo con los conceptos clave que toca su semilla (`conceptos_de_pregunta`).
  5. Si N ≥ 5, la última pregunta es abierta sobre el proyecto más relevante del CV
     (`competencia_id="proyecto"`), que alimenta "Comunicación técnica".
Si la vacante no tiene competencias catalogadas, se usan las habilidades del CV.

Variación (`azar`): el diagnóstico planea sin azar (reproducible). Cada entrevista nueva vuelve a
planear con un `random.Random`: el peso de cada competencia recibe un ruido de hasta ±JITTER (así
cambian el calentamiento y qué competencias entran cuando hay más candidatas que preguntas, sin que
una deseable pase delante de una obligatoria) y la pregunta semilla se sortea entre las que no se
han usado en la sesión (`evitar`).
Sin ninguna candidata, el plan solo trae la pregunta de proyecto (o queda vacío si N < 5).
"""
from __future__ import annotations

import random
from itertools import zip_longest

from app.modelos import Concepto, Conclusion, PerfilCV, PreguntaPlan, PlanEntrevista

from .base_conocimiento import kb
from .normalizador import contiene_alias_concepto, indice, mapear_termino, normalizar

N_MIN_PROYECTO = 5
JITTER = 0.15  # ruido sobre peso_base (0.4–1.0) en entrevistas nuevas


def _cubierta(c: Conclusion) -> bool:
    return c.estado in ("cubierto", "inferido")


def secuencia(conclusiones: list[Conclusion], azar: random.Random | None = None) -> list[Conclusion]:
    """Orden de competencias sin repetir, según las restricciones 1–3."""
    base = kb()
    vistas: set[str] = set()
    cands: list[tuple[int, Conclusion]] = []
    for i, c in enumerate(conclusiones):
        comp = base.competencias.get(c.competencia_id or "")
        if comp and comp.entrevistable and comp.id not in vistas:
            vistas.add(comp.id)
            cands.append((i, c))

    ruido = {c.competencia_id: (azar.uniform(-JITTER, JITTER) if azar else 0.0) for _, c in cands}

    def ordenar(lista: list[tuple[int, Conclusion]]) -> list[Conclusion]:
        return [c for _, c in sorted(lista, key=lambda t: (
            -(base.competencias[t[1].competencia_id].peso_base + ruido[t[1].competencia_id]), t[0]))]

    cub_obl = ordenar([t for t in cands if _cubierta(t[1]) and t[1].tipo == "obligatorio"])
    bre_obl = ordenar([t for t in cands if not _cubierta(t[1]) and t[1].tipo == "obligatorio"])
    bre_des = ordenar([t for t in cands if not _cubierta(t[1]) and t[1].tipo == "deseable"])
    cub_des = ordenar([t for t in cands if _cubierta(t[1]) and t[1].tipo == "deseable"])

    calentamiento = (next((c for c in cub_obl if c.estado == "cubierto"), None)
                     or (cub_obl[0] if cub_obl else None))
    orden: list[Conclusion] = []
    if calentamiento:
        orden.append(calentamiento)
        cub_obl = [c for c in cub_obl if c is not calentamiento]
    for b, c in zip_longest(bre_obl, cub_obl):
        orden.extend(x for x in (b, c) if x is not None)
    orden.extend(bre_des)
    orden.extend(cub_des)
    return orden


def _desde_perfil(perfil: PerfilCV, azar: random.Random | None = None) -> list[Conclusion]:
    base = kb()
    salida, vistas = [], set()
    for h in perfil.habilidades:
        comp = base.competencias.get(h.competencia_id or "")
        if comp and comp.entrevistable and comp.id not in vistas:
            vistas.add(comp.id)
            salida.append(Conclusion(requisito_id="CV", titulo=comp.nombre, competencia_id=comp.id,
                                     tipo="obligatorio", estado="cubierto", fc=1.0, chip="Cubierto",
                                     evidencia=h.evidencia, explicacion="", reglas=[]))
    return secuencia(salida, azar)


def proyecto_relevante(perfil: PerfilCV, competencias: set[str]):
    """El proyecto con más tecnologías en común con la vacante; en empate, el primero del CV."""
    if not perfil.proyectos:
        return None

    def comunes(p) -> int:
        tecs = {c for t in p.tecnologias if (c := mapear_termino(t))}
        tecs |= set(indice().buscar(f"{p.nombre} {p.descripcion}"))
        return len(tecs & competencias)

    return max(enumerate(perfil.proyectos), key=lambda t: (comunes(t[1]), -t[0]))[1]


def _elegir(semillas: list[str], uso: int, azar: random.Random | None, evitar: set[str],
            en_plan: frozenset[str] | set[str] = frozenset()) -> str | None:
    """Semilla no usada en este plan (obligatorio); entre ellas, mejor una no usada en entrevistas
    anteriores de la sesión (`evitar`, preferencia). None si la competencia ya no tiene semillas."""
    libres = [x for x in semillas if x not in en_plan]
    if not libres:
        return None
    nuevas = [x for x in libres if x not in evitar] or libres
    if azar is None:  # diagnóstico reproducible: la de turno si sigue libre
        turno = semillas[uso % len(semillas)]
        return turno if turno in nuevas else nuevas[0]
    return azar.choice(nuevas)


def _significativas(texto: str) -> set[str]:
    return {w[:6] for w in normalizar(texto).split() if len(w) >= 7}


def conceptos_de_pregunta(comp, semilla: str) -> list:
    """Los conceptos clave que toca la pregunta: los que tienen un alias en ella o comparten una
    palabra importante con su texto ("dependencias" ↔ "Entornos virtuales y dependencias").
    Si la pregunta no toca ninguno, se usan todos los de la competencia."""
    n = normalizar(semilla)
    palabras = _significativas(semilla)
    elegidos = [c for c in comp.conceptos_clave
                if contiene_alias_concepto(n, c.aliases) or _significativas(c.texto) & palabras]
    return elegidos or list(comp.conceptos_clave)


def _pregunta_proyecto(indice_: int, perfil: PerfilCV, competencias: set[str],
                       azar: random.Random | None = None, evitar: set[str] | None = None) -> PreguntaPlan:
    base = kb()
    rub = base.proyecto
    p = proyecto_relevante(perfil, competencias)
    semilla = _elegir(rub.preguntas_semilla, 0, azar, evitar or set())
    evidencia = None
    # Con azar, a veces se usa la rúbrica genérica en vez del proyecto del CV, para no repetir siempre
    if p is not None and (azar is None or azar.random() < 0.5):
        semilla = (f"Cuéntame del proyecto «{p.nombre}»: qué problema resolvía, qué decisiones "
                   "técnicas tomaste y cuál fue tu parte.")
        evidencia = (f"{p.nombre}: {p.descripcion}" if p.descripcion else p.nombre)[:200]
    return PreguntaPlan(indice=indice_, id=f"Q{indice_:02d}-PROYECTO", competencia_id="proyecto",
                        competencia=rub.nombre, area_id=None, objetivo="proyecto", evidencia_cv=evidencia,
                        guia=rub.guia, conceptos=[Concepto(id=c.id, texto=c.texto) for c in rub.conceptos_clave],
                        pregunta_semilla=semilla)


def planificar(conclusiones: list[Conclusion], perfil: PerfilCV, n: int, *,
               azar: random.Random | None = None, evitar: set[str] | None = None) -> PlanEntrevista:
    base = kb()
    evitar = set(evitar or ())
    orden = secuencia(conclusiones, azar)
    vistas = {c.competencia_id for c in orden}
    extra = [c for c in _desde_perfil(perfil, azar) if c.competencia_id not in vistas]
    tecnicas = n - 1 if n >= N_MIN_PROYECTO else n
    preguntas: list[PreguntaPlan] = []
    usos: dict[str, int] = {}
    en_plan: set[str] = set()
    # Primero la vacante (en vueltas, con semillas nuevas); luego las habilidades del CV.
    for grupo in (orden, extra):
        activos = list(grupo)
        while activos and len(preguntas) < tecnicas:
            for c in list(activos):
                if len(preguntas) >= tecnicas:
                    break
                comp = base.competencias[c.competencia_id]
                uso = usos.get(comp.id, 0)
                semilla = _elegir(comp.preguntas_semilla, uso, azar, evitar, en_plan)
                if semilla is None:
                    activos.remove(c)  # sin semillas nuevas: no se repite la pregunta
                    continue
                usos[comp.id] = uso + 1
                en_plan.add(semilla)
                i = len(preguntas) + 1
                preguntas.append(PreguntaPlan(
                    indice=i, id=f"Q{i:02d}-{comp.id.upper()}", competencia_id=comp.id, competencia=comp.nombre,
                    area_id=comp.area, objetivo="cubierta" if _cubierta(c) else "brecha", evidencia_cv=c.evidencia,
                    guia=comp.guia, pregunta_semilla=semilla,
                    conceptos=[Concepto(id=x.id, texto=x.texto) for x in conceptos_de_pregunta(comp, semilla)],
                ))
    evitar |= en_plan
    if n >= N_MIN_PROYECTO:
        comps = {c.competencia_id for c in conclusiones if c.competencia_id}
        preguntas.append(_pregunta_proyecto(len(preguntas) + 1, perfil, comps, azar, evitar))
    return PlanEntrevista(total=len(preguntas), preguntas=preguntas)
