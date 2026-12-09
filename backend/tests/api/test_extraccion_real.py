"""Regresiones de un análisis real: CV con "sin CMS", vacante larga y JSON truncado del LLM."""
from app.ia.llm import _cerrar_truncado
from app.modelos import ExtraccionVacante, RequisitoLLM
from app.se.normalizador import indice
from app.se.vacante import requisitos_heuristica, requisitos_llm


def test_cms_no_es_wordpress():
    frase = "Despliegue de un frontend moderno prescindiendo de CMS tradicionales"
    assert "wordpress" not in indice().buscar(frase)


def test_json_truncado_conserva_requisitos_completos():
    cortado = ('{"puesto": "X", "requisitos": [{"termino": "Linux", "tipo": "obligatorio", '
               '"categoria": "tecnico", "texto_original": "Linux"}, {"termino": "AWS", "ti')
    ext = ExtraccionVacante.model_validate_json(_cerrar_truncado(cortado))
    assert [r.termino for r in ext.requisitos] == ["Linux"]


VACANTE = """Requisitos
Licenciatura en Ingeniería en Sistemas o afín.
Infraestructura en AWS y servidores Linux.
Deseable
Certificación AWS (Solutions Architect).
"""


def test_obligatorio_gana_y_formacion_solo_si_es_estudio():
    ext = ExtraccionVacante(requisitos=[
        RequisitoLLM(termino="Licenciatura en Ingeniería en Sistemas o afín", tipo="obligatorio",
                     categoria="formacion", texto_original="Licenciatura en Ingeniería en Sistemas o afín."),
        RequisitoLLM(termino="AWS", tipo="obligatorio", categoria="formacion",
                     texto_original="Infraestructura en AWS y servidores Linux."),
        RequisitoLLM(termino="Certificación AWS", tipo="deseable", categoria="formacion",
                     texto_original="Certificación AWS (Solutions Architect)."),
    ])
    tipos = {r.competencia_id: r.tipo for r in requisitos_llm(ext, VACANTE)}
    assert tipos["formacion_afin"] == "obligatorio"
    assert tipos["aws"] == "obligatorio"
    assert {r.competencia_id: r.tipo for r in requisitos_heuristica(VACANTE)}["aws"] == "obligatorio"


def test_habilidad_fuera_de_catalogo_con_cita_inexacta():
    from app.se.evidencia import verificar
    cv = "Sistemas Operativos: Fedora • Ubuntu • Kali Linux • Windows 11.\nRedes: TCP/IP • SSH."
    assert verificar("Kali Linux", "Sistemas Operativos: Kali Linux", None, cv)
    assert verificar("SSH", "Redes: SSH", None, cv)
    assert verificar("Kubernetes", "Kubernetes", None, cv) is None


def test_frase_larga_con_tecnologias_cuenta_por_tecnologia():
    linea = "Conocimientos de programación en uno o más lenguajes, como JavaScript, Python, C"
    ext = ExtraccionVacante(requisitos=[RequisitoLLM(termino=linea, tipo="obligatorio", categoria="tecnico",
                                                     texto_original=linea)])
    reqs = requisitos_llm(ext, "Requisitos\n" + linea + "\n")
    assert all(r.competencia_id for r in reqs) and {"javascript", "python"} <= {r.competencia_id for r in reqs}


def test_seccion_deseable_manda_sobre_la_introduccion():
    texto = ("Dirige un equipo de desarrollo y geomática.\n\nRequisitos\nLinux y Docker.\nPython.\n\n"
             "Deseable\nConocimiento de datos geoespaciales.\n")
    assert {r.competencia_id: r.tipo for r in requisitos_heuristica(texto)}["gis"] == "deseable"


def test_difuso_no_confunde_palabras_con_alias_cercanos():
    idx = indice()
    for frase in ["Revisé los acentos del texto", "Cientos de usuarios", "Cada elemento de la lista",
                  "Visual Studio Code", "Exchange de estudiantes", "Cursor de base de datos",
                  "Garantizar la disponibilidad"]:
        assert idx.buscar(frase) == {}, frase
    assert "docker" in idx.buscar("Docker container")          # plural/singular sigue valiendo
    assert "kubernetes" in idx.buscar("Despliegue en kubernets")  # errata sigue valiendo


def test_palabra_blanda_suelta_no_cuenta_como_requisito():
    texto = "Requisitos\nCapacidad de análisis y uso de Git.\nPython.\n"
    ext = ExtraccionVacante(requisitos=[RequisitoLLM(termino="análisis", tipo="obligatorio", categoria="tecnico",
                                                     texto_original="Capacidad de análisis")])
    assert "análisis" not in {r.termino for r in requisitos_llm(ext, texto)}


def test_respuesta_correcta_a_su_pregunta_no_sale_insuficiente():
    """Regresión del reporte real: requirements.txt + entorno virtual salía «Insuficiente» porque se
    calificaba contra los 5 conceptos de Python (tuplas, generadores…) y no contra lo preguntado."""
    from app.modelos import Concepto, PreguntaPlan
    from app.se.base_conocimiento import kb
    from app.se.evaluacion import evaluacion_simulada, limpiar_llm, puntaje_pregunta, tema_de
    from app.se.planificador import conceptos_de_pregunta
    py = kb().competencias["python"]
    semilla = next(x for x in py.preguntas_semilla if "dependencias" in x)
    p = PreguntaPlan(indice=1, id="Q01-PYTHON", competencia_id="python", competencia=py.nombre, area_id=py.area,
                     objetivo="cubierta", evidencia_cv=None, guia=py.guia, pregunta_semilla=semilla,
                     conceptos=[Concepto(id=c.id, texto=c.texto) for c in conceptos_de_pregunta(py, semilla)])
    resp = ("Mediante un archivo de Requirements.txt, para que la persona que tenga el proyecto cree un entorno "
            "virtual y ejecute la instalación de todas las dependencias para la ejecución del proyecto.")
    ev = evaluacion_simulada(resp, p)
    assert ev.conceptos_cubiertos == ["entornos"]
    assert puntaje_pregunta(1, len(p.conceptos), ev.correccion, ev.especificidad) >= 70
    assert tema_de(p) == "Entornos virtuales y dependencias"
    assert limpiar_llm("decisiones técnicas y 轧") == "decisiones técnicas y"
