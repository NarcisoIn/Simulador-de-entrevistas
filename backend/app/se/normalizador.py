"""Normalización de texto y barrido determinista por alias (§3.4, paso 2).

- `normalizar`: minúsculas, sin acentos (NFKD), espacios colapsados; conserva `+ # .` para
  `c++`, `c#`, `node.js`, `.net`. El punto final de una palabra se quita ("FastAPI." → "fastapi").
- Coincidencia de habilidades: n-gramas de 1 a 4 tokens con límites de palabra. Difusa
  (`rapidfuzz.fuzz.ratio ≥ 92`) solo para alias de 7 caracteres o más y nunca cuando una palabra
  contiene a la otra salvo por el plural (ver `_difuso_valido`). Los `alias_estrictos`
  se buscan en el texto ORIGINAL, sensibles a mayúsculas ("Go" sí, "go" no).
- Solapamiento: una coincidencia contenida en otra más larga de una competencia distinta se
  descarta, salvo que la larga implique a la corta ("React Native" no es React; "SQL Server" sí
  es SQL porque sql_server ⇒ sql).
- Coincidencia de conceptos de la rúbrica (`contiene_alias_concepto`): más laxa, porque se
  aplica a respuestas habladas. Alias de 5+ caracteres valen como prefijo ("aislad" → "aislada");
  los cortos exigen palabra completa con plural opcional ("mock" → "mocks").
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from rapidfuzz import fuzz, process

UMBRAL_DIFUSO = 92
MIN_LARGO_DIFUSO = 5
MAX_EVIDENCIA = 200


def sin_acentos(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in t if not unicodedata.combining(c))


def normalizar(texto: str) -> str:
    t = sin_acentos(texto).lower()
    t = re.sub(r"[^a-z0-9+#.\s]", " ", t)
    tokens = (tok.rstrip(".") for tok in t.split())
    return " ".join(tok for tok in tokens if tok and tok != ".")


def tokens(texto: str) -> list[str]:
    return normalizar(texto).split()


def ngramas(toks: list[str], max_n: int = 4) -> set[str]:
    return {" ".join(toks[i:i + n]) for n in range(1, max_n + 1) for i in range(len(toks) - n + 1)}


# ---- fragmentos (oraciones o viñetas) del texto original ----------------------------
_VINETA = re.compile(r"^\s*(?:[-•*·▪●◦]|\d+[.)])\s+")


def fragmentos(texto: str) -> list[str]:
    """Divide en líneas y, dentro de cada línea, en oraciones. Quita viñetas."""
    salida: list[str] = []
    for linea in texto.splitlines():
        linea = _VINETA.sub("", linea).strip()
        if not linea:
            continue
        for oracion in re.split(r"(?<=[.!?;])\s+(?=[A-ZÁÉÍÓÚÑ¿¡\"“(])", linea):
            oracion = oracion.strip()
            if oracion:
                salida.append(oracion)
    return salida


def recortar(texto: str, maximo: int = MAX_EVIDENCIA) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= maximo else texto[: maximo - 1].rstrip() + "…"


# ---- índice de alias de la base de conocimientos ------------------------------------
class IndiceAlias:
    """Índice alias normalizado → competencia_id, agrupado por número de tokens."""

    def __init__(self, base) -> None:
        self.exactos: dict[str, str] = {}
        self.por_tokens: dict[int, list[str]] = {}
        self.estrictos: list[tuple[re.Pattern[str], str]] = []
        # cierre transitivo de `implica` (el grafo es acíclico, validado al cargar)
        self.cierre: dict[str, set[str]] = {k: set(base.implicadas(k, max_saltos=len(base.competencias)))
                                            for k in base.competencias}
        for c in base.competencias.values():
            if c.categoria == "formacion":
                continue  # la formación la evalúa R04 con la carrera, no por alias
            for a in c.aliases:
                n = normalizar(a)
                self.exactos[n] = c.id
                if len(n) >= MIN_LARGO_DIFUSO:
                    self.por_tokens.setdefault(len(n.split()), []).append(n)
            for a in c.alias_estrictos:
                self.estrictos.append((patron_estricto(a), c.id))

    def _coincidencias(self, toks: list[str]) -> list[tuple[int, int, str, str]]:
        """[(inicio, n_tokens, competencia_id, alias)] de todos los n-gramas que casan."""
        salida = []
        for n in range(1, 5):
            candidatos = self.por_tokens.get(n, [])
            for i in range(len(toks) - n + 1):
                g = " ".join(toks[i:i + n])
                cid = self.exactos.get(g)
                alias = g
                if cid is None and candidatos and len(g) >= MIN_LARGO_DIFUSO:
                    r = difuso(g, candidatos)
                    if r:
                        alias, cid = r[0], self.exactos[r[0]]
                if cid:
                    salida.append((i, n, cid, alias))
        return salida

    def _contenida(self, i: int, n: int, cid: str, todas: list[tuple[int, int, str, str]]) -> bool:
        """True si la coincidencia (i, n, cid) queda dentro de una más larga de OTRA competencia que
        no implica a `cid`. Así "React Native" no cuenta como React, ni "SQL injection" como SQL,
        pero "SQL Server" sí cuenta como SQL (sql_server ⇒ sql) y "Docker Compose" como Docker."""
        for j, m, otro, _ in todas:
            if m > n and otro != cid and j <= i and i + n <= j + m and cid not in self.cierre[otro]:
                return True
        return False

    def buscar(self, texto: str) -> dict[str, str]:
        """{competencia_id: alias encontrado} en el texto (orden de primera aparición).

        Una coincidencia corta contenida en una más larga de otra competencia se descarta salvo
        que la larga implique a la corta (ver `_contenida`)."""
        encontrados: dict[str, tuple[int, str]] = {}
        toks = tokens(texto)
        todas = self._coincidencias(toks)
        for i, n, cid, alias in todas:
            if self._contenida(i, n, cid, todas):
                continue
            if cid not in encontrados or i < encontrados[cid][0]:
                encontrados[cid] = (i, alias)
        for patron, cid in self.estrictos:
            m = patron.search(texto)
            if m and cid not in encontrados:
                encontrados[cid] = (len(toks) + m.start(), m.group(0))
        return {cid: a for cid, (_, a) in sorted(encontrados.items(), key=lambda kv: kv[1][0])}


def _difuso_valido(texto: str, alias: str) -> bool:
    """La coincidencia difusa es para erratas ("kubernets") y plurales ("container"), no para
    palabras que contienen al alias o están contenidas en él con una letra de más en la orilla:
    "acentos" no es CentOS, "elemento" no es Elementor, "Studio" no es RStudio. En alias de menos
    de 7 letras una letra distinta ya es otra palabra ("cientos" ≠ "centos"): ahí solo vale exacto."""
    if len(alias) < 7:
        return False
    corto, largo = sorted((texto, alias), key=len)
    if largo.startswith(corto):
        return largo[len(corto):] in ("s", "es")
    return not largo.endswith(corto)


def difuso(texto: str, candidatos: list[str]) -> tuple | None:
    """El mejor alias con `fuzz.ratio ≥ UMBRAL_DIFUSO` que además pase `_difuso_valido`."""
    for r in process.extract(texto, candidatos, scorer=fuzz.ratio, score_cutoff=UMBRAL_DIFUSO, limit=5):
        if _difuso_valido(texto, r[0]):
            return r
    return None


def patron_estricto(alias: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w+#.])" + re.escape(alias) + r"(?![\w+#])")


@lru_cache(maxsize=1)
def indice() -> IndiceAlias:
    from .base_conocimiento import kb
    return IndiceAlias(kb())


def coincidencias_por_fragmento(texto: str) -> list[tuple[str, dict[str, str]]]:
    """[(fragmento, {competencia_id: alias})] para cada oración o viñeta del texto.
    No se cachea: el texto del CV no debe quedar retenido fuera de la sesión."""
    idx = indice()
    return [(f, idx.buscar(f)) for f in fragmentos(texto)]


def fragmento_con(texto: str, cid: str,
                  coincidencias: list[tuple[str, dict[str, str]]] | None = None) -> str | None:
    """La oración o viñeta MÁS CORTA del texto que menciona la competencia (≤ 200 caracteres).
    En empate de longitud gana la primera que aparece."""
    coincidencias = coincidencias if coincidencias is not None else coincidencias_por_fragmento(texto)
    mejores = [f for f, hall in coincidencias if cid in hall]
    if not mejores:
        return None
    return recortar(min(mejores, key=len))


def mapear_termino(termino: str) -> str | None:
    """Término libre (p. ej. del LLM) → competencia_id: alias exacto, luego difuso; si no, None."""
    idx = indice()
    n = normalizar(termino)
    if n in idx.exactos:
        return idx.exactos[n]
    hallados = idx.buscar(termino)
    if len(hallados) == 1:
        return next(iter(hallados))
    if len(n) >= MIN_LARGO_DIFUSO:
        todos = [a for lista in idx.por_tokens.values() for a in lista]
        r = difuso(n, todos)
        if r:
            return idx.exactos[r[0]]
    return None


# ---- conceptos de la rúbrica ----------------------------------------------------------
@lru_cache(maxsize=2048)
def _patron_concepto(alias: str) -> re.Pattern[str]:
    n = re.escape(normalizar(alias))
    if len(normalizar(alias)) >= MIN_LARGO_DIFUSO:
        return re.compile(r"(?<![a-z0-9])" + n)
    return re.compile(r"(?<![a-z0-9])" + n + r"(?:s|es)?(?![a-z0-9])")


def contiene_alias_concepto(texto_normalizado: str, aliases: list[str]) -> bool:
    return any(_patron_concepto(a).search(texto_normalizado) for a in aliases if normalizar(a))
