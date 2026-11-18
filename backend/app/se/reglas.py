"""Reglas de producción R01–R10 (§3.5). Cada regla es un objeto `Regla` con id, nombre,
prioridad, condición, acción y plantilla de explicación en español.

Decisiones ante ambigüedades (documentadas para la defensa):
  - R02 y R03 no se activan si el requisito ya tiene evidencia directa (R01, FC 1.00): MYCIN no
    puede subir de 1.0, así que solo agregarían ruido a la traza.
  - R03 usa la relación transferible de forma simétrica (MySQL ~ PostgreSQL y viceversa).
  - R02 y R03 se disparan una vez por requisito (refracción) con la mejor fuente: menos saltos
    y, en empate, la primera habilidad del CV.
  - R04: el FC depende solo de la carrera (afín 1.0, cercana 0.6). Que la vacante acepte
    pasantes no penaliza a un estudiante o pasante; esa condición se muestra en la traza.
  - R05 aplica a requisitos técnicos, de idioma u "otro"; los de formación y experiencia
    tienen sus reglas propias (R04 y R06).
  - R07 también se dispara con una sola cobertura (la combinación es la identidad); así todo
    requisito con evidencia termina con exactamente una `CoberturaFinal`.
  - Estado "cubierto" (≥ 0.7) exige evidencia directa: R01, R04 o R05, porque las tres citan
    un fragmento literal del CV que corresponde al propio requisito.
  - R10: la tabla no define "Alta con 1 omisión obligatoria". Se resuelve de forma monótona:
    Alta nunca queda peor que Moderada, así que Alta con ≤ 1 es "Apta" y con ≥ 2, "Apta con brechas".
"""
from __future__ import annotations

import re

from app.modelos import Consejo, RequisitoVacante

from .difuso import etiqueta_compatibilidad, grados_compatibilidad
from .explicacion import formula_porcentaje, lista_natural
from .hechos import Cobertura, CoberturaFinal, DictamenHecho, MemoriaTrabajo
from .motor import Ligadura, Regla, combinar_fc, porcentaje
from .normalizador import fragmentos, indice, mapear_termino, normalizar, recortar

FC_IMPLICACION = 0.7
FC_TRANSFERIBLE = 0.4
FC_FORMACION_AFIN = 1.0
FC_FORMACION_CERCANA = 0.6
FC_NO_CATALOGADO = 0.8
FC_PROYECTOS = 0.5
UMBRAL_OMISION = 0.3
UMBRAL_CUBIERTO = 0.7
REGLAS_DIRECTAS = {"R01", "R04", "R05"}

CARRERA_AFIN = {"sistemas", "computacion", "computacionales", "computo", "informatica",
                "software", "telematica", "ti", "tic", "tics"}
CARRERA_AFIN_FRASES = ("tecnologias de la informacion",)
CARRERA_CERCANA = {"electronica", "mecatronica", "industrial"}


def _cita(texto: str | None, n: int = 90) -> str:
    if not texto:
        return ""
    return texto if len(texto) <= n else texto[: n - 1].rstrip() + "…"


def _evaluables(mem: MemoriaTrabajo, *categorias_excluidas: str) -> list[RequisitoVacante]:
    return [r for r in mem.requisitos if r.categoria not in categorias_excluidas]


def _tiene_directa(mem: MemoriaTrabajo, rid: str) -> bool:
    return any(c.regla_id == "R01" for c in mem.coberturas_de(rid))


def _etq(mem: MemoriaTrabajo, cid: str) -> str:
    return mem.kb.competencias[cid].nombre_corto


def _base(mem: MemoriaTrabajo, r: RequisitoVacante) -> dict:
    return {"req": r.termino, "tipo": r.tipo, "titulo": mem.titulo(r)}


# ---- R01 Evidencia directa ------------------------------------------------------------
def _c01(mem: MemoriaTrabajo) -> list[Ligadura]:
    ligs = []
    for r in _evaluables(mem, "formacion", "experiencia"):
        if r.competencia_id is None:
            continue
        hab = next((h for h in mem.perfil.habilidades
                    if h.competencia_id == r.competencia_id and h.verificada), None)
        if hab:
            ligs.append(Ligadura(r.id, {**_base(mem, r), "hab": hab.termino,
                                        "evidencia": hab.evidencia, "cita": _cita(hab.evidencia),
                                        "fc": 1.0}))
    return ligs


def _a01(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    d = lig.datos
    return [Cobertura(lig.clave, 1.0, "R01", d["evidencia"], "Tu CV lo menciona directamente.")]


# ---- R02 Implicación semántica -----------------------------------------------------------
def _c02(mem: MemoriaTrabajo) -> list[Ligadura]:
    ligs = []
    for r in _evaluables(mem, "formacion", "experiencia"):
        if r.competencia_id is None or _tiene_directa(mem, r.id):
            continue
        mejor = None
        for i, h in enumerate(mem.perfil.habilidades):
            if h.competencia_id is None or h.competencia_id == r.competencia_id:
                continue
            camino = mem.kb.implicadas(h.competencia_id).get(r.competencia_id)
            if camino and (mejor is None or (len(camino), i) < (len(mejor[1]), mejor[2])):
                mejor = (h, camino, i)
        if mejor:
            h, camino, _ = mejor
            saltos = len(camino) - 1
            cadena = " y ".join(f"{_etq(mem, a)} implica {_etq(mem, b)}"
                                for a, b in zip(camino, camino[1:]))
            ligs.append(Ligadura(r.id, {**_base(mem, r), "fuente": h.termino, "evidencia": h.evidencia,
                                        "cita": _cita(h.evidencia), "cadena": cadena, "saltos": saltos,
                                        "s": "" if saltos == 1 else "s",
                                        "fc": round(FC_IMPLICACION ** saltos, 4)}))
    return ligs


def _a02(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    d = lig.datos
    return [Cobertura(lig.clave, d["fc"], "R02", d["evidencia"],
                      f"Se infiere porque tu CV menciona {d['fuente']} ({d['cadena']}).")]


# ---- R03 Competencia transferible ----------------------------------------------------------
def _c03(mem: MemoriaTrabajo) -> list[Ligadura]:
    ligs = []
    for r in _evaluables(mem, "formacion", "experiencia"):
        if r.competencia_id is None or _tiene_directa(mem, r.id):
            continue
        h = next((h for h in mem.perfil.habilidades if h.competencia_id
                  and h.competencia_id != r.competencia_id
                  and r.competencia_id in mem.kb.relacionadas_con(h.competencia_id)), None)
        if h:
            ligs.append(Ligadura(r.id, {**_base(mem, r), "fuente": h.termino, "evidencia": h.evidencia,
                                        "cita": _cita(h.evidencia),
                                        "destino": _etq(mem, r.competencia_id), "fc": FC_TRANSFERIBLE}))
    return ligs


def _a03(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    d = lig.datos
    return [Cobertura(lig.clave, FC_TRANSFERIBLE, "R03", d["evidencia"],
                      f"Tu experiencia con {d['fuente']} es transferible a {d['destino']}.")]


# ---- R04 Formación afín ------------------------------------------------------------------
def afinidad_carrera(carrera: str | None) -> str | None:
    """'afin', 'cercana' o None según palabras clave de la carrera (sin acentos)."""
    if not carrera:
        return None
    n = normalizar(carrera)
    toks = set(n.split())
    if toks & CARRERA_AFIN or any(f in n for f in CARRERA_AFIN_FRASES):
        return "afin"
    if toks & CARRERA_CERCANA:
        return "cercana"
    return None


def _fragmento_literal(texto: str, termino: str) -> str | None:
    n = normalizar(termino)
    if not n:
        return None
    patron = re.compile(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])")
    candidatos = [f for f in fragmentos(texto) if patron.search(normalizar(f))]
    return recortar(min(candidatos, key=len)) if candidatos else None


def _c04(mem: MemoriaTrabajo) -> list[Ligadura]:
    f = mem.perfil.formacion
    afin = afinidad_carrera(f.carrera)
    if afin is None:
        return []
    estatus = (f.estatus or "").lower()
    pasante = mem.acepta_pasantes and any(e in estatus for e in ("estudiante", "pasante"))
    fc = FC_FORMACION_AFIN if afin == "afin" else FC_FORMACION_CERCANA
    evidencia = _fragmento_literal(mem.perfil.texto, f.carrera or "") or f.carrera
    return [Ligadura(r.id, {**_base(mem, r), "carrera": f.carrera, "estatus": estatus,
                            "afinidad": "afín" if afin == "afin" else "cercana",
                            "pasante": pasante, "evidencia": evidencia, "fc": fc})
            for r in mem.requisitos if r.categoria == "formacion"]


def _a04(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    d = lig.datos
    return [Cobertura(lig.clave, d["fc"], "R04", d["evidencia"],
                      f"Tu carrera ({d['carrera']}) es de un área {d['afinidad']} a la que pide la vacante.")]


# ---- R05 Requisito no catalogado ------------------------------------------------------------
def _c05(mem: MemoriaTrabajo) -> list[Ligadura]:
    ligs = []
    for r in _evaluables(mem, "formacion", "experiencia"):
        if r.competencia_id is not None:
            continue
        evid = _fragmento_literal(mem.perfil.texto, r.termino)
        if evid:
            ligs.append(Ligadura(r.id, {**_base(mem, r), "evidencia": evid, "cita": _cita(evid),
                                        "fc": FC_NO_CATALOGADO}))
    return ligs


def _a05(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    return [Cobertura(lig.clave, FC_NO_CATALOGADO, "R05", lig.datos["evidencia"],
                      "El término aparece literalmente en tu CV.")]


# ---- R06 Experiencia por proyectos ------------------------------------------------------------
def _tecnologias(textos: list[str], declaradas: list[str]) -> set[str]:
    tecs = {c for t in declaradas if (c := mapear_termino(t))}
    for t in textos:
        tecs |= set(indice().buscar(t))
    return tecs


def _c06(mem: MemoriaTrabajo) -> list[Ligadura]:
    puesto = {r.competencia_id for r in mem.requisitos if r.competencia_id and r.categoria == "tecnico"}
    if not puesto:
        return []
    nombres, tecs_comunes, evidencia = [], set(), None
    for p in mem.perfil.proyectos:
        comunes = _tecnologias([p.nombre, p.descripcion], p.tecnologias) & puesto
        if comunes:
            nombres.append(p.nombre)
            tecs_comunes |= comunes
            evidencia = evidencia or _fragmento_literal(mem.perfil.texto, p.nombre)
    for e in mem.perfil.experiencia:
        comunes = _tecnologias([e.rol, e.descripcion], []) & puesto
        if comunes:
            nombres.append(e.rol)
            tecs_comunes |= comunes
            evidencia = evidencia or _fragmento_literal(mem.perfil.texto, e.rol)
    if not nombres:
        return []
    tecs = lista_natural(sorted(_etq(mem, c) for c in tecs_comunes))
    return [Ligadura(r.id, {**_base(mem, r), "texto": _cita(r.texto_original),
                            "proyectos": lista_natural(nombres), "tecs": tecs,
                            "evidencia": evidencia, "fc": FC_PROYECTOS})
            for r in mem.requisitos if r.categoria == "experiencia"]


def _a06(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    d = lig.datos
    return [Cobertura(lig.clave, FC_PROYECTOS, "R06", d["evidencia"],
                      f"Tus proyectos ({d['proyectos']}) usan {d['tecs']}; cuentan como experiencia parcial.")]


# ---- R07 Combinación de evidencias ---------------------------------------------------------
def estado_por_fc(fc: float, reglas: set[str] | tuple[str, ...]) -> str:
    if fc >= UMBRAL_CUBIERTO:
        return "cubierto" if REGLAS_DIRECTAS & set(reglas) else "inferido"
    if fc >= UMBRAL_OMISION:
        return "parcial"
    return "omision"


def _calculo_mycin(fcs: list[float]) -> str:
    if len(fcs) == 1:
        return f"una sola evidencia, FC {fcs[0]:.2f}"
    pasos, acc = [], fcs[0]
    for fc in fcs[1:]:
        nuevo = combinar_fc([acc, fc])
        pasos.append(f"{acc:.2f} + {fc:.2f}·(1 − {acc:.2f}) = {nuevo:.2f}")
        acc = nuevo
    return "; ".join(pasos)


def _c07(mem: MemoriaTrabajo) -> list[Ligadura]:
    ligs = []
    for r in mem.requisitos:
        covs = mem.coberturas_de(r.id)
        if not covs or r.id in mem.finales:
            continue
        fcs = [c.fc for c in covs]
        fc = combinar_fc(fcs)
        reglas = tuple(c.regla_id for c in covs)
        estado = estado_por_fc(fc, reglas)
        ligs.append(Ligadura(r.id, {**_base(mem, r), "n": len(covs),
                                    "lista": ", ".join(f"{c.regla_id} ({c.fc:.2f})" for c in covs),
                                    "calculo": _calculo_mycin(fcs), "estado": estado, "fc": fc,
                                    "reglas": reglas}))
    return ligs


def _a07(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    covs = mem.coberturas_de(lig.clave)
    orden = sorted(covs, key=lambda c: (c.regla_id not in REGLAS_DIRECTAS, -c.fc))
    evidencia = next((c.evidencia for c in orden if c.evidencia), None)
    explicacion = " ".join(dict.fromkeys(c.explicacion for c in orden))
    return [CoberturaFinal(lig.clave, lig.datos["fc"], lig.datos["estado"],
                           lig.datos["reglas"] + ("R07",), evidencia, explicacion)]


# ---- R08 Omisión ---------------------------------------------------------------------------
def _c08(mem: MemoriaTrabajo) -> list[Ligadura]:
    ligs = []
    for r in mem.requisitos:
        f = mem.finales.get(r.id)
        if f is None or (f.fc < UMBRAL_OMISION and f.estado != "omision"):
            ligs.append(Ligadura(r.id, {**_base(mem, r), "fc": f.fc if f else 0.0}))
    return ligs


def _a08(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    previa = mem.finales.get(lig.clave)
    if lig.datos["tipo"] == "obligatorio":
        expl = "La vacante lo pide como obligatorio y no se encontró evidencia en tu CV."
    else:
        expl = "La vacante lo valora como deseable y tu CV no lo menciona."
    reglas = (previa.reglas if previa else ()) + ("R08",)
    return [CoberturaFinal(lig.clave, lig.datos["fc"], "omision", reglas, None, expl)]


# ---- R09 Consejos para la entrevista ----------------------------------------------------------
MAX_CONSEJOS = 3


def omisiones_ordenadas(mem: MemoriaTrabajo) -> list[RequisitoVacante]:
    """Omisiones catalogadas: obligatorias primero, luego por peso_base (desc.), luego orden de
    aparición en la vacante. Sin repetir competencia."""
    oms = [(i, r) for i, r in enumerate(mem.requisitos)
           if mem.finales[r.id].estado == "omision" and r.competencia_id in mem.kb.competencias]
    oms.sort(key=lambda t: (t[1].tipo != "obligatorio",
                            -mem.kb.competencias[t[1].competencia_id].peso_base, t[0]))
    vistas, salida = set(), []
    for _, r in oms:
        if r.competencia_id not in vistas:
            vistas.add(r.competencia_id)
            salida.append(r)
    return salida


def _todos_finales(mem: MemoriaTrabajo) -> bool:
    return all(r.id in mem.finales and (mem.finales[r.id].fc >= UMBRAL_OMISION
                                        or mem.finales[r.id].estado == "omision")
               for r in mem.requisitos)


def _c09(mem: MemoriaTrabajo) -> list[Ligadura]:
    if not _todos_finales(mem):
        return []
    oms = omisiones_ordenadas(mem)
    ligs = []
    for k, r in enumerate(oms[:MAX_CONSEJOS], start=1):
        c = mem.kb.competencias[r.competencia_id]
        # La clave lleva el rango para que la agenda (que desempata por clave) dispare los
        # consejos en orden de prioridad y no en el orden de los requisitos de la vacante.
        ligs.append(Ligadura(f"{k:02d}-{r.id}", {**_base(mem, r), "k": k, "n": len(oms),
                                    "consejo": c.consejo_entrevista.titulo, "cid": c.id}))
    return ligs


def _a09(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    c = mem.kb.competencias[lig.datos["cid"]]
    return [Consejo(titulo=c.consejo_entrevista.titulo, texto=c.consejo_entrevista.texto,
                    competencia_id=c.id)]


# ---- R10 Dictamen ------------------------------------------------------------------------------
def dictaminar(etiqueta: str, omisiones_obligatorias: int) -> str:
    if etiqueta == "Baja":
        return "Con brechas críticas"
    if omisiones_obligatorias <= 1:
        return "Apta"
    return "Apta con brechas"


def _c10(mem: MemoriaTrabajo) -> list[Ligadura]:
    if mem.dictamen is not None or not _todos_finales(mem):
        return []
    terminos = [(r.tipo, mem.finales[r.id].fc) for r in mem.requisitos]
    p = porcentaje(terminos)
    g = grados_compatibilidad(p)
    etq = etiqueta_compatibilidad(p)
    om = sum(1 for r in mem.requisitos
             if r.tipo == "obligatorio" and mem.finales[r.id].estado == "omision")
    return [Ligadura("dictamen", {"p": p, "g": g, "etiqueta": etq, "om": om,
                                  "dictamen": dictaminar(etq, om),
                                  "formula": formula_porcentaje(terminos, p, g, etq),
                                  "b": f"{g.baja:.2f}", "m": f"{g.moderada:.2f}", "a": f"{g.alta:.2f}",
                                  "om_txt": "1 omisión obligatoria" if om == 1
                                  else f"{om} omisiones obligatorias"})]


def _a10(mem: MemoriaTrabajo, lig: Ligadura) -> list[object]:
    d = lig.datos
    return [DictamenHecho(d["p"], d["g"], d["etiqueta"], d["dictamen"], d["om"], d["formula"])]


# ---- catálogo -----------------------------------------------------------------------------------
REGLAS: list[Regla] = [
    Regla("R01", "Evidencia directa", 100, _c01, _a01,
          ("la vacante pide {req} ({tipo})", 'el CV menciona {hab} (evidencia: "{cita}")'),
          "{titulo} está cubierto por evidencia directa"),
    Regla("R02", "Implicación semántica", 90, _c02, _a02,
          ("la vacante pide {req} ({tipo})", 'el CV menciona {fuente} (evidencia: "{cita}")', "{cadena}"),
          "{titulo} está cubierto por inferencia ({saltos} salto{s}: 0.7^{saltos})"),
    Regla("R03", "Competencia transferible", 60, _c03, _a03,
          ("la vacante pide {req} ({tipo})", 'el CV menciona {fuente} (evidencia: "{cita}")',
           "{fuente} es transferible a {destino}"),
          "{titulo} queda cubierto parcialmente por competencia transferible"),
    Regla("R04", "Formación afín", 90, _c04, _a04,
          ("la vacante pide {req} ({tipo})", "tu carrera es {carrera}, de un área {afinidad}",
           "?pasante:la vacante acepta pasantes y tu estatus es {estatus}"),
          "{titulo}: el requisito de formación se cumple con área {afinidad}"),
    Regla("R05", "Requisito no catalogado", 80, _c05, _a05,
          ("la vacante pide {req} ({tipo}), que no está en la base de conocimientos",
           'el término aparece literalmente en el CV ("{cita}")'),
          "{titulo} se considera cubierto por mención literal"),
    Regla("R06", "Experiencia por proyectos", 70, _c06, _a06,
          ('la vacante pide experiencia: "{texto}"',
           "el CV tiene proyectos o experiencia con tecnologías del puesto: {proyectos} ({tecs})"),
          "la experiencia se cubre parcialmente con proyectos académicos o freelance"),
    Regla("R07", "Combinación de evidencias", 50, _c07, _a07,
          ("{titulo} tiene {n} evidencia(s): {lista}",),
          "FC final por MYCIN: {calculo} ⇒ estado {estado}"),
    Regla("R08", "Omisión", 40, _c08, _a08,
          ("la vacante pide {req} ({tipo})", "no hay evidencia en el CV con FC ≥ 0.30"),
          "{titulo} queda como omisión ({tipo})"),
    Regla("R09", "Consejos para la entrevista", 20, _c09, _a09,
          ("{titulo} es la omisión {k} de {n} en prioridad ({tipo})",),
          'consejo para la entrevista: "{consejo}"'),
    Regla("R10", "Dictamen", 10, _c10, _a10,
          ("compatibilidad de {p} %: Baja {b}, Moderada {m}, Alta {a} ⇒ etiqueta {etiqueta}",
           "hay {om_txt}"),
          "dictamen: {dictamen}"),
]
