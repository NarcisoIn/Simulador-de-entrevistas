"""Resumen de la vacante: requisitos, heurística obligatorio/deseable y vista previa (§3.4).

Heurística de tipo: lo que aparece bajo un encabezado "Deseable", "Plus", "Valoramos",
"Nice to have" o "Se valorará" (o en una línea que contiene esas marcas) es deseable; lo demás,
obligatorio. Si una competencia aparece en ambos lados (p. ej. Docker en "Responsabilidades" y
en "Deseable"), gana DESEABLE: la mención explícita es la señal más específica. Las secciones
"Ofrecemos", "Beneficios" o "Prestaciones" no generan requisitos.

Requisitos no catalogados (modo heurístico): en las secciones de requisitos ("Requisitos",
"Conocimientos", "Perfil", "Deseable"…), cada elemento de una viñeta que no casa con el catálogo
se convierte en un requisito con `competencia_id=None` para que R05 lo busque literalmente en el
CV. Un elemento es lo que queda al partir la línea por comas, punto y coma, dos puntos, " / ", "y", "o"
("z/OS" o "CI/CD" no se parten);
se le quitan muletillas iniciales ("Experiencia con", "Conocimientos de", "2 años de") y se acepta
solo si tiene de 1 a 4 palabras, ninguna es de habilidades blandas o condiciones del puesto
("liderazgo", "horario", "residir") y alguna parece nombre propio, sigla o versión (mayúscula o
dígito); el término empieza en esa palabra ("Publicación en Google Play" → "Google Play"). La
mayúscula inicial de la línea no cuenta (es solo inicio de oración), salvo que el elemento sea una
sola palabra ("- Salesforce."). Las responsabilidades no generan no catalogados.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date

from app.modelos import ExtraccionVacante, PerfilCV, RequisitoVacante, VacanteResumen

from .evidencia import cita_en_texto, cita_menciona
from .base_conocimiento import kb
from .explicacion import lista_natural
from .hechos import MemoriaTrabajo
from .normalizador import indice, mapear_termino, normalizar, recortar

MIN_CARACTERES = 300
MIN_REQUISITOS = 3
MARCAS_DESEABLE = ("deseable", "plus", "valoramos", "nice to have", "se valorara", "se valora",
                   "puntos extra", "opcional")
MARCAS_OFRECEMOS = ("ofrecemos", "beneficios", "prestaciones", "te ofrecemos", "que ofrecemos")
MARCAS_REQUISITO = ("requisito", "requisitos", "requerimiento", "requerimientos", "conocimiento", "conocimientos",
                    "habilidades", "perfil", "indispensable", "competencias", "tecnologias", "stack", "skills",
                    "requirements", "necesitas", "buscamos", "herramientas", "certificaciones", "experiencia")
MAX_NO_CATALOGADOS = 10
# Muletillas que se quitan al inicio o al final de un elemento ("Experiencia con COBOL" → "COBOL").
_RELLENO = frozenset("""experiencia comprobable con en de del sobre el la los las un una al lo minimo minima
    conocimiento conocimientos manejo dominio uso usar nociones familiaridad buen buena buenos solido solidos solida
    basico basicos basica avanzado avanzados avanzada intermedio intermedios deseable indispensable plus
    herramienta herramientas tecnologia tecnologias lenguaje lenguajes plataforma plataformas practica previa
    tecnico tecnicos ano anos mes meses nivel etc paqueteria paquete""".split())
# Palabras que delatan habilidades blandas o condiciones del puesto: el elemento se ignora.
_NO_TECNICO = frozenset("""capacidad habilidad habilidades trabajo trabajar equipo liderazgo comunicacion proactivo
    proactiva proactividad responsable responsabilidad disponibilidad actitud iniciativa compromiso puntualidad
    organizacion organizado organizada analitico analitica creatividad creativo creativa empatia orientacion
    aprendizaje aprender ganas pasion gusto interes edad sexo residir radicar vivir horario horarios viajar
    licencia presion resolucion problemas pensamiento critico negociacion atencion cliente clientes espanol
    titulo cedula estudios escolaridad bachillerato preparatoria nacionalidad persona personas candidato
    candidata honestidad etica valores excelente presentacion automovil auto propio referencias""".split())
_SEPARADORES = re.compile(r"[,;:]|\s+/\s+|\s+(?:y/o|y|o|e|u)\s+", re.IGNORECASE)
_CAMPO = re.compile(r"^\s*(puesto|vacante|empresa|modalidad|ubicaci[oó]n|lugar)\s*:\s*(.+?)\s*$",
                    re.IGNORECASE)
_VINETA = re.compile(r"^\s*(?:[-•*·▪●◦]|\d+[.)])\s+")
_FORMACION = re.compile(r"(?<![a-z])(licenciatura|ingenieria|carrera|titulad|pasante|egresad|licenciad)")
_EXPERIENCIA = re.compile(r"experiencia.*(\d|\bano|\banos|\bmes|\bmeses)")
ID_FORMACION = "formacion_afin"


def _tiene(n: str, marcas: tuple[str, ...]) -> bool:
    return any(re.search(r"(?<![a-z])" + re.escape(m) + r"(?![a-z])", n) for m in marcas)


def _es_encabezado(linea: str) -> bool:
    """Línea corta sin viñeta que termina en ":", o que (sin ":") es solo una marca de sección:
    "Deseable", "Ofrecemos" o "Requisitos" (hasta 3 palabras y sin tecnologías del catálogo)."""
    s = linea.strip()
    if _VINETA.match(s) or len(s) > 50:
        return False
    n = normalizar(s.rstrip(":"))
    if s.endswith(":"):
        return True
    if _tiene(n, MARCAS_DESEABLE + MARCAS_OFRECEMOS) and len(n.split()) <= 4:
        return True
    return _tiene(n, MARCAS_REQUISITO) and len(n.split()) <= 3 and not indice().buscar(s)


def lineas_con_seccion(texto: str) -> list[tuple[str, str, bool]]:
    """[(línea original, tipo, en_requisitos)]. `en_requisitos` es True si la línea está bajo un
    encabezado de requisitos o de deseables; si el texto no tiene encabezados, solo las viñetas."""
    salida, seccion, en_req = [], "obligatorio", None
    for linea in texto.splitlines():
        if not linea.strip():
            continue
        if _CAMPO.match(linea):
            salida.append((linea, "campo", False))
            continue
        n = normalizar(linea)
        if _es_encabezado(linea):
            if _tiene(n, MARCAS_DESEABLE):
                seccion = "deseable"
            elif _tiene(n, MARCAS_OFRECEMOS):
                seccion = "ofrecemos"
            else:
                seccion = "obligatorio"
            en_req = seccion == "deseable" or (seccion == "obligatorio" and _tiene(n, MARCAS_REQUISITO))
            salida.append((linea, "encabezado", False))
            continue
        tipo = seccion
        if tipo == "obligatorio" and _tiene(n, MARCAS_DESEABLE):
            tipo = "deseable"
        req = en_req if en_req is not None else bool(_VINETA.match(linea))
        salida.append((linea, tipo, req))
    return salida


def lineas_clasificadas(texto: str) -> list[tuple[str, str]]:
    """[(línea original, tipo)], tipo ∈ {obligatorio, deseable, ofrecemos, campo, encabezado}."""
    return [(linea, tipo) for linea, tipo, _ in lineas_con_seccion(texto)]


def _parece_nombre_propio(tok: str, inicio_de_linea: bool, unico: bool) -> bool:
    if re.search(r"\d", tok):
        return True
    if inicio_de_linea and not unico:
        return bool(re.search(r"[A-ZÁÉÍÓÚÑ]", tok[1:]))  # "COBOL", "iOS"; no "Pasión"
    return bool(re.search(r"[A-ZÁÉÍÓÚÑ]", tok))


def terminos_no_catalogados(linea: str) -> list[str]:
    """Elementos de una línea de requisitos que no están en el catálogo (ver docstring del módulo)."""
    limpia = re.sub(r"\([^)]*\)", " ", _VINETA.sub("", linea)).strip().rstrip(".")
    salida: list[str] = []
    for k, elemento in enumerate(_SEPARADORES.split(limpia)):
        toks = elemento.split()
        if not toks or indice().buscar(elemento):
            continue
        quitados = 0
        while toks and (normalizar(toks[0]) in _RELLENO or re.fullmatch(r"\d+\+?", toks[0])):
            toks.pop(0)
            quitados += 1
        while toks and normalizar(toks[-1]) in _RELLENO:
            toks.pop()
        if not toks or len(toks) > 4:
            continue
        normas = [normalizar(t) for t in toks]
        if any(not t or t in _NO_TECNICO for t in normas) or not any(re.search(r"[a-z]", t) for t in normas):
            continue
        # el término empieza en la primera palabra con aspecto de nombre propio
        # ("Publicación en Google Play" → "Google Play")
        unico = len(toks) == 1
        inicio = next((i for i, t in enumerate(toks)
                       if _parece_nombre_propio(t, k == 0 and quitados == 0 and i == 0, unico)), None)
        if inicio is not None:
            salida.append(recortar(" ".join(toks[inicio:]), 60))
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

    def agregar(clave: str, termino: str, cid: str | None, categoria: str, tipo: str, linea: str,
                en_req: bool = True) -> None:
        texto = recortar(_VINETA.sub("", linea).strip(), 300)
        previo = acumulados.get(clave)
        if previo is None or (en_req and not previo["en_req"]):
            # La sección de requisitos/deseables manda sobre la descripción del puesto: "equipo de
            # geomática" en la introducción no vuelve obligatorio lo que la vacante pone como deseable.
            acumulados[clave] = {"termino": termino, "cid": cid, "categoria": categoria, "tipo": tipo,
                                 "texto": texto, "en_req": en_req}
        elif tipo == "obligatorio" and en_req == previo["en_req"]:
            previo["tipo"] = "obligatorio"

    no_catalogados = 0
    for linea, tipo, en_req in lineas_con_seccion(texto):
        if tipo not in ("obligatorio", "deseable"):
            continue
        n = normalizar(linea)
        if _FORMACION.search(n):
            cid = ID_FORMACION if ID_FORMACION in base.competencias else None
            agregar("formacion", "Formación afín", cid, "formacion", tipo, linea, en_req)
            continue
        if _EXPERIENCIA.search(n):
            agregar("experiencia", "Experiencia previa", None, "experiencia", tipo, linea, en_req)
        for cid in indice().buscar(linea):
            c = base.competencias[cid]
            agregar(cid, c.nombre_corto, cid, c.categoria, tipo, linea, en_req)
        if en_req and no_catalogados < MAX_NO_CATALOGADOS:
            for termino in terminos_no_catalogados(linea):
                clave = "nc:" + normalizar(termino)
                if clave not in acumulados:
                    if no_catalogados >= MAX_NO_CATALOGADOS:
                        break
                    no_catalogados += 1
                agregar(clave, termino, None, "tecnico", tipo, linea, en_req)
    return [RequisitoVacante(id=f"REQ{i:02d}", termino=d["termino"], competencia_id=d["cid"],
                             tipo=d["tipo"], categoria=d["categoria"], texto_original=d["texto"])
            for i, d in enumerate(acumulados.values(), start=1)]


# Palabras sueltas que el LLM corta de una frase blanda ("Capacidad de análisis" → "análisis"). Van por
# igualdad, no por subcadena: "análisis de malware" sí es técnico.
_BLANDAS_SUELTAS = {"analisis", "aprendizaje", "comunicacion", "actitud", "compromiso", "interes"}


def es_habilidad_blanda(termino: str) -> bool:
    n = normalizar(termino)
    return bool(n) and (n in _BLANDAS_SUELTAS or any(b in n for b in kb().habilidades_blandas))


def blandas_excluidas(ext: ExtraccionVacante | None) -> list[str]:
    """Términos del LLM que son habilidades blandas sin competencia en el catálogo (no cuentan)."""
    if ext is None:
        return []
    return list(dict.fromkeys(r.termino.strip() for r in ext.requisitos
                              if mapear_termino(r.termino) is None and es_habilidad_blanda(r.termino)))


def requisitos_llm(ext: ExtraccionVacante, texto: str) -> list[RequisitoVacante]:
    """Requisitos del LLM normalizados a competencias, unidos con los del barrido por alias
    (los que el LLM no vio). Obligatorio gana si la competencia aparece con ambos tipos
    ("AWS" en requisitos y "Certificación AWS" en deseables sigue siendo obligatorio)."""
    base = kb()
    acumulados: dict[str, dict] = {}
    for r in ext.requisitos:
        # El LLM marca como "formacion" líneas técnicas ("Infraestructura en AWS…"); solo es formación
        # si nombra licenciatura, ingeniería, carrera, etc.
        es_formacion = r.categoria == "formacion" and bool(_FORMACION.search(normalizar(r.termino)))
        cid = ID_FORMACION if es_formacion and ID_FORMACION in base.competencias \
            else mapear_termino(r.termino)
        if cid is None and es_habilidad_blanda(r.termino):
            continue  # no comprobable en un CV: se avisa aparte (blandas_excluidas)
        if cid is None and r.categoria == "tecnico" and indice().buscar(r.texto_original):
            continue  # "lenguajes como JavaScript, Python, C": cuentan las tecnologías (barrido), no la frase
        # Antialucinación (revisión M1): la cita debe existir en la vacante y, si es técnica, nombrar
        # el término. Un requisito inventado o inyectado no llega al motor ni cambia el porcentaje.
        if not cita_en_texto(r.texto_original, texto) or (
                r.categoria == "tecnico" and not cita_menciona(r.texto_original, r.termino, cid)):
            continue
        clave = cid or normalizar(r.termino)
        if not clave:
            continue
        if clave in acumulados:
            if r.tipo == "obligatorio":
                acumulados[clave]["tipo"] = "obligatorio"
            continue
        termino = base.competencias[cid].nombre_corto if cid and cid != ID_FORMACION else r.termino.strip()
        categoria = base.competencias[cid].categoria if cid and cid != ID_FORMACION \
            else r.categoria
        acumulados[clave] = {"termino": recortar(termino, 80), "cid": cid, "categoria": categoria,
                             "tipo": r.tipo, "texto": recortar(r.texto_original, 300)}
    for h in requisitos_heuristica(texto):
        clave = h.competencia_id or normalizar(h.termino)
        # los no catalogados del barrido no se agregan: el LLM ya extrae términos libres
        if clave not in acumulados and h.categoria not in ("experiencia",) and h.competencia_id is not None:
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
    blandas = blandas_excluidas(ext)
    aviso_blandas = ([f"No se cuentan en la compatibilidad las habilidades blandas que pide la vacante "
                      f"({lista_natural([b.lower() for b in blandas], 'y')}) porque no se pueden comprobar en un CV"]
                     if blandas else [])
    if perfil is None:
        return vac.model_copy(update={"avisos": aviso_blandas}) if aviso_blandas else vac
    from .inferencia import con_vista_previa, inferir
    mem, _ = inferir(perfil, vac)
    return con_vista_previa(vac, mem).model_copy(update={"avisos": aviso_blandas + avisos_cv_vacante(mem)})
