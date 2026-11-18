"""Catálogo ampliado (familias de vacantes de TI), alias sin ambigüedad, requisitos no
catalogados y agregación por área."""
from itertools import combinations
from pathlib import Path

import pytest
import yaml
from rapidfuzz import fuzz

from app.modelos import RespuestaRegistrada
from app.se import (ErrorBaseConocimiento, agregar_evaluacion, construir_perfil, diagnosticar,
                    evaluacion_simulada, kb, resumir_vacante)
from app.se.base_conocimiento import RUTA_YAML, cargar_texto
from app.se.normalizador import MIN_LARGO_DIFUSO, UMBRAL_DIFUSO, indice, normalizar
from app.se.vacante import terminos_no_catalogados

FIXTURES = Path(__file__).parent.parent / "fixtures"

FAMILIAS = {
    "datos": ["pandas", "numpy", "analisis_datos", "power_bi", "excel_avanzado", "estadistica", "machine_learning",
              "deep_learning", "ia_generativa", "etl", "spark"],
    "movil": ["kotlin", "android", "swift", "ios", "flutter", "react_native", "firebase"],
    "frontend": ["vue", "angular", "nextjs", "tailwind", "wordpress", "node"],
    "lenguajes": ["c_lenguaje", "cpp", "rust", "poo", "estructuras_datos"],
    "nube": ["azure", "gcp", "terraform", "ansible", "monitoreo"],
    "bd": ["sql_server", "oracle"],
    "qa": ["selenium", "cypress", "qa"],
    "seguridad": ["ciberseguridad", "pentesting", "siem", "gestion_seguridad"],
    "soporte": ["soporte_tecnico", "windows_server", "active_directory", "itil", "virtualizacion", "powershell"],
    "otros": ["analisis_requisitos", "ux_figma", "sap_erp", "iot_embebidos", "unity", "microservicios",
              "colas_mensajes"],
}


# ---- validación del YAML ampliado -----------------------------------------------------------


def test_catalogo_cubre_las_familias():
    base = kb()
    assert len(base.competencias) >= 100
    faltan = [c for ids in FAMILIAS.values() for c in ids if c not in base.competencias]
    assert faltan == []
    for c in base.competencias.values():
        assert c.area in base.areas
        assert set(c.implica + c.relacionadas) <= set(base.competencias)
        assert 3 <= len(c.conceptos_clave) <= 6 and c.preguntas_semilla and c.guia
        assert c.plan_brecha.accion and c.plan_brecha.mini_proyecto


def test_alias_sin_ambiguedad_entre_competencias():
    base = kb()
    duenos: dict[str, str] = {}
    for c in base.competencias.values():
        for a in c.aliases:
            n = normalizar(a)
            assert duenos.setdefault(n, c.id) == c.id, f"'{a}' en {duenos[n]} y {c.id}"
    estrictos = [a for c in base.competencias.values() for a in c.alias_estrictos]
    assert len(estrictos) == len(set(estrictos))
    # ningún alias largo casa de forma difusa con el de otra competencia (el barrido sería ambiguo)
    largos = [(a, cid) for a, cid in duenos.items() if len(a) >= MIN_LARGO_DIFUSO]
    choques = [(a, b) for (a, c1), (b, c2) in combinations(largos, 2)
               if c1 != c2 and len(a.split()) == len(b.split()) and fuzz.ratio(a, b) >= UMBRAL_DIFUSO]
    assert choques == []


def test_yaml_con_alias_repetido_en_dos_competencias_se_rechaza():
    datos = yaml.safe_load(RUTA_YAML.read_text(encoding="utf-8"))
    comps = {c["id"]: c for c in datos["competencias"]}
    comps["kotlin"]["aliases"].append("Android")  # ya es alias de android
    with pytest.raises(ErrorBaseConocimiento, match="repetido"):
        cargar_texto(yaml.safe_dump(datos, allow_unicode=True))


# ---- barrido sin falsos positivos ----------------------------------------------------------------


@pytest.mark.parametrize("texto,esperadas,prohibidas", [
    ("Soy una persona excelente y puntual, con buen cargo previo.", set(), {"excel_avanzado", "rust"}),
    ("Plan C: si falla, uso el respaldo.", set(), {"c_lenguaje"}),
    ("Programación en C y C++ para microcontroladores.", {"c_lenguaje", "cpp", "iot_embebidos"}, set()),
    ("Lenguajes: C/C++.", {"c_lenguaje", "cpp"}, set()),
    ("Configuré routers con Cisco IOS.", {"cisco"}, {"ios"}),
    ("Publiqué una app para iOS con SwiftUI.", {"ios"}, set()),
    ("Desarrollé una app con React Native.", {"react_native"}, {"react"}),
    ("Prevención de SQL injection.", {"owasp"}, {"sql"}),
    ("Procedimientos en SQL Server.", {"sql_server", "sql"}, set()),
    ("Orquesté servicios con Docker Compose.", {"docker_compose", "docker"}, set()),
    ("Vamos a ir y luego go.", set(), {"go"}),
    ("Microservicios en Go con Kafka.", {"microservicios", "go", "colas_mensajes"}, set()),
])
def test_barrido_sin_falsos_positivos(texto, esperadas, prohibidas):
    hallados = set(indice().buscar(texto))
    assert esperadas <= hallados
    assert not (prohibidas & hallados)


# ---- una vacante corta por familia ------------------------------------------------------------

VACANTES = {
    "datos": ("""Puesto: Analista de datos junior
Buscamos a una persona recién egresada para el equipo de inteligencia comercial que analice ventas y prepare reportes.

Requisitos:
- Python con pandas y NumPy para limpieza de datos.
- SQL para consultas.
- Power BI y Excel avanzado (tablas dinámicas).
- Estadística descriptiva.

Deseable:
- Machine learning con scikit-learn.
- Procesos ETL con Airflow.
""", {"pandas", "numpy", "power_bi", "excel_avanzado", "estadistica", "machine_learning", "etl"}, 30),
    "movil": ("""Puesto: Desarrollador móvil junior
Buscamos a una persona recién egresada para construir nuestra aplicación de entregas a domicilio en teléfonos.

Requisitos:
- Desarrollo Android con Kotlin.
- Consumo de APIs REST.
- Control de versiones con Git.
- Firebase (Firestore y Auth).

Deseable:
- Flutter o React Native.
- Publicación en Google Play y desarrollo iOS con Swift.
""", {"android", "kotlin", "firebase", "flutter", "react_native", "ios", "swift"}, 35),
    "soporte": ("""Puesto: Técnico de soporte de TI
Buscamos a una persona recién egresada para la mesa de ayuda del corporativo, atendiendo a usuarios de varias sucursales.

Requisitos:
- Soporte técnico a usuarios y mesa de ayuda.
- Administración de Windows Server y Active Directory.
- Redes LAN, TCP/IP, DNS y DHCP.
- Conocimientos de ITIL.

Deseable:
- Virtualización con VMware o Hyper-V.
- Scripts en PowerShell.
""", {"soporte_tecnico", "windows_server", "active_directory", "tcp_ip", "itil", "virtualizacion", "powershell"}, 40),
    "seguridad": ("""Puesto: Analista de ciberseguridad junior
Buscamos a una persona recién egresada para el centro de operaciones de seguridad que monitorea a varios clientes.

Requisitos:
- Fundamentos de ciberseguridad y análisis de vulnerabilidades.
- Monitoreo con SIEM (Splunk o Wazuh).
- Redes TCP/IP y firewalls.
- Linux.

Deseable:
- Pentesting con Kali y Burp Suite.
- Conocimiento de ISO 27001.
""", {"ciberseguridad", "siem", "tcp_ip", "firewalls", "linux", "pentesting", "gestion_seguridad"}, 29),
}


@pytest.fixture(scope="module")
def perfil_ejemplo():
    return construir_perfil((FIXTURES / "cv_ejemplo.txt").read_text(encoding="utf-8"), None)


@pytest.mark.parametrize("familia", list(VACANTES))
def test_vacante_por_familia(familia, perfil_ejemplo):
    texto, esperadas, pct = VACANTES[familia]
    vac = resumir_vacante(texto, None, perfil_ejemplo)
    assert vac.suficiente
    assert esperadas <= {r.competencia_id for r in vac.requisitos}
    d = diagnosticar(perfil_ejemplo, vac, fecha="2026-11-18", archivo_cv="cv_ejemplo.pdf", n_preguntas=5)
    # El CV de ejemplo es de backend: la compatibilidad baja y cambia con cada familia (≠ 74 %)
    assert d.porcentaje == pct
    assert any(q.competencia_id in esperadas for q in d.plan.preguntas)


def test_porcentajes_por_familia_son_distintos():
    assert len({pct for _, _, pct in VACANTES.values()} | {74}) == len(VACANTES) + 1


# ---- requisitos no catalogados (modo heurístico) ------------------------------------------------

VACANTE_LEGADO = """Puesto: Desarrollador junior de sistemas legados
Empresa: Banco Ficticio del Norte

Buscamos a una persona recién egresada para el equipo que mantiene los sistemas centrales del banco.

Responsabilidades:
- Atender requerimientos de las áreas de negocio en ServiceNow.
- Documentar los cambios realizados.

Requisitos:
- Experiencia con Salesforce, COBOL y Mainframe.
- Conocimientos de JCL.
- Capacidad para trabajar en equipo y bajo presión.

Deseable:
- Manejo de Apex.
- Liderazgo.
"""


def test_requisitos_fuera_del_catalogo_se_vuelven_no_catalogados():
    vac = resumir_vacante(VACANTE_LEGADO, None, None)
    nc = {r.termino: r.tipo for r in vac.requisitos if r.competencia_id is None and r.categoria == "tecnico"}
    assert nc == {"Salesforce": "obligatorio", "COBOL": "obligatorio", "Mainframe": "obligatorio",
                  "JCL": "obligatorio", "Apex": "deseable"}
    assert vac.suficiente  # antes se rechazaba por tener menos de 3 requisitos


def test_r05_evalua_no_catalogados_con_evidencia_literal():
    cv = ("Ana Ficticia\nIngeniería en Sistemas Computacionales\n"
          "- Mantenimiento de programas en COBOL para nómina.\n- Python y Git.\n")
    perfil = construir_perfil(cv, None)
    d = diagnosticar(perfil, resumir_vacante(VACANTE_LEGADO, None, perfil), fecha="2026-11-18",
                     archivo_cv="cv.pdf", n_preguntas=5)
    todas = {c.titulo: c for c in d.cumplidos + d.faltantes}
    cobol = todas["COBOL"]
    assert (cobol.estado, cobol.fc, cobol.reglas[0]) == ("cubierto", 0.8, "R05")
    assert cobol.evidencia == "Mantenimiento de programas en COBOL para nómina."
    assert cobol.evidencia in cv  # literal del CV, nunca inventada
    assert todas["Salesforce"].estado == "omision" and todas["Salesforce"].evidencia is None


@pytest.mark.parametrize("linea,terminos", [
    ("- Experiencia con Salesforce, COBOL y Mainframe.", ["Salesforce", "COBOL", "Mainframe"]),
    ("- 2 años de experiencia con SAP y Salesforce", ["Salesforce"]),  # SAP está en el catálogo
    ("- Conocimiento de Mainframe z/OS", ["Mainframe z/OS"]),
    ("- Publicación en Google Play", ["Google Play"]),
    ("- Salesforce.", ["Salesforce"]),
    ("- Pasión por la tecnología.", []),
    ("- Trabajo en equipo y bajo presión", []),
    ("- Residir en CDMX", []),
    ("- Conocimientos básicos de redes y bases de datos", []),
])
def test_terminos_no_catalogados(linea, terminos):
    assert terminos_no_catalogados(linea) == terminos


def test_vacante_de_ejemplo_no_genera_no_catalogados():
    vac = resumir_vacante((FIXTURES / "vacante_ejemplo.txt").read_text(encoding="utf-8"), None, None)
    assert all(r.competencia_id is not None for r in vac.requisitos if r.categoria == "tecnico")


# ---- agregación por área (§3.8) ----------------------------------------------------------------


def test_area_es_promedio_de_sus_preguntas_respondidas(perfil_ejemplo):
    """§3.8: área = promedio de sus preguntas. Con una sola pregunta respondida, el área vale lo
    que esa pregunta: si la respuesta cubre toda la rúbrica con un ejemplo, 100 y "Sólido" es lo
    correcto (es lo que pasa en el e2e simulado con la respuesta de pytest). Las preguntas sin
    respuesta salen con 0 e "Insuficiente", pero no hunden el área."""
    vac = resumir_vacante((FIXTURES / "vacante_ejemplo.txt").read_text(encoding="utf-8"), None, perfil_ejemplo)
    d = diagnosticar(perfil_ejemplo, vac, fecha="2026-11-18", archivo_cv="cv_ejemplo.pdf", n_preguntas=8)
    texto = (FIXTURES / "respuesta.txt").read_text(encoding="utf-8")
    q_pytest = next(q for q in d.plan.preguntas if q.competencia_id == "pytest")
    q_api = next(q for q in d.plan.preguntas if q.competencia_id == "apis_rest")
    resp = [RespuestaRegistrada(pregunta_id=q.id, es_repregunta=False, texto_reclutador="", texto=texto,
                                origen="texto", t=float(i)) for i, q in enumerate((q_api, q_pytest))]
    evals = {q.id: (evaluacion_simulada(texto, q), "simulada") for q in (q_api, q_pytest)}
    res = agregar_evaluacion(d, perfil_ejemplo, resp, evals, duracion_min=3)
    areas = {a.id: a for a in res.areas}
    assert (areas["pruebas"].puntaje, areas["pruebas"].nivel) == (100, "Sólido")
    assert areas["apis"].puntaje == next(p.puntaje for p in res.preguntas if p.id == q_api.id)
    assert "bd" not in areas  # sin respuestas en el área: no aparece
    sin_resp = [p for p in res.preguntas if p.sin_respuesta]
    assert len(sin_resp) == len(d.plan.preguntas) - 2 and all(p.puntaje == 0 for p in sin_resp)
    assert res.desempeno.preguntas_n == 2
