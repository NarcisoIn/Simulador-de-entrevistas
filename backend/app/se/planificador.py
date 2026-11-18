"""Planificador de la entrevista: heurística con restricciones (§3.7).

Orden:
  1. Calentamiento: la competencia cubierta por evidencia directa (R01) obligatoria con mayor
     `peso_base` (si no hay, la cubierta o inferida obligatoria de mayor peso; si no, cualquiera).
  2. Se intercalan brechas obligatorias (omisión o parcial) y cubiertas obligatorias,
     empezando por una brecha. Si una lista se agota, sigue la otra.
  3. Brechas deseables y, al final, cubiertas deseables.
  4. Sin repetir competencia mientras haya candidatas; solo competencias catalogadas y
     entrevistables (la formación no se pregunta). Si faltan candidatas para llenar N, se
     repite la secuencia en el mismo orden usando la siguiente pregunta semilla.
  5. Si N ≥ 5, la última pregunta es abierta sobre el proyecto más relevante del CV
     (`competencia_id="proyecto"`), que alimenta "Comunicación técnica".
Si la vacante no tiene competencias catalogadas, se usan las habilidades del CV.
Sin ninguna candidata, el plan solo trae la pregunta de proyecto (o queda vacío si N < 5).
"""
from __future__ import annotations

from itertools import zip_longest

from app.modelos import Concepto, Conclusion, PerfilCV, PreguntaPlan, PlanEntrevista

from .base_conocimiento import kb
from .normalizador import indice, mapear_termino

N_MIN_PROYECTO = 5


def _cubierta(c: Conclusion) -> bool:
    return c.estado in ("cubierto", "inferido")


def secuencia(conclusiones: list[Conclusion]) -> list[Conclusion]:
    """Orden de competencias sin repetir, según las restricciones 1–3."""
    base = kb()
    vistas: set[str] = set()
    cands: list[tuple[int, Conclusion]] = []
    for i, c in enumerate(conclusiones):
        comp = base.competencias.get(c.competencia_id or "")
        if comp and comp.entrevistable and comp.id not in vistas:
            vistas.add(comp.id)
            cands.append((i, c))

    def ordenar(lista: list[tuple[int, Conclusion]]) -> list[Conclusion]:
        return [c for _, c in sorted(lista, key=lambda t: (-base.competencias[t[1].competencia_id].peso_base, t[0]))]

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


def _desde_perfil(perfil: PerfilCV) -> list[Conclusion]:
    base = kb()
    salida, vistas = [], set()
    for h in perfil.habilidades:
        comp = base.competencias.get(h.competencia_id or "")
        if comp and comp.entrevistable and comp.id not in vistas:
            vistas.add(comp.id)
            salida.append(Conclusion(requisito_id="CV", titulo=comp.nombre, competencia_id=comp.id,
                                     tipo="obligatorio", estado="cubierto", fc=1.0, chip="Cubierto",
                                     evidencia=h.evidencia, explicacion="", reglas=[]))
    return secuencia(salida)


def proyecto_relevante(perfil: PerfilCV, competencias: set[str]):
    """El proyecto con más tecnologías en común con la vacante; en empate, el primero del CV."""
    if not perfil.proyectos:
        return None

    def comunes(p) -> int:
        tecs = {c for t in p.tecnologias if (c := mapear_termino(t))}
        tecs |= set(indice().buscar(f"{p.nombre} {p.descripcion}"))
        return len(tecs & competencias)

    return max(enumerate(perfil.proyectos), key=lambda t: (comunes(t[1]), -t[0]))[1]


def _pregunta_proyecto(indice_: int, perfil: PerfilCV, competencias: set[str]) -> PreguntaPlan:
    base = kb()
    rub = base.proyecto
    p = proyecto_relevante(perfil, competencias)
    semilla = rub.preguntas_semilla[0]
    evidencia = None
    if p is not None:
        semilla = (f"Cuéntame del proyecto «{p.nombre}»: qué problema resolvía, qué decisiones "
                   "técnicas tomaste y cuál fue tu parte.")
        evidencia = (f"{p.nombre}: {p.descripcion}" if p.descripcion else p.nombre)[:200]
    return PreguntaPlan(indice=indice_, id=f"Q{indice_:02d}-PROYECTO", competencia_id="proyecto",
                        competencia=rub.nombre, area_id=None, objetivo="proyecto", evidencia_cv=evidencia,
                        guia=rub.guia, conceptos=[Concepto(id=c.id, texto=c.texto) for c in rub.conceptos_clave],
                        pregunta_semilla=semilla)


def planificar(conclusiones: list[Conclusion], perfil: PerfilCV, n: int) -> PlanEntrevista:
    base = kb()
    orden = secuencia(conclusiones) or _desde_perfil(perfil)
    tecnicas = n - 1 if n >= N_MIN_PROYECTO else n
    preguntas: list[PreguntaPlan] = []
    usos: dict[str, int] = {}
    for k in range(tecnicas if orden else 0):
        c = orden[k % len(orden)]
        comp = base.competencias[c.competencia_id]
        uso = usos.get(comp.id, 0)
        usos[comp.id] = uso + 1
        i = len(preguntas) + 1
        preguntas.append(PreguntaPlan(
            indice=i, id=f"Q{i:02d}-{comp.id.upper()}", competencia_id=comp.id, competencia=comp.nombre,
            area_id=comp.area, objetivo="cubierta" if _cubierta(c) else "brecha", evidencia_cv=c.evidencia,
            guia=comp.guia, conceptos=[Concepto(id=x.id, texto=x.texto) for x in comp.conceptos_clave],
            pregunta_semilla=comp.preguntas_semilla[uso % len(comp.preguntas_semilla)],
        ))
    if n >= N_MIN_PROYECTO:
        comps = {c.competencia_id for c in conclusiones if c.competencia_id}
        preguntas.append(_pregunta_proyecto(len(preguntas) + 1, perfil, comps))
    return PlanEntrevista(total=len(preguntas), preguntas=preguntas)
