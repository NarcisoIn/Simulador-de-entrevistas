"""Base de conocimientos, evidencia, MYCIN, difuso, planificador, repregunta, evaluación y habla."""
import pytest
import yaml

from app.modelos import Conclusion, Habilidad, Palabra, PerfilCV, Proyecto, RespuestaRegistrada
from app.se import ErrorBaseConocimiento, kb, metricas_habla, necesita_repregunta, planificar
from app.se.base_conocimiento import RUTA_YAML, cargar_texto
from app.se.difuso import etiqueta_compatibilidad, grados_compatibilidad, nivel_area, nivel_pregunta
from app.se.evaluacion import puntaje_pregunta
from app.se.evidencia import verificar
from app.se.habla import f_muletillas, f_ritmo
from app.se.motor import combinar_fc

# ---- base de conocimientos ----------------------------------------------------------------


def test_base_conocimientos_valida():
    base = kb()
    assert len(base.competencias) >= 35
    for c in base.competencias.values():
        assert 3 <= len(c.conceptos_clave) <= 6
        assert set(c.implica + c.relacionadas) <= set(base.competencias)
        assert c.guia and c.consejo_entrevista.texto and c.plan_brecha.accion


def _yaml_modificado(cambio) -> str:
    datos = yaml.safe_load(RUTA_YAML.read_text(encoding="utf-8"))
    comps = {c["id"]: c for c in datos["competencias"]}
    cambio(comps, datos)
    return yaml.safe_dump(datos, allow_unicode=True)


@pytest.mark.parametrize("cambio,mensaje", [
    (lambda c, d: c["javascript"].update(implica=["typescript"]), "ciclo"),  # typescript ⇒ javascript
    (lambda c, d: c["python"].update(implica=["fortran_inexistente"]), "inexistente"),
    (lambda c, d: d["competencias"].append(dict(c["python"])), "repetido"),
    (lambda c, d: c["python"].update(conceptos_clave=c["python"]["conceptos_clave"][:2]), "conceptos_clave"),
])
def test_yaml_roto_se_rechaza(cambio, mensaje):
    with pytest.raises(ErrorBaseConocimiento, match=mensaje):
        cargar_texto(_yaml_modificado(cambio))


def test_yaml_con_sintaxis_invalida():
    with pytest.raises(ErrorBaseConocimiento, match="sintaxis"):
        cargar_texto("competencias: [python\nversion: 1")


# ---- verificación de evidencia (antialucinación) -------------------------------------------

CV = ("Desarrollé una API REST con FastAPI y PostgreSQL.\n"
      "Desplegué el servicio con Docker en un servidor Linux.\n")


def test_cita_literal_se_acepta():
    assert verificar("Docker", "Desplegué el servicio con Docker", "docker", CV) == \
        "Desplegué el servicio con Docker en un servidor Linux."


def test_cita_inventada_se_rechaza():
    assert verificar("AWS", "Certificado AWS Solutions Architect", "aws", CV) is None
    assert verificar("Kubernetes", "Orquesté clústeres con Kubernetes", None, CV) is None


def test_cita_real_que_no_menciona_la_habilidad_no_la_prueba():
    # La cita existe, pero habla de FastAPI, no de AWS: no sirve como evidencia de AWS
    assert verificar("AWS", "Desarrollé una API REST con FastAPI", "aws", CV) is None


# ---- MYCIN y difuso --------------------------------------------------------------------------


def test_combinacion_mycin():
    assert combinar_fc([0.7, 0.4]) == 0.82
    assert combinar_fc([0.4, 0.7]) == 0.82  # conmutativa
    assert combinar_fc([0.5, 0.5, 0.5]) == 0.875
    assert combinar_fc([1.0, 0.4]) == 1.0  # tope
    assert combinar_fc([]) == 0.0


@pytest.mark.parametrize("p,grados,etiqueta", [
    (0, (1.0, 0.0, 0.0), "Baja"),
    (35, (1.0, 0.0, 0.0), "Baja"),
    (42.5, (0.5, 0.5, 0.0), "Moderada"),  # empate: gana la superior
    (50, (0.0, 1.0, 0.0), "Moderada"),
    (65, (0.0, 1.0, 0.0), "Moderada"),
    (68, (0.0, 0.8, 0.2), "Moderada"),  # ejemplo de §3.5
    (72.5, (0.0, 0.5, 0.5), "Alta"),
    (80, (0.0, 0.0, 1.0), "Alta"),
    (100, (0.0, 0.0, 1.0), "Alta"),
])
def test_compatibilidad_difusa_en_fronteras(p, grados, etiqueta):
    g = grados_compatibilidad(p)
    assert (g.baja, g.moderada, g.alta) == grados
    assert etiqueta_compatibilidad(p) == etiqueta


@pytest.mark.parametrize("p,pregunta,area", [
    (45, "Insuficiente", "Por reforzar"), (52.5, "Parcial", "En desarrollo"),
    (70, "Parcial", "En desarrollo"), (75, "Sólida", "Sólido"), (80, "Sólida", "Sólido"),
])
def test_desempeno_difuso_en_fronteras(p, pregunta, area):
    assert nivel_pregunta(p) == pregunta and nivel_area(p) == area


# ---- planificador y repregunta --------------------------------------------------------------


def concl(cid: str, estado: str, tipo: str = "obligatorio") -> Conclusion:
    return Conclusion(requisito_id=f"R-{cid}", titulo=cid, competencia_id=cid, tipo=tipo, estado=estado,
                      fc=1.0 if estado == "cubierto" else 0.0, chip="Cubierto", evidencia=None,
                      explicacion="", reglas=[])


CONCLUSIONES = [concl("git", "cubierto", "deseable"), concl("aws", "omision", "deseable"),
                concl("sql", "inferido"), concl("docker", "omision"), concl("python", "cubierto"),
                concl("formacion_afin", "cubierto")]  # la formación no es entrevistable


def test_planificador_orden_y_pregunta_de_proyecto():
    perfil = PerfilCV(texto="", proyectos=[Proyecto(nombre="Gestor", tecnologias=["Python"])])
    plan = planificar(CONCLUSIONES, perfil, 6)
    ids = [q.competencia_id for q in plan.preguntas]
    # calentamiento (cubierta obligatoria de mayor peso), brecha obl., cubierta obl., brecha des., cubierta des.
    assert ids == ["python", "docker", "sql", "aws", "git", "proyecto"]
    assert plan.total == 6
    assert [q.objetivo for q in plan.preguntas] == ["cubierta", "brecha", "cubierta", "brecha", "cubierta",
                                                     "proyecto"]
    assert plan.preguntas[-1].area_id is None and "Gestor" in plan.preguntas[-1].pregunta_semilla


def test_planificador_sin_proyecto_si_n_menor_a_5_y_nunca_repite_pregunta():
    perfil = PerfilCV(texto="")
    assert [q.competencia_id for q in planificar(CONCLUSIONES, perfil, 3).preguntas] == \
        ["python", "docker", "sql"]
    plan = planificar(CONCLUSIONES[:2], perfil, 5)  # solo 2 candidatas para 4 técnicas
    semillas = [q.pregunta_semilla for q in plan.preguntas]
    assert len(semillas) == len(set(semillas))  # regresión: la pregunta de JavaScript salía dos veces
    esperadas = len(kb().competencias["aws"].preguntas_semilla) + len(kb().competencias["git"].preguntas_semilla)
    assert [q.competencia_id for q in plan.preguntas][-1] == "proyecto"
    assert len(plan.preguntas) == min(4, esperadas) + 1  # el plan se acorta en vez de repetir


def test_planificador_completa_con_habilidades_del_cv():
    perfil = PerfilCV(texto="", habilidades=[
        Habilidad(termino="Docker", competencia_id="docker", evidencia="Docker", origen="alias")])
    plan = planificar(CONCLUSIONES[:2], perfil, 8)
    assert "docker" in [q.competencia_id for q in plan.preguntas]  # la vacante no alcanzaba para 7
    semillas = [q.pregunta_semilla for q in plan.preguntas]
    assert len(semillas) == len(set(semillas))


def test_cada_pregunta_se_califica_con_sus_conceptos():
    from app.se.planificador import conceptos_de_pregunta
    py = kb().competencias["python"]
    dep = next(x for x in py.preguntas_semilla if "dependencias" in x)
    assert [c.id for c in conceptos_de_pregunta(py, dep)] == ["entornos"]
    js = kb().competencias["javascript"]
    assert {c.id for c in conceptos_de_pregunta(js, js.preguntas_semilla[0])} == {"asincronia", "event_loop"}


def test_necesita_repregunta():
    pregunta = planificar([concl("docker", "omision")], PerfilCV(texto=""), 1).preguntas[0]
    assert necesita_repregunta("Docker sirve para contenedores.", pregunta)  # < 20 palabras
    larga_sin_conceptos = " ".join(["Es una herramienta muy usada en la industria por muchos equipos"] * 2)
    assert necesita_repregunta(larga_sin_conceptos, pregunta)
    buena = ("Una imagen es la plantilla inmutable y el contenedor es una instancia en ejecución; "
             "uso volúmenes para la persistencia de datos y expongo el puerto del servicio en la red.")
    assert not necesita_repregunta(buena, pregunta)


# ---- evaluación y habla -------------------------------------------------------------------------


def test_puntaje_pregunta():
    assert puntaje_pregunta(4, 4, 2, 2) == 100
    assert puntaje_pregunta(0, 4, 0, 0) == 0
    assert puntaje_pregunta(2, 4, 1, 2) == 60  # 100·(0.5·0.5 + 0.3·0.5 + 0.2·1)
    assert puntaje_pregunta(1, 4, 1, 1) == 38  # 100·(0.125 + 0.15 + 0.1) = 37.5 ⇒ 38 (no al par)


def test_funciones_de_ritmo_y_muletillas():
    assert f_ritmo(130) == 1.0 and f_ritmo(70) == 0.0 and f_ritmo(90) == 0.5 and f_ritmo(190) == 0.5
    assert f_muletillas(1.0) == 1.0 and f_muletillas(3.5) == 0.5 and f_muletillas(6) == 0.0


def test_metricas_habla():
    plan = planificar([concl("docker", "omision")], PerfilCV(texto=""), 1)
    pid = plan.preguntas[0].id
    # 20 palabras de 0.4 s cada 0.5 s, con un hueco de 5 s después de la décima
    palabras = [Palabra(texto="p", inicio=i * 0.5 + (5 if i >= 10 else 0),
                        fin=i * 0.5 + 0.4 + (5 if i >= 10 else 0)) for i in range(20)]
    voz = RespuestaRegistrada(pregunta_id=pid, es_repregunta=False, texto_reclutador="",
                              texto="O sea, eh, Docker usa imágenes. Bueno, y contenedores.",
                              origen="voz", palabras=palabras, t=0)
    texto = voz.model_copy(update={"origen": "texto", "palabras": []})
    h = metricas_habla([voz, texto], plan)
    assert h.ppm == round(20 / (14.9 / 60))  # 81
    assert h.pausas_largas == 1 and h.pausas_en_preguntas == [1]
    assert h.muletillas_total == 3  # "o sea", "eh", "bueno" al inicio de oración
    assert (h.respuestas_voz_n, h.respuestas_texto_n) == (1, 1)
    assert metricas_habla([texto], plan) is None


def test_es_respuesta_vacia():
    from app.se import es_respuesta_vacia
    assert all(es_respuesta_vacia(t) for t in ("Sí", "si.", "Sí, claro", "ok"))
    assert not es_respuesta_vacia("Sí, usé Docker en mi proyecto de servicios")


def test_proyectos_sin_vinetas():
    from app.se.perfil import proyectos_heuristica, secciones
    cv = ("PROYECTOS TÉCNICOS\nHomelab de seguridad\nFedora · Docker\n"
          "Implementación de un servidor personal con reglas de firewall y auditorías,\n"
          "validado con Lynis.\nInPrint - Servidor de impresión\nPython · Docker\n")
    assert [p.nombre for p in proyectos_heuristica(secciones(cv))] == ["Homelab de seguridad", "InPrint"]


def test_vacante_soc_reconoce_herramientas():
    from app.se import resumir_vacante
    v = resumir_vacante("Requisitos:\nMISP y SOAR\nSimulación de amenazas con Caldera\n"
                        "Dispositivos de protección perimetral\nAnálisis de tráfico de red\n", None, None)
    assert {"siem", "pentesting", "firewalls", "tcp_ip"} <= {r.competencia_id for r in v.requisitos}
