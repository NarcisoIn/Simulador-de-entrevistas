"""Construcción del perfil del CV: barrido por alias + extracción del LLM verificada (§3.4).

`construir_perfil(texto, None)` es el camino sin LLM (modo simulado y respaldo): las
habilidades salen del barrido por alias y la formación, los proyectos, la experiencia y los
idiomas salen de heurísticas por encabezados de sección ("FORMACIÓN", "PROYECTOS"…).
Con extracción del LLM, cada dato se fusiona solo si pasa la verificación de evidencia.
"""
from __future__ import annotations

import re

from app.modelos import (ExtraccionCV, Experiencia, Formacion, Habilidad, PerfilCV, Proyecto)

from .base_conocimiento import kb
from .evidencia import cita_en_texto, verificar
from .normalizador import (coincidencias_por_fragmento, fragmento_con, indice, mapear_termino,
                           normalizar, recortar)

SECCIONES = {
    "perfil": {"perfil", "perfil profesional", "resumen", "resumen profesional", "sobre mi",
               "acerca de mi", "objetivo", "objetivo profesional"},
    "formacion": {"formacion", "formacion academica", "educacion", "estudios", "escolaridad",
                  "educacion certificaciones", "educacion y certificaciones", "formacion y certificaciones"},
    "habilidades": {"habilidades", "habilidades tecnicas", "conocimientos", "conocimientos tecnicos",
                    "competencias", "tecnologias", "aptitudes", "stack"},
    "proyectos": {"proyectos", "proyectos academicos", "proyectos personales", "proyectos destacados",
                  "proyectos tecnicos", "proyectos relevantes"},
    "experiencia": {"experiencia", "experiencia laboral", "experiencia profesional",
                    "experiencia practica"},
    "idiomas": {"idiomas", "lenguas"},
    "otros": {"certificaciones", "cursos", "logros", "intereses", "referencias", "contacto",
              "premios", "reconocimientos", "datos personales"},
}
_VINETA = re.compile(r"^\s*(?:[-•*·▪●◦]|\d+[.)])\s+")
_SEPARADOR = re.compile(r"\s+[—–-]\s+|:\s+")
_CARRERA = re.compile(
    r"((?:Ingenier[ií]a|Licenciatura|Lic\.|Ing\.|Maestr[ií]a|T[ée]cnico Superior Universitario|TSU)"
    r"\s+(?:en|de)\s+[^,.;()\n\d–—|·]+)", re.IGNORECASE)
_INSTITUCION = re.compile(r"(Tecnol[oó]gico|Instituto|Universidad|TecNM|UNAM|IPN|UAM|Escuela|Facultad)",
                          re.IGNORECASE)
_ANIO = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")


def seccion_de(linea: str) -> str | None:
    if len(linea.strip()) > 40:
        return None
    n = normalizar(linea.strip().rstrip(":"))
    return next((k for k, v in SECCIONES.items() if n in v), None)


def secciones(texto: str) -> dict[str, list[str]]:
    """{seccion: [líneas originales no vacías]}. Lo previo al primer encabezado es "encabezado"."""
    salida: dict[str, list[str]] = {"encabezado": []}
    actual = "encabezado"
    for linea in texto.splitlines():
        if not linea.strip():
            continue
        s = seccion_de(linea)
        if s:
            actual = s
            salida.setdefault(s, [])
            continue
        salida.setdefault(actual, []).append(linea.strip())
    return salida


def _nombre(secs: dict[str, list[str]]) -> str | None:
    for linea in secs.get("encabezado", [])[:3]:
        palabras = linea.split()
        if 2 <= len(palabras) <= 6 and all(re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ.'-]+", p) for p in palabras):
            return linea
    return None


def _estatus(texto: str) -> str | None:
    n = normalizar(texto)
    for clave, valor in (("titulad", "titulado"), ("pasante", "pasante"), ("egresad", "egresado"),
                         ("estudiante", "estudiante"), ("cursando", "estudiante")):
        if re.search(r"(?<![a-z])" + clave, n):
            return valor
    return None


def formacion_heuristica(texto: str, secs: dict[str, list[str]]) -> Formacion:
    lineas = secs.get("formacion") or texto.splitlines()
    bloque = "\n".join(lineas)
    carrera = institucion = None
    for linea in lineas:
        m = _CARRERA.search(linea)
        if m and not carrera:
            carrera = re.split(r"\s+(?:con|y)\s+(?:inter[eé]s|experiencia|enfoque)", m.group(1))[0].strip()
        if _INSTITUCION.search(linea) and not institucion and not _CARRERA.search(linea):
            institucion = re.split(r",|\(|\s[–—-]\s|\d", linea)[0].strip() or None
    anios = [int(a) for a in _ANIO.findall(bloque)]
    m = re.search(r"egreso\D{0,15}(\d{4})", normalizar(bloque))
    anio = int(m.group(1)) if m else (max(anios) if anios else None)
    return Formacion(carrera=carrera, institucion=institucion,
                     estatus=_estatus(bloque) or _estatus(texto), anio_egreso=anio)


def _parece_titulo(linea: str) -> bool:
    """Sin viñetas (PDF que las pierde), el título es corto o "Nombre — algo", sin punto final,
    sin la lista de tecnologías con "·" y sin empezar en minúscula (continuación de línea)."""
    s = linea.strip()
    return (bool(s) and not s.endswith((".", ",")) and "·" not in s and not s[0].islower()
            and (len(s) <= 60 or bool(_SEPARADOR.search(s))))


def _bloques(lineas: list[str]) -> list[tuple[str, list[str]]]:
    """Agrupa una sección en entradas: un título abre entrada; viñetas y líneas de detalle la completan."""
    bloques: list[tuple[str, list[str]]] = []
    for linea in lineas:
        if bloques and (_VINETA.match(linea) or not _parece_titulo(linea)):
            bloques[-1][1].append(_VINETA.sub("", linea).strip())
        else:
            bloques.append((_VINETA.sub("", linea).strip(), []))
    return bloques


def _etiquetas(texto: str) -> list[str]:
    base = kb()
    return [base.competencias[c].nombre_corto for c in indice().buscar(texto)]


def proyectos_heuristica(secs: dict[str, list[str]]) -> list[Proyecto]:
    salida = []
    for cabeza, detalle in _bloques(secs.get("proyectos", []))[:10]:
        partes = _SEPARADOR.split(cabeza, maxsplit=1)
        nombre = partes[0].strip()
        desc = " ".join(([partes[1]] if len(partes) > 1 else []) + detalle)
        salida.append(Proyecto(nombre=recortar(nombre, 120), descripcion=recortar(desc, 400),
                               tecnologias=_etiquetas(cabeza + " " + desc)))
    return salida


def experiencia_heuristica(secs: dict[str, list[str]]) -> list[Experiencia]:
    salida = []
    for cabeza, detalle in _bloques(secs.get("experiencia", []))[:10]:
        partes = _SEPARADOR.split(cabeza, maxsplit=1)
        salida.append(Experiencia(rol=recortar(partes[0], 120),
                                  organizacion=recortar(partes[1], 120) if len(partes) > 1 else "",
                                  descripcion=recortar(" ".join(detalle), 400)))
    return salida


def idiomas_heuristica(secs: dict[str, list[str]]) -> list[str]:
    return [recortar(_VINETA.sub("", l).strip(), 80) for l in secs.get("idiomas", [])][:10]


# ---- barrido y fusión -------------------------------------------------------------------
def barrer_alias(texto: str, coincidencias=None) -> list[Habilidad]:
    """Habilidades catalogadas encontradas por alias, en orden de aparición, con la oración o
    viñeta más corta del CV como evidencia."""
    base = kb()
    coinc = coincidencias if coincidencias is not None else coincidencias_por_fragmento(texto)
    vistos: list[str] = []
    for _, hall in coinc:
        vistos.extend(c for c in hall if c not in vistos)
    habs = []
    for cid in vistos:
        evid = fragmento_con(texto, cid, coinc)
        if evid:
            habs.append(Habilidad(competencia_id=cid, termino=base.competencias[cid].nombre_corto,
                                  evidencia=evid, verificada=True, origen="alias"))
    return habs


def construir_perfil(texto_cv: str, ext: ExtraccionCV | None) -> PerfilCV:
    base = kb()
    coinc = coincidencias_por_fragmento(texto_cv)
    secs = secciones(texto_cv)
    habilidades = barrer_alias(texto_cv, coinc)
    avisos: list[str] = []

    formacion = formacion_heuristica(texto_cv, secs)
    nombre = _nombre(secs)
    proyectos = proyectos_heuristica(secs)
    experiencia = experiencia_heuristica(secs)
    idiomas = idiomas_heuristica(secs)

    if ext is not None:
        descartadas = 0
        ids = {h.competencia_id for h in habilidades}
        libres = {normalizar(h.termino) for h in habilidades}
        for h in ext.habilidades:
            cid = mapear_termino(h.termino)
            evid = verificar(h.termino, h.cita, cid, texto_cv, coinc)
            if evid is None:
                descartadas += 1
                continue
            if cid is not None:
                if cid in ids:
                    continue
                ids.add(cid)
                termino = base.competencias[cid].nombre_corto
            else:
                if normalizar(h.termino) in libres:
                    continue
                libres.add(normalizar(h.termino))
                termino = h.termino.strip()
            habilidades.append(Habilidad(competencia_id=cid, termino=termino, evidencia=evid,
                                         verificada=True, origen="llm"))
        if descartadas:
            avisos.append(f"Se descartaron {descartadas} habilidades propuestas por la IA "
                          "porque no tienen evidencia textual en el CV")
        # Datos del LLM: solo se aceptan si aparecen en el CV (antialucinación)
        def ok(v: str | None) -> bool:
            return bool(v) and cita_en_texto(v, texto_cv)

        nombre = ext.nombre if ok(ext.nombre) else nombre
        formacion = Formacion(
            carrera=ext.carrera if ok(ext.carrera) else formacion.carrera,
            institucion=ext.institucion if ok(ext.institucion) else formacion.institucion,
            estatus=formacion.estatus or ext.estatus,
            anio_egreso=ext.anio_egreso if ext.anio_egreso and str(ext.anio_egreso) in texto_cv
            else formacion.anio_egreso,
        )
        proy_llm = [p for p in ext.proyectos if ok(p.nombre)]
        exp_llm = [e for e in ext.experiencia if ok(e.rol)]
        proyectos = proy_llm or proyectos
        experiencia = exp_llm or experiencia
        idiomas = [i for i in ext.idiomas if ok(i)] or idiomas

    if not any(h.competencia_id for h in habilidades):
        avisos.append("No se detectaron habilidades técnicas del catálogo en el CV")
    return PerfilCV(texto=texto_cv, nombre=nombre, formacion=formacion, habilidades=habilidades,
                    proyectos=proyectos, experiencia=experiencia, idiomas=idiomas, avisos=avisos)
