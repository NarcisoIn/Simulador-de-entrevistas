#!/usr/bin/env python3
"""Genera backend/tests/fixtures/cv_ejemplo.pdf (CV FICTICIO) desde cv_ejemplo.txt con reportlab.

Uso (desde la raíz del repo): cd backend; and uv run python ../scripts/generar_cv_ejemplo.py
Formato del TXT: 1.ª línea = nombre; líneas en MAYÚSCULAS o que terminan en ":" = encabezados;
líneas que empiezan con "-" o "•" = viñetas; el resto, párrafos.
"""
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

FIX = Path(__file__).resolve().parent.parent / "backend" / "tests" / "fixtures"


def es_encabezado(linea: str) -> bool:
    letras = [c for c in linea if c.isalpha()]
    return linea.endswith(":") or (len(letras) >= 3 and all(c.isupper() for c in letras))


def construir(origen: Path, destino: Path) -> None:
    lineas = [ln.rstrip() for ln in origen.read_text(encoding="utf-8").splitlines()]
    css = getSampleStyleSheet()
    titulo = ParagraphStyle("t", parent=css["Title"], fontSize=18, spaceAfter=4)
    h = ParagraphStyle("h", parent=css["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    normal = ParagraphStyle("n", parent=css["Normal"], fontSize=10, leading=13)
    story, viñetas = [], []

    def cerrar_lista():
        if viñetas:
            story.append(ListFlowable([ListItem(Paragraph(escape(v), normal), leftIndent=12) for v in viñetas],
                                      bulletType="bullet", start="•", leftIndent=12))
            viñetas.clear()

    primera = True
    for ln in lineas:
        s = ln.strip()
        if not s:
            cerrar_lista()
            continue
        if primera:
            story.append(Paragraph(escape(s), titulo))
            primera = False
        elif s[0] in "-•*":
            viñetas.append(s.lstrip("-•* ").strip())
        elif es_encabezado(s):
            cerrar_lista()
            story.append(Paragraph(escape(s.rstrip(":")), h))
        else:
            cerrar_lista()
            story.append(Paragraph(escape(s), normal))
            story.append(Spacer(1, 2))
    cerrar_lista()
    doc = SimpleDocTemplate(str(destino), pagesize=letter, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=1.8 * cm, title="CV de ejemplo (ficticio)",
                            author="Simulador de entrevistas")
    doc.build(story)


def main() -> int:
    origen, destino = FIX / "cv_ejemplo.txt", FIX / "cv_ejemplo.pdf"
    if not origen.exists():
        print(f"No existe {origen}; nada que generar.", file=sys.stderr)
        return 1
    construir(origen, destino)
    print(f"PDF generado: {destino.relative_to(FIX.parent.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
