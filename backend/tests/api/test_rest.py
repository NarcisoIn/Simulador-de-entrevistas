"""Flujo REST completo, subidas inválidas, sesiones y errores (AI_MODE=mock)."""
import time
import uuid

import pytest

from .conftest import CV_TEXTO, VACANTE_TEXTO, nueva_sesion, pdf_bytes, sesion_con_diagnostico, subir_cv


def test_salud_mock(client):
    r = client.get("/api/salud")
    assert r.status_code == 200
    d = r.json()
    assert d["ai_mode"] == "mock" and d["llm_disponible"] is True
    assert d["stt"] == "mock" and d["tts"] == "mock" and d["modelo_en_gpu"] is None
    assert d["max_audio_s"] == 120 and d["max_texto"] == 2000
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-content-type-options"] == "nosniff"


def test_flujo_rest_completo(client):
    sid = nueva_sesion(client)
    uuid.UUID(sid, version=4)
    e = client.get(f"/api/sesiones/{sid}").json()
    assert e["entrevista"] == "ninguna" and e["candidato"] is None and not e["diagnostico_listo"]

    r = subir_cv(client, sid, nombre="../../etc/mi cv.pdf")
    assert r.status_code == 200, r.text
    cv = r.json()
    assert cv["archivo"]["nombre"] == "mi cv.pdf"
    assert cv["archivo"]["paginas"] == 1 and cv["archivo"]["paginas_con_texto_pct"] == 100
    assert cv["habilidades"], "el barrido por alias debe detectar habilidades"
    for h in cv["habilidades"]:
        assert h["evidencia"]
    assert cv["vacante"] is None

    r = client.post(f"/api/sesiones/{sid}/vacante", json={"texto": VACANTE_TEXTO})
    assert r.status_code == 200, r.text
    vac = r.json()
    assert vac["suficiente"] is True and vac["referencia"].startswith("VAC-")
    assert all(q["vista_previa"] != "sin_cv" for q in vac["requisitos"])

    r = client.post(f"/api/sesiones/{sid}/diagnostico")
    assert r.status_code == 200, r.text
    d = r.json()
    assert 0 <= d["porcentaje"] <= 100 and d["plan"]["total"] == len(d["plan"]["preguntas"]) > 0
    assert client.get(f"/api/sesiones/{sid}/diagnostico").json()["porcentaje"] == d["porcentaje"]

    e = client.get(f"/api/sesiones/{sid}").json()
    assert e["diagnostico_listo"] and e["candidato"]["archivo"]["nombre"] == "mi cv.pdf"
    assert e["texto_vacante"] == VACANTE_TEXTO.strip()

    # Sin entrevista no hay evaluación ni resultados
    assert client.post(f"/api/sesiones/{sid}/evaluacion").json()["detail"]["codigo"] == "sin_respuestas"
    assert client.get(f"/api/sesiones/{sid}/resultados").json()["detail"]["codigo"] == "sin_resultados"

    assert client.delete(f"/api/sesiones/{sid}").status_code == 204
    assert client.delete(f"/api/sesiones/{sid}").status_code == 204  # idempotente
    assert client.get(f"/api/sesiones/{sid}").status_code == 404


def test_determinismo_tres_corridas(client):
    pcts = {sesion_con_diagnostico(client)[1]["porcentaje"] for _ in range(3)}
    assert len(pcts) == 1


def test_cv_txt_y_cv_despues_de_vacante(client):
    sid = nueva_sesion(client)
    assert client.post(f"/api/sesiones/{sid}/vacante", json={"texto": VACANTE_TEXTO}).json()["requisitos"][0][
        "vista_previa"] == "sin_cv"
    r = subir_cv(client, sid, CV_TEXTO.encode(), "cv.txt")
    assert r.status_code == 200, r.text
    vac = r.json()["vacante"]
    assert vac is not None and all(q["vista_previa"] != "sin_cv" for q in vac["requisitos"])


def test_vacante_cache_y_limites(client):
    sid = nueva_sesion(client)
    llm = client.app.state.srv.llm
    for _ in range(2):
        assert client.post(f"/api/sesiones/{sid}/vacante", json={"texto": VACANTE_TEXTO}).status_code == 200
    assert llm.llamadas["extraer_vacante"] == 1  # caché por sha256
    r = client.post(f"/api/sesiones/{sid}/vacante", json={"texto": "corta"})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "vacante_corta"
    r = client.post(f"/api/sesiones/{sid}/vacante", json={"texto": "x" * 8001})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "vacante_larga"
    r = client.post(f"/api/sesiones/{sid}/vacante", json={"otro": 1})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "entrada_invalida"
    corta = "Buscamos desarrollador con Python y Git para un puesto de tiempo completo en CDMX."
    r = client.post(f"/api/sesiones/{sid}/vacante", json={"texto": corta})
    assert r.status_code == 200 and r.json()["suficiente"] is False
    assert subir_cv(client, sid).status_code == 200
    r = client.post(f"/api/sesiones/{sid}/diagnostico")
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "vacante_insuficiente"


def test_diagnostico_sin_datos(client):
    sid = nueva_sesion(client)
    assert client.post(f"/api/sesiones/{sid}/diagnostico").json()["detail"]["codigo"] == "falta_cv"
    subir_cv(client, sid)
    assert client.post(f"/api/sesiones/{sid}/diagnostico").json()["detail"]["codigo"] == "falta_vacante"
    assert client.get(f"/api/sesiones/{sid}/diagnostico").json()["detail"]["codigo"] == "sin_diagnostico"


@pytest.mark.parametrize("nombre,datos,status,codigo", [
    ("cv.pdf", CV_TEXTO.encode(), 415, "tipo_no_soportado"),           # TXT renombrado a PDF
    ("cv.docx", b"PK\x03\x04" + b"x" * 500, 415, "tipo_no_soportado"),
    ("cv.txt", pdf_bytes(), 415, "tipo_no_soportado"),                  # PDF renombrado a TXT
    ("cv.pdf", pdf_bytes(texto=None), 422, "pdf_sin_texto"),
    ("cv.pdf", pdf_bytes(cifrado=True), 422, "pdf_cifrado"),
    ("cv.pdf", pdf_bytes(paginas=11), 422, "demasiadas_paginas"),
    ("cv.pdf", b"%PDF-1.7\n" + b"basura" * 100, 422, "pdf_invalido"),
    ("cv.txt", b"   \n  ", 422, "texto_vacio"),
])
def test_subidas_invalidas(client, nombre, datos, status, codigo):
    sid = nueva_sesion(client)
    r = subir_cv(client, sid, datos, nombre)
    assert r.status_code == status, r.text
    assert r.json()["detail"]["codigo"] == codigo
    assert r.json()["detail"]["mensaje"]


def test_subida_mayor_a_5mb(client):
    sid = nueva_sesion(client)
    r = subir_cv(client, sid, b"%PDF-1.7\n" + b"0" * (6 * 1024 * 1024), "cv.pdf")
    assert r.status_code == 413 and r.json()["detail"]["codigo"] == "archivo_grande"


def test_subida_sin_multipart(client):
    sid = nueva_sesion(client)
    r = client.post(f"/api/sesiones/{sid}/cv", content=b"hola", headers={"content-type": "text/plain"})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "entrada_invalida"
    r = client.post(f"/api/sesiones/{sid}/cv", files={"otro": ("a.pdf", b"%PDF-", "application/pdf")})
    assert r.status_code == 422


def test_sesion_caducada_e_inexistente(client):
    sid = nueva_sesion(client)
    client.app.state.srv.sesiones._sesiones[sid].expira = time.time() - 1
    for metodo, ruta in [("get", ""), ("post", "/diagnostico"), ("get", "/diagnostico"), ("post", "/evaluacion"),
                         ("get", "/resultados"), ("post", "/ejemplo")]:
        r = getattr(client, metodo)(f"/api/sesiones/{sid}{ruta}")
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "sesion_no_encontrada", ruta
    assert subir_cv(client, sid).status_code == 404
    assert client.post(f"/api/sesiones/{sid}/vacante", json={"texto": VACANTE_TEXTO}).status_code == 404
    assert client.get("/api/sesiones/no-es-uuid").status_code == 404
    assert client.get(f"/api/sesiones/{uuid.uuid4()}").status_code == 404


def test_limpieza_ttl(client):
    almacen = client.app.state.srv.sesiones
    sid = nueva_sesion(client)
    almacen._sesiones[sid].expira = time.time() - 1
    assert almacen.limpiar() == 1 and sid not in almacen._sesiones


def test_ejemplo(client):
    fx = client.app.state.srv.s.fixtures_dir
    if not ((fx / "cv_ejemplo.txt").exists() and (fx / "vacante_ejemplo.txt").exists()):
        pytest.skip("Faltan cv_ejemplo.txt / vacante_ejemplo.txt (los crea el agente sistema-experto)")
    sid = nueva_sesion(client)
    r = client.post(f"/api/sesiones/{sid}/ejemplo")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["texto_vacante"] and d["cv"]["habilidades"] and d["vacante"]["requisitos"]
    assert client.post(f"/api/sesiones/{sid}/diagnostico").status_code == 200


def test_ollama_caido_503(client_real_sin_ollama):
    c = client_real_sin_ollama
    s = c.get("/api/salud").json()
    assert s["ai_mode"] == "real" and s["llm_disponible"] is False and s["modelo_en_gpu"] is None
    sid = nueva_sesion(c)
    r = subir_cv(c, sid)
    assert r.status_code == 503 and r.json()["detail"]["codigo"] == "llm_no_disponible"
    assert "Ollama" in r.json()["detail"]["mensaje"]
    r = c.post(f"/api/sesiones/{sid}/vacante", json={"texto": VACANTE_TEXTO})
    assert r.status_code == 503 and r.json()["detail"]["codigo"] == "llm_no_disponible"


def test_host_no_confiable(client):
    r = client.get("/api/salud", headers={"host": "evil.example"})
    assert r.status_code == 400


def test_cors(client):
    r = client.options("/api/sesiones", headers={"origin": "http://localhost:4321",
                                                 "access-control-request-method": "POST"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:4321"
    r = client.options("/api/sesiones", headers={"origin": "http://evil.example",
                                                 "access-control-request-method": "POST"})
    assert "access-control-allow-origin" not in r.headers


def test_openapi_incluye_modelos_ws(client):
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    for n in ("WsTextoReclutador", "WsError", "EvaluacionError", "EvaluacionFin", "ErrorApi", "EstadoSesion"):
        assert n in schemas
