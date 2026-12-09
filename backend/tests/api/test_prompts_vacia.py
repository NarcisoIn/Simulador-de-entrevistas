from types import SimpleNamespace

from app.ia.prompts import instruccion_turno


def _p():
    return SimpleNamespace(competencia="Docker", indice=2, objetivo="tecnica", pregunta_semilla="¿Qué es una imagen?")


def test_pregunta_nueva_el_llm_solo_reacciona():
    # La pregunta del plan la dice el sistema textual: el LLM no la redacta ni hace otra.
    for vacia in (False, True):
        ins = instruccion_turno(_p(), es_repregunta=False, primera=False, total=5, vacia=vacia)
        assert "NO hagas ninguna pregunta" in ins and "¿Qué es una imagen?" not in ins


def test_instruccion_reformula_un_si():
    rep = instruccion_turno(_p(), es_repregunta=True, primera=False, total=5, vacia=True)
    assert "otro ángulo" in rep and "«¿Qué es una imagen?»" in rep


def test_repregunta_no_cambia_de_tema():
    rep = instruccion_turno(_p(), es_repregunta=True, primera=False, total=5)
    assert "solo de Docker" in rep
