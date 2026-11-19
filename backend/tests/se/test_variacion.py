"""Las entrevistas no repiten preguntas: el diagnóstico es reproducible, cada entrevista nueva varía."""
import random
from pathlib import Path

from app.se import construir_perfil, diagnosticar, planificar
from app.se.base_conocimiento import kb
from app.se.vacante import resumir_vacante

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _diag():
    perfil = construir_perfil((FIXTURES / "cv_ejemplo.txt").read_text(encoding="utf-8"), None)
    vac = resumir_vacante((FIXTURES / "vacante_ejemplo.txt").read_text(encoding="utf-8"), None, perfil)
    return perfil, diagnosticar(perfil, vac, fecha="2026-11-18", archivo_cv="cv.pdf", n_preguntas=5)


def test_sin_azar_el_plan_es_reproducible():
    perfil, d = _diag()
    concl = d.cumplidos + d.faltantes
    assert planificar(concl, perfil, 5) == planificar(concl, perfil, 5)


def test_entrevistas_nuevas_no_repiten_semillas():
    perfil, d = _diag()
    concl = d.cumplidos + d.faltantes
    usadas: set[str] = set()
    planes = []
    for semilla in range(3):
        plan = planificar(concl, perfil, 5, azar=random.Random(semilla), evitar=usadas)
        tecnicas = [p for p in plan.preguntas if p.competencia_id != "proyecto"]
        # mientras la competencia tenga semillas sin usar, no se repiten
        for p in tecnicas:
            disponibles = set(kb().competencias[p.competencia_id].preguntas_semilla) - usadas
            assert not disponibles or p.pregunta_semilla in disponibles
        usadas |= {p.pregunta_semilla for p in plan.preguntas}
        planes.append([p.pregunta_semilla for p in plan.preguntas])
    assert planes[0] != planes[1] != planes[2]


def test_azar_no_pone_deseables_antes_que_obligatorias():
    perfil, d = _diag()
    tipo = {c.competencia_id: c.tipo for c in d.cumplidos + d.faltantes}
    for semilla in range(20):
        plan = planificar(d.cumplidos + d.faltantes, perfil, 5, azar=random.Random(semilla))
        tipos = [tipo.get(p.competencia_id) for p in plan.preguntas if p.competencia_id != "proyecto"]
        if "deseable" in tipos:
            assert "obligatorio" not in tipos[tipos.index("deseable"):]
