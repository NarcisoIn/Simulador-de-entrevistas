"""Revisión A1: un PDF pequeño cuyo contenido se infla a cientos de MB se rechaza sin agotar la RAM."""
import zlib

import pymupdf
import pytest

from app.api.errores import ApiError
from app.documentos import extraer_texto


def _pdf_con_contenido(contenido: bytes) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Ana Prueba Ficticia, Ingeniería en Sistemas, Python y FastAPI. " * 3)
    xref = page.get_contents()[0]
    doc.update_stream(xref, contenido)  # pymupdf lo comprime con FlateDecode
    return doc.tobytes(deflate=True)


def test_pdf_bomba_se_rechaza():
    datos = _pdf_con_contenido(b"0 0 m\n" * (20 * 1024 * 1024 // 6))  # ~20 MB descomprimidos
    assert len(datos) < 200_000
    with pytest.raises(ApiError) as exc:
        extraer_texto("cv.pdf", datos, 10)
    assert exc.value.codigo == "pdf_invalido"


def test_pdf_normal_pasa():
    doc = pymupdf.open()
    page = doc.new_page()
    for i in range(12):
        page.insert_text((72, 72 + 18 * i), "Ana Prueba Ficticia. Ingeniería en Sistemas. Python, FastAPI y Docker.")
    assert "FastAPI" in extraer_texto("cv.pdf", doc.tobytes(deflate=True), 10).texto
