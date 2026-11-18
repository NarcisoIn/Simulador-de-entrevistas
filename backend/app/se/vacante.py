"""Resumen de la vacante: requisitos, heurística obligatorio/deseable y vista previa (§3.4).

Heurística de tipo: lo que aparece bajo un encabezado "Deseable", "Plus", "Valoramos",
"Nice to have" o "Se valorará" (o en una línea que contiene esas marcas) es deseable; lo demás,
obligatorio. Si una competencia aparece en ambos lados (p. ej. Docker en "Responsabilidades" y
en "Deseable"), gana DESEABLE: la mención explícita es la señal más específica. Las secciones
"Ofrecemos", "Beneficios" o "Prestaciones" no generan requisitos.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date

from app.modelos import ExtraccionVacante, PerfilCV, RequisitoVacante, VacanteResumen

from .base_conocimiento import kb
from .explicacion import lista_natural
from .hechos import MemoriaTrabajo
from .normalizador import indice, mapear_termino, normalizar, recortar

MIN_CARACTERES = 300
MIN_REQUISITOS = 3
MARCAS_DESEABLE = ("deseable", "plus", "valoramos", "nice to have", "se valorara", "se valora",
                   "puntos extra", "opcional")
MARCAS_OFRECEMOS = ("ofrecemos", "beneficios", "prestaciones", "te ofrecemos", "que ofrecemos")
_CAMPO = re.compile(r"^\s*(puesto|vacante|empresa|modalidad|ubicaci[oó]n|lugar)\s*:\s*(.+?)\s*$",
                    re.IGNORECASE)
_VINETA = re.compile(r"^\s*(?:[-•*·▪●◦]|\d+[.)])\s+")
_FORMACION = re.compile(r"(?<![a-z])(licenciatura|ingenieria|carrera|titulad|pasante|egresad|licenciad)")
_EXPERIENCIA = re.compile(r"experiencia.*(\d|\bano|\banos|\bmes|\bmeses)")
ID_FORMACION = "formacion_afin"


def _tiene(n: str, marcas: tuple[str, ...]) -> bool:
    return any(re.search(r"(?<![a-z])" + re.escape(m) + r"(?![a-z])", n) for m in marcas)


def _es_encabezado(linea: str) -> bool:
    s = linea.strip()
    if _VINETA.match(s) or len(s) > 50:
        return False
    n = normalizar(s.rstrip(":"))
    return s.endswith(":") or _tiene(n, MARCAS_DESEABLE + MARCAS_OFRECEMOS) and len(n.split()) <= 4


def lineas_clasificadas(texto: str) -> list[tuple[str, str]]:
    """[(línea original, tipo)], tipo ∈ {obligatorio, deseable, ofrecemos, campo, encabezado}."""
    salida, seccion = [], "obligatorio"
    for linea in texto.splitlines():
        if not linea.strip():
            continue
        if _CAMPO.match(linea):
            salida.append((linea, "campo"))
            continue
        n = normalizar(linea)
        if _es_encabezado(linea):
            if _tiene(n, MARCAS_DESEABLE):
                seccion = "deseable"
            elif _tiene(n, MARCAS_OFRECEMOS):
                seccion = "ofrecemos"
            else:
                seccion = "obligatorio"
            salida.append((linea, "encabezado"))
            continue
        tipo = seccion
        if tipo == "obligatorio" and _tiene(n, MARCAS_DESEABLE):
            tipo = "deseable"
        salida.append((linea, tipo))
    return salida


def _campos(texto: str) -> dict[str, str]:
    campos: dict[str, str] = {}
    for linea in texto.splitlines():
        m = _CAMPO.match(linea)
        if m:
            clave = normalizar(m.group(1))
            clave = {"vacante": "puesto", "lugar": "ubicacion"}.get(clave, clave)
            campos.setdefault(clave, recortar(m.group(2), 120))
    return campos


def _modalidad(texto: str) -> str | None:
    n = normalizar(texto)
    for clave, valor in (("hibrid", "Híbrida"), ("remot", "Remota"), ("home office", "Remota"),
                         ("presencial", "Presencial")):
        if clave in n:
            return valor
    return None


def _puesto(texto: str) -> str | None:
    for linea in texto.splitlines():
        s = linea.strip()
        if not s:
            continue
        if _CAMPO.match(s) or _es_encabezado(s) or len(s) > 80:
            return None
        return re.sub(r"^(buscamos|se busca|solicitamos|vacante:?)\s+", "", s, flags=re.IGNORECASE).strip()
    return None


def requisitos_heuristica(texto: str) -> list[RequisitoVacante]:
    """Requisitos por barrido de alias línea por línea, más formación y experiencia por palabras clave."""
    base = kb()
    acumulados: dict[str, dict] = {}  # clave → datos; el orden de inserción es el de aparición

    def agregar(clave: str, termino: str, cid: str | None, categoria: str, tipo: str, linea: str) -> None:
        if clave not in acumulados:
            acumulados[clave] = {"termino": termino, "cid": cid, "categoria": categoria, "tipo": tipo,
                                 "texto": recortar(_VINETA.sub("", linea).strip(), 300)}
        elif tipo == "deseable":
            acumulados[clave]["tipo"] = "deseable"

    for linea, tipo in lineas_clasificadas(texto):
        if tipo not in ("obligatorio", "deseable"):
            continue
        n = normalizar(linea)
        if _FORMACION.search(n):
            cid = ID_FORMACION if ID_FORMACION in base.competencias else None
            agregar("formacion", "Formación afín", cid, "formacion", tipo, linea)
            continue
        if _EXPERIENCIA.search(n):
            agregar("experiencia", "Experiencia previa", None, "experiencia", tipo, linea)
        for cid in indice().buscar(linea):
            c = base.competencias[cid]
            agregar(cid, c.nombre_corto, cid, c.categoria, tipo, linea)
    return [RequisitoVacante(id=f"REQ{i:02d}", termino=d["termino"], competencia_id=d["cid"],
                             tipo=d["tipo"], categoria=d["categoria"], texto_original=d["texto"])
            for i, d in enumerate(acumulados.values(), start=1)]


def requisitos_llm(ext: ExtraccionVacante, texto: str) -> list[RequisitoVacante]:
    """Requisitos del LLM normalizados a competencias, unidos con los del barrido por alias
    (los que el LLM no vio). Deseable gana si la competencia aparece con ambos tipos."""
    base = kb()
    acumulados: dict[str, dict] = {}
    for r in ext.requisitos:
        cid = ID_FORMACION if r.categoria == "formacion" and ID_FORMACION in base.competencias \
            else mapear_termino(r.termino)
        clave = cid or normalizar(r.termino)
        if not clave:
            continue
        if clave in acumulados:
            if r.tipo == "deseable":
                acumulados[clave]["tipo"] = "deseable"
            continue
        termino = base.competencias[cid].nombre_corto if cid and cid != ID_FORMACION else r.termino.strip()
        categoria = base.competencias[cid].categoria if cid and r.categoria in ("tecnico", "otro") \
            else r.categoria
        acumulados[clave] = {"termino": recortar(termino, 80), "cid": cid, "categoria": categoria,
                             "tipo": r.tipo, "texto": recortar(r.texto_original, 300)}
    for h in requisitos_heuristica(texto):
        clave = h.competencia_id or normalizar(h.termino)
        if clave not in acumulados and h.categoria not in ("experiencia",):
            acumulados[clave] = {"termino": h.termino, "cid": h.competencia_id, "categoria": h.categoria,
                                 "tipo": h.tipo, "texto": h.texto_original}
    return [RequisitoVacante(id=f"REQ{i:02d}", termino=d["termino"], competencia_id=d["cid"],
                             tipo=d["tipo"], categoria=d["categoria"], texto_original=d["texto"])
            for i, d in enumerate(acumulados.values(), start=1)]


def referencia(texto: str, anio: int | None = None) -> str:
    """VAC-{AAAA}-{sha256[:6]}. El año es el actual (única lectura del reloj en se/)."""
    anio = anio or date.today().year
    return f"VAC-{anio}-{hashlib.sha256(texto.encode('utf-8')).hexdigest()[:6].upper()}"


def avisos_cv_vacante(mem: MemoriaTrabajo) -> list[str]:
    faltan = [r.termino for r in mem.requisitos
              if r.categoria == "tecnico" and mem.finales[r.id].estado == "omision"]
    faltan = list(dict.fromkeys(faltan))
    if not faltan:
        return []
    return [f"No se detectaron menciones de {lista_natural(faltan, 'ni')}"]


def resumir_vacante(texto: str, ext: ExtraccionVacante | None, perfil: PerfilCV | None) -> VacanteResumen:
    campos = _campos(texto)
    reqs = requisitos_llm(ext, texto) if ext is not None else requisitos_heuristica(texto)
    n = normalizar(texto)
    acepta = ext.acepta_pasantes if ext is not None else bool(
        re.search(r"(?<![a-z])pasante", n) and "no pasantes" not in n)
    vac = VacanteResumen(
        puesto=(ext.puesto if ext and ext.puesto else None) or campos.get("puesto") or _puesto(texto),
        empresa=(ext.empresa if ext and ext.empresa else None) or campos.get("empresa"),
        modalidad=(ext.modalidad if ext and ext.modalidad else None) or campos.get("modalidad")
        or _modalidad(texto),
        ubicacion=(ext.ubicacion if ext and ext.ubicacion else None) or campos.get("ubicacion"),
        referencia=referencia(texto), caracteres=len(texto),
        suficiente=len(texto) >= MIN_CARACTERES and len(reqs) >= MIN_REQUISITOS,
        acepta_pasantes=acepta, requisitos=reqs,
    )
    if perfil is None:
        return vac
    from .inferencia import con_vista_previa, inferir
    mem, _ = inferir(perfil, vac)
    return con_vista_previa(vac, mem).model_copy(update={"avisos": avisos_cv_vacante(mem)})
