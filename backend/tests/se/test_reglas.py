"""Reglas R01–R10, porcentaje y determinismo del diagnóstico (§3.5).

Cada prueba arma la memoria de trabajo con los hechos mínimos, corre el motor completo hasta el
punto fijo y revisa la conclusión y el FC de la regla bajo prueba.
"""
from pathlib import Path

import pytest

from app.modelos import Formacion, Habilidad, PerfilCV, Proyecto, RequisitoVacante
from app.se import construir_perfil, diagnosticar, kb, resumir_vacante
from app.se.hechos import MemoriaTrabajo
from app.se.motor import ejecutar, porcentaje, redondear
from app.se.reglas import REGLAS, dictaminar

FIXTURES = Path(__file__).parent.parent / "fixtures"


def hab(cid: str, termino: str, evidencia: str | None = None) -> Habilidad:
    return Habilidad(competencia_id=cid, termino=termino, evidencia=evidencia or f"Usé {termino}.",
                     origen="alias")


def req(rid: str, termino: str, cid: str | None, tipo: str = "obligatorio",
        categoria: str = "tecnico") -> RequisitoVacante:
    return RequisitoVacante(id=rid, termino=termino, competencia_id=cid, tipo=tipo, categoria=categoria,
                            texto_original=termino)


def correr(reqs, habilidades=(), texto="", formacion=None, proyectos=(), pasantes=False):
    perfil = PerfilCV(texto=texto, habilidades=list(habilidades), formacion=formacion or Formacion(),
                      proyectos=list(proyectos))
    mem = MemoriaTrabajo(kb=kb(), perfil=perfil, requisitos=list(reqs), acepta_pasantes=pasantes)
    return mem, ejecutar(mem, REGLAS)


def coberturas(mem, rid, regla):
    return [c.fc for c in mem.coberturas_de(rid) if c.regla_id == regla]


def test_r01_evidencia_directa():
    mem, traza = correr([req("REQ01", "Python", "python")], [hab("python", "Python")])
    assert coberturas(mem, "REQ01", "R01") == [1.0]
    f = mem.finales["REQ01"]
    assert (f.fc, f.estado, f.evidencia) == (1.0, "cubierto", "Usé Python.")
    assert traza[0].regla_id == "R01"  # prioridad 100: dispara primero


def test_r01_no_usa_habilidad_no_verificada():
    h = hab("python", "Python").model_copy(update={"verificada": False})
    mem, _ = correr([req("REQ01", "Python", "python")], [h])
    assert coberturas(mem, "REQ01", "R01") == []


def test_r02_implicacion_uno_y_dos_saltos():
    # FastAPI ⇒ Python (1 salto, 0.7); Cisco ⇒ enrutamiento ⇒ TCP/IP (2 saltos, 0.49)
    mem, _ = correr([req("REQ01", "Python", "python"), req("REQ02", "TCP/IP", "tcp_ip")],
                    [hab("fastapi", "FastAPI"), hab("cisco", "Cisco")])
    assert coberturas(mem, "REQ01", "R02") == [0.7]
    assert mem.finales["REQ01"].estado == "inferido"
    assert coberturas(mem, "REQ02", "R02") == [0.49]
    assert mem.finales["REQ02"].estado == "parcial"


def test_r03_transferible_es_simetrica():
    mem, _ = correr([req("REQ01", "PostgreSQL", "postgresql"), req("REQ02", "Flask", "flask")],
                    [hab("mysql", "MySQL"), hab("fastapi", "FastAPI")])
    assert coberturas(mem, "REQ01", "R03") == [0.4]  # postgresql.relacionadas incluye mysql
    assert coberturas(mem, "REQ02", "R03") == [0.4]  # fastapi.relacionadas incluye flask
    assert mem.finales["REQ01"].estado == "parcial"


@pytest.mark.parametrize("carrera,fc", [
    ("Ingeniería en Sistemas Computacionales", 1.0),
    ("Ingeniería Electrónica", 0.6),
    ("Licenciatura en Contaduría", None),
])
def test_r04_formacion_afin(carrera, fc):
    mem, _ = correr([req("REQ01", "Ingeniería en Sistemas o afín", "formacion_afin", categoria="formacion")],
                    texto=f"{carrera}, TecNM.", formacion=Formacion(carrera=carrera, estatus="pasante"),
                    pasantes=True)
    assert coberturas(mem, "REQ01", "R04") == ([fc] if fc else [])
    if fc == 1.0:
        assert mem.finales["REQ01"].estado == "cubierto"
    if fc is None:
        assert mem.finales["REQ01"].estado == "omision"


def test_r05_no_catalogado_literal():
    mem, _ = correr([req("REQ01", "Terraform", None), req("REQ02", "Ansible", None)],
                    texto="Automaticé la infraestructura con Terraform.")
    assert coberturas(mem, "REQ01", "R05") == [0.8]
    assert mem.finales["REQ01"].evidencia == "Automaticé la infraestructura con Terraform."
    assert mem.finales["REQ01"].estado == "cubierto"
    assert coberturas(mem, "REQ02", "R05") == []  # no aparece en el CV


def test_r06_experiencia_por_proyectos():
    reqs = [req("REQ01", "Python", "python"),
            req("REQ02", "1 año de experiencia en backend", None, categoria="experiencia")]
    proyecto = Proyecto(nombre="Gestor de tareas", descripcion="API de tareas", tecnologias=["Python"])
    mem, _ = correr(reqs, texto="Gestor de tareas: API de tareas en Python.", proyectos=[proyecto])
    assert coberturas(mem, "REQ02", "R06") == [0.5]
    assert mem.finales["REQ02"].estado == "parcial"


def test_r06_sin_proyectos_no_dispara():
    reqs = [req("REQ01", "Python", "python"),
            req("REQ02", "1 año de experiencia", None, categoria="experiencia")]
    mem, _ = correr(reqs)
    assert coberturas(mem, "REQ02", "R06") == []


def test_r07_combina_con_mycin():
    # Docker: R02 desde Docker Compose (0.7) y R03 transferible (0.4) ⇒ 0.7 + 0.4·0.3 = 0.82
    mem, traza = correr([req("REQ01", "Docker", "docker")],
                        [hab("docker_compose", "Docker Compose"), hab("kubernetes", "Kubernetes")])
    assert sorted(c.regla_id for c in mem.coberturas_de("REQ01")) == ["R02", "R03"]
    f = mem.finales["REQ01"]
    assert f.fc == 0.82 and f.estado == "inferido" and f.reglas == ("R02", "R03", "R07")
    paso = next(p for p in traza if p.regla_id == "R07")
    assert "0.70 + 0.40·(1 − 0.70) = 0.82" in paso.entonces


def test_r08_omision():
    mem, traza = correr([req("REQ01", "AWS", "aws", tipo="deseable")])
    f = mem.finales["REQ01"]
    assert (f.fc, f.estado) == (0.0, "omision") and "R08" in f.reglas
    assert any(p.regla_id == "R08" for p in traza)


def test_r09_consejos_ordenados_y_maximo_tres():
    reqs = [req("REQ01", "AWS", "aws"),  # obligatorio, peso 0.8
            req("REQ02", "Docker", "docker", tipo="deseable"),  # deseable, peso 0.9
            req("REQ03", "Kubernetes", "kubernetes"),  # obligatorio, peso 0.6
            req("REQ04", "Linux", "linux")]  # obligatorio, peso 0.9
    mem, _ = correr(reqs)
    assert [c.competencia_id for c in mem.consejos] == ["linux", "aws", "kubernetes"]
    assert mem.consejos[0].titulo == kb().competencias["linux"].consejo_entrevista.titulo


@pytest.mark.parametrize("etiqueta,omisiones,dictamen", [
    ("Alta", 0, "Apta"), ("Alta", 1, "Apta"), ("Alta", 2, "Apta con brechas"),
    ("Moderada", 1, "Apta"), ("Moderada", 2, "Apta con brechas"), ("Baja", 0, "Con brechas críticas"),
])
def test_r10_tabla_de_dictamen(etiqueta, omisiones, dictamen):
    assert dictaminar(etiqueta, omisiones) == dictamen


def test_r10_dictamen_en_el_motor():
    mem, traza = correr([req("REQ01", "Python", "python"), req("REQ02", "AWS", "aws")],
                        [hab("python", "Python")])
    d = mem.dictamen
    # (2·1.0 + 2·0.0) / 4 = 50 % ⇒ Moderada 1.0 ⇒ 1 omisión obligatoria ⇒ Apta
    assert (d.porcentaje, d.etiqueta, d.omisiones_obligatorias, d.dictamen) == (50, "Moderada", 1, "Apta")
    assert traza[-1].regla_id == "R10"  # prioridad más baja: dispara al final


def test_porcentaje_ponderado():
    assert porcentaje([("obligatorio", 1.0), ("deseable", 0.4), ("obligatorio", 0.0)]) == 48  # 240/5
    assert porcentaje([]) == 0
    assert redondear(2.5) == 3 and redondear(68.5) == 69  # 0.5 hacia arriba, no al par


def _diagnostico_ejemplo():
    cv = (FIXTURES / "cv_ejemplo.txt").read_text(encoding="utf-8")
    vac = (FIXTURES / "vacante_ejemplo.txt").read_text(encoding="utf-8")
    perfil = construir_perfil(cv, None)
    return diagnosticar(perfil, resumir_vacante(vac, None, perfil), fecha="2026-11-18",
                        archivo_cv="cv_ejemplo.pdf", n_preguntas=5)


def test_porcentaje_fijo_y_determinista_del_ejemplo():
    resultados = [_diagnostico_ejemplo() for _ in range(3)]
    assert {d.porcentaje for d in resultados} == {67}
    assert {(d.etiqueta, d.dictamen) for d in resultados} == {("Moderada", "Apta con brechas")}
    assert resultados[0].model_dump() == resultados[2].model_dump()
