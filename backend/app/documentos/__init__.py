"""Lectura de subidas en memoria y extracción de texto de PDF/TXT (§3.4 paso 1 y §8)."""
from __future__ import annotations

import io
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from python_multipart.multipart import MultipartParser, parse_options_header
from starlette.requests import Request

from app.api.errores import ApiError

log = logging.getLogger("simulador.documentos")

MIN_CHARS = 200
MIN_CHARS_PAGINA = 20
OVERHEAD_MULTIPART = 64 * 1024


@dataclass(repr=False)
class ArchivoSubido:
    nombre: str
    datos: bytes = field(repr=False)


@dataclass(repr=False)
class Documento:
    texto: str = field(repr=False)
    paginas: int
    paginas_con_texto: int


def _grande(max_bytes: int) -> ApiError:
    mb = max_bytes / (1024 * 1024)
    return ApiError(413, "archivo_grande", f"El archivo supera el límite de {mb:g} MB.")


def _tipo() -> ApiError:
    return ApiError(415, "tipo_no_soportado", "Solo se aceptan archivos PDF o TXT.")


def nombre_seguro(nombre: str) -> str:
    """Basename sin rutas ni caracteres de control, máximo 120 caracteres."""
    base = re.split(r"[\\/]", nombre or "")[-1]
    base = "".join(c for c in base if unicodedata.category(c)[0] != "C").strip()
    return (base or "archivo")[:120]


async def leer_archivo_multipart(request: Request, campo: str, max_bytes: int) -> ArchivoSubido:
    """Parsea multipart/form-data desde request.stream(), en memoria, cortando al pasar el límite.

    No usa UploadFile (que pasa a un archivo temporal en disco a partir de 1 MB).
    """
    ctype, params = parse_options_header(request.headers.get("content-type", ""))
    boundary = params.get(b"boundary")
    if ctype != b"multipart/form-data" or not boundary:
        raise ApiError(422, "entrada_invalida", "Envía el archivo como multipart/form-data.")
    largo = request.headers.get("content-length")
    if largo and largo.isdigit() and int(largo) > max_bytes + OVERHEAD_MULTIPART:
        raise _grande(max_bytes)

    estado: dict = {"hdr_campo": b"", "hdr_valor": b"", "headers": {}, "actual": None}
    encontrado: dict = {}
    buf = io.BytesIO()

    def on_part_begin():
        estado["headers"] = {}
        estado["actual"] = None

    def on_header_field(data, start, end):
        estado["hdr_campo"] += data[start:end]

    def on_header_value(data, start, end):
        estado["hdr_valor"] += data[start:end]

    def on_header_end():
        estado["headers"][estado["hdr_campo"].lower()] = estado["hdr_valor"]
        estado["hdr_campo"] = estado["hdr_valor"] = b""

    def on_headers_finished():
        _, disp = parse_options_header(estado["headers"].get(b"content-disposition", b""))
        if disp.get(b"name") == campo.encode() and b"filename" in disp and "nombre" not in encontrado:
            estado["actual"] = "archivo"
            encontrado["nombre"] = disp[b"filename"].decode("utf-8", "replace")

    def on_part_data(data, start, end):
        if estado["actual"] == "archivo":
            buf.write(data[start:end])
            if buf.tell() > max_bytes:
                raise _grande(max_bytes)

    parser = MultipartParser(boundary, {
        "on_part_begin": on_part_begin, "on_header_field": on_header_field,
        "on_header_value": on_header_value, "on_header_end": on_header_end,
        "on_headers_finished": on_headers_finished, "on_part_data": on_part_data,
    })
    total = 0
    try:
        async for chunk in request.stream():
            total += len(chunk)
            if total > max_bytes + OVERHEAD_MULTIPART:
                raise _grande(max_bytes)
            parser.write(chunk)
        parser.finalize()
    except ApiError:
        buf.close()
        raise
    except Exception:
        buf.close()
        raise ApiError(422, "entrada_invalida", "No se pudo leer el archivo enviado.")
    if "nombre" not in encontrado:
        raise ApiError(422, "entrada_invalida", f"Falta el campo '{campo}' con el archivo.")
    datos = buf.getvalue()
    buf.close()
    return ArchivoSubido(nombre=nombre_seguro(encontrado["nombre"]), datos=datos)


def extraer_texto(nombre: str, datos: bytes, max_paginas: int) -> Documento:
    """Bloqueante (CPU): llamar con asyncio.to_thread. Valida extensión y magic bytes."""
    ext = nombre.lower().rsplit(".", 1)[-1] if "." in nombre else ""
    if ext == "pdf":
        if not datos.startswith(b"%PDF-"):
            raise _tipo()
        return _pdf(datos, max_paginas)
    if ext == "txt":
        if datos.startswith(b"%PDF-") or b"\x00" in datos[:4096]:
            raise _tipo()
        try:
            texto = datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ApiError(415, "tipo_no_soportado", "El archivo TXT debe estar en UTF-8.")
        texto = texto.replace("\r\n", "\n").strip()
        if len(texto) < MIN_CHARS:
            raise ApiError(422, "texto_vacio", "El archivo no tiene suficiente texto para analizarlo.")
        return Documento(texto=texto, paginas=1, paginas_con_texto=1)
    raise _tipo()


MAX_CONTENIDO_PAGINA = 5 * 1024 * 1024  # bytes descomprimidos por página; un CV real usa < 200 KB


def _sin_bomba(doc) -> None:
    """Rechaza bombas de descompresión: un flujo Flate de 500 KB puede inflarse a cientos de MB y
    `get_text` consume ~25× eso en RAM. Se descomprime con tope, sin materializar el flujo completo.
    ponytail: solo revisa los flujos de contenido de cada página, no los XObject anidados; si hace
    falta, recorrer también los `/XObject` de tipo Form con el mismo tope."""
    import zlib

    for page in doc:
        total = 0
        for xref in page.get_contents():
            filtro = doc.xref_get_key(xref, "Filter")[1]
            raw = doc.xref_stream_raw(xref) or b""
            if "FlateDecode" not in filtro:
                total += len(raw)
            else:
                d = zlib.decompressobj()
                try:
                    total += len(d.decompress(raw, MAX_CONTENIDO_PAGINA + 1 - total))
                except zlib.error:
                    continue  # flujo corrupto: get_text lo tratará como página sin texto
            if total > MAX_CONTENIDO_PAGINA:
                raise ApiError(422, "pdf_invalido", "El PDF tiene contenido anómalo y no se puede procesar.")


def _pdf(datos: bytes, max_paginas: int) -> Documento:
    import pymupdf

    try:
        doc = pymupdf.open(stream=datos, filetype="pdf")
    except Exception:
        return _pdf_pypdf(datos, max_paginas)
    try:
        if doc.needs_pass or doc.is_encrypted:
            raise ApiError(422, "pdf_cifrado", "El PDF está protegido con contraseña. Sube una versión sin protección.")
        n = doc.page_count
        if n == 0:
            raise ApiError(422, "pdf_invalido", "El PDF no tiene páginas.")
        if n > max_paginas:
            raise ApiError(422, "demasiadas_paginas", f"El PDF tiene más de {max_paginas} páginas.")
        _sin_bomba(doc)
        paginas = []
        for page in doc:
            try:
                paginas.append(page.get_text("text", sort=True))
            except Exception:
                paginas.append("")
    finally:
        doc.close()
    return _documento(paginas)


def _pdf_pypdf(datos: bytes, max_paginas: int) -> Documento:
    """Respaldo si PyMuPDF no puede abrir el archivo."""
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(datos))
        if reader.is_encrypted:
            raise ApiError(422, "pdf_cifrado", "El PDF está protegido con contraseña. Sube una versión sin protección.")
        if len(reader.pages) == 0:
            raise ApiError(422, "pdf_invalido", "El PDF no tiene páginas.")
        if len(reader.pages) > max_paginas:
            raise ApiError(422, "demasiadas_paginas", f"El PDF tiene más de {max_paginas} páginas.")
        paginas = [(p.extract_text() or "") for p in reader.pages]
    except ApiError:
        raise
    except Exception:
        raise ApiError(422, "pdf_invalido", "El PDF está dañado o no se puede leer.")
    return _documento(paginas)


def _documento(paginas: list[str]) -> Documento:
    limpias = [re.sub(r"[ \t]+", " ", p).strip() for p in paginas]
    texto = "\n\n".join(p for p in limpias if p)
    con_texto = sum(1 for p in limpias if len(p) >= MIN_CHARS_PAGINA)
    if len(texto) < MIN_CHARS:
        raise ApiError(422, "pdf_sin_texto", "El PDF parece escaneado. Pega el texto o sube una versión "
                                             "con texto seleccionable.")
    return Documento(texto=texto, paginas=len(paginas), paginas_con_texto=con_texto)
