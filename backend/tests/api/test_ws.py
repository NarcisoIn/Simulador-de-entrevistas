"""WebSocket de la entrevista y evaluación NDJSON (AI_MODE=mock)."""
import json

import pytest
from starlette.testclient import WebSocketDenialResponse
from starlette.websockets import WebSocketDisconnect

from app.voz.tts import wav_silencio
from .conftest import ORIGEN, nueva_sesion, sesion_con_diagnostico

RESPUESTA_LARGA = ("Para validar la entrada uso modelos de Pydantic y en las pruebas uso fixtures de pytest con un "
                   "cliente de pruebas; por ejemplo, en mi proyecto escolar probé los errores de validación y "
                   "verifiqué que la respuesta fuera correcta, así que es una práctica que sirve mucho.")


def ws_url(sid):
    return f"ws://localhost/ws/sesiones/{sid}/entrevista"


def conectar(c, sid, origin=ORIGEN):
    return c.websocket_connect(ws_url(sid), headers={"origin": origin} if origin else {})


def recibir_hasta(ws, tipo, max_msgs=200):
    """Lee mensajes hasta `tipo`; valida que cada texto_reclutador con audio venga seguido de su WAV."""
    msgs = []
    for _ in range(max_msgs):
        m = ws.receive()
        if m.get("type") == "websocket.close":
            raise AssertionError(f"cerrado antes de {tipo}: {msgs}")
        assert m.get("text") is not None, "frame binario inesperado"
        d = json.loads(m["text"])
        msgs.append(d)
        if d["type"] == "texto_reclutador" and d["con_audio"]:
            wav = ws.receive()
            assert wav.get("bytes", b"")[:4] == b"RIFF"
        if d["type"] == tipo:
            return msgs
    raise AssertionError(f"no llegó {tipo}")


def tipos(msgs):
    return [m["type"] for m in msgs]


def recibir_hasta_tras(ws, mensaje):
    ws.send_json(mensaje)
    return recibir_hasta(ws, "fin_turno")


def test_flujo_ws_completo_y_evaluacion(client):
    sid, diag = sesion_con_diagnostico(client)
    total = diag["plan"]["total"]
    wav = (client.app.state.srv.s.fixtures_dir / "respuesta.wav")
    audio = wav.read_bytes() if wav.exists() else wav_silencio(3000)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start", "modo": "nueva"})
        msgs = recibir_hasta(ws, "fin_turno")
        assert tipos(msgs)[:3] == ["sesion", "pregunta", "estado"]
        s = msgs[0]
        assert s["modo"] == "mock" and s["total"] == total and s["indice_inicial"] == 1
        assert msgs[1]["indice"] == 1 and msgs[1]["es_repregunta"] is False
        p1_id = msgs[1]["id"]
        assert msgs[2]["valor"] == "pensando"
        assert {"valor": "reclutador_hablando", "type": "estado"} in msgs
        textos = [m for m in msgs if m["type"] == "texto_reclutador"]
        assert textos and [m["seq"] for m in textos] == list(range(1, len(textos) + 1))
        lat = next(m for m in msgs if m["type"] == "latencias")
        assert lat["stt_s"] is None

        assert client.get(f"/api/sesiones/{sid}").json()["entrevista"] == "activa"
        assert client.post(f"/api/sesiones/{sid}/diagnostico").json()["detail"]["codigo"] == "entrevista_activa"

        # Respuesta por voz
        ws.send_bytes(audio)
        msgs = recibir_hasta(ws, "fin_turno")
        assert msgs[0] == {"type": "estado", "valor": "transcribiendo"}
        tr = next(m for m in msgs if m["type"] == "transcripcion")
        assert tr["origen"] == "voz" and tr["duracion_s"] > 0 and tr["texto"]
        assert next(m for m in msgs if m["type"] == "latencias")["stt_s"] is not None
        # El plan varía en cada entrevista: la respuesta de ejemplo (de FastAPI y pytest) puede o no
        # cubrir la 1.ª pregunta. Se prueba la regla en ambos casos: máximo una repregunta por pregunta.
        sig = next(m for m in msgs if m["type"] == "pregunta")

        def corta(texto):
            ms = recibir_hasta_tras(ws, {"type": "text_answer", "text": texto})
            tr = next(m for m in ms if m["type"] == "transcripcion")
            assert tr["origen"] == "texto" and tr["duracion_s"] is None
            assert next(m for m in ms if m["type"] == "latencias")["stt_s"] is None
            return next(m for m in ms if m["type"] == "pregunta")

        vaga = "Creo que lo usé alguna vez en la escuela, pero no recuerdo bien."  # corta con contenido
        if sig["es_repregunta"]:
            assert sig["indice"] == 1 and sig["id"] == p1_id
            p2 = corta(vaga)  # ya hubo repregunta: avanza
            assert p2["es_repregunta"] is False and p2["indice"] == 2
            rep2 = corta(vaga)  # respuesta vaga a pregunta nueva: repregunta
            assert rep2["es_repregunta"] is True and rep2["indice"] == 2 and rep2["id"] == p2["id"]
            p3 = corta(vaga)
        else:
            assert sig["indice"] == 2
            rep2 = corta(vaga)
            assert rep2["es_repregunta"] is True and rep2["indice"] == 2 and rep2["id"] == sig["id"]
            p3 = corta(vaga)
        assert p3["es_repregunta"] is False and p3["indice"] == 3
        rep3 = corta("Sí.")  # "sí" a pregunta nueva: se reformula una vez
        assert rep3["es_repregunta"] is True and rep3["indice"] == 3
        p4 = corta("Sí.")  # otro "sí": se cierra el tema y se avanza
        assert p4["es_repregunta"] is False and p4["indice"] == 4

        ws.send_json({"type": "end"})
        msgs = recibir_hasta(ws, "fin_entrevista")
        fin = msgs[-1]
        assert fin["motivo"] == "terminada_por_usuario" and fin["respondidas"] == 3
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 1000

    e = client.get(f"/api/sesiones/{sid}").json()
    assert e["entrevista"] == "terminada" and e["respondidas"] == 3 and not e["resultados_listos"]

    # Evaluación NDJSON
    r = client.post(f"/api/sesiones/{sid}/evaluacion")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/x-ndjson")
    lineas = [json.loads(x) for x in r.text.strip().splitlines()]
    assert [x["tipo"] for x in lineas] == ["progreso", "progreso", "progreso", "resultado"]
    assert lineas[0] == {"tipo": "progreso", "actual": 1, "total": 3}
    res = lineas[-1]["datos"]
    assert len(res["preguntas"]) == total
    origenes = [p["evaluacion_origen"] for p in res["preguntas"]]
    assert origenes.count("simulada") == 3 and origenes.count("ninguna") == total - 3
    assert res["habla"] is not None and res["habla"]["respuestas_texto_n"] >= 1
    assert res["aviso_ia"]
    # Caché
    r2 = client.post(f"/api/sesiones/{sid}/evaluacion")
    assert [json.loads(x)["tipo"] for x in r2.text.strip().splitlines()] == ["resultado"]
    assert client.get(f"/api/sesiones/{sid}/resultados").json() == res
    assert client.get(f"/api/sesiones/{sid}").json()["resultados_listos"] is True


def test_entrevista_completa_y_reanudar(client):
    sid, diag = sesion_con_diagnostico(client)
    total = diag["plan"]["total"]
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start"})
        recibir_hasta(ws, "fin_turno")
        ws.send_json({"type": "text_answer", "text": RESPUESTA_LARGA})
        recibir_hasta(ws, "fin_turno")
    # desconexión sin end ⇒ interrumpida y sin 4429 fantasma
    e = client.get(f"/api/sesiones/{sid}").json()
    assert e["entrevista"] == "interrumpida" and e["respondidas"] >= 1

    with conectar(client, sid) as ws:
        ws.send_json({"type": "start", "modo": "reanudar"})
        msgs = recibir_hasta(ws, "fin_turno")
        assert msgs[0]["indice_inicial"] == msgs[1]["indice"] >= 1
        # Responder hasta completar (cada pregunta acepta como máximo una repregunta)
        for _ in range(2 * total + 2):
            ws.send_json({"type": "text_answer", "text": RESPUESTA_LARGA})
            out = []
            while True:
                m = ws.receive()
                if m.get("bytes") is not None:
                    continue
                d = json.loads(m["text"])
                out.append(d)
                if d["type"] in ("fin_turno", "fin_entrevista"):
                    break
            if out[-1]["type"] == "fin_entrevista":
                assert out[-1]["motivo"] == "completada" and out[-1]["respondidas"] == total
                assert any(m["type"] == "texto_reclutador" for m in out)  # cierre hablado
                break
        else:
            raise AssertionError("la entrevista no terminó")
    assert client.get(f"/api/sesiones/{sid}").json()["entrevista"] == "terminada"

    # reanudar sin preguntas pendientes ⇒ fin_entrevista inmediato; nueva ⇒ borra respuestas
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start", "modo": "reanudar"})
        msgs = recibir_hasta(ws, "fin_entrevista")
        assert msgs[-1]["motivo"] == "completada"
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start", "modo": "nueva"})
        msgs = recibir_hasta(ws, "fin_turno")
        assert msgs[0]["indice_inicial"] == 1
        assert client.get(f"/api/sesiones/{sid}").json()["respondidas"] == 0


def test_ws_rechazos_de_conexion(client):
    sid, _ = sesion_con_diagnostico(client)
    for origin in (None, "http://evil.example"):
        # close(1008) antes de accept(); con uvicorn el navegador ve el handshake rechazado (403)
        with pytest.raises(WebSocketDisconnect) as exc:
            with conectar(client, sid, origin=origin):
                pass
        assert exc.value.code == 1008
    # Host no confiable (DNS rebinding) ⇒ TrustedHostMiddleware rechaza antes de llegar al WS
    with pytest.raises(WebSocketDenialResponse):
        with client.websocket_connect(f"ws://evil.example/ws/sesiones/{sid}/entrevista",
                                      headers={"origin": ORIGEN}):
            pass

    def codigo_cierre(s):
        with conectar(client, s) as ws:
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_text()
            return exc.value.code

    assert codigo_cierre("00000000-0000-4000-8000-000000000000") == 4404
    assert codigo_cierre(nueva_sesion(client)) == 4409
    with conectar(client, sid):
        assert codigo_cierre(sid) == 4429


def test_ws_errores_de_mensajes(client):
    sid, _ = sesion_con_diagnostico(client)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "text_answer", "text": "hola"})
        assert ws.receive_json() == {"type": "error", "codigo": "no_iniciada",
                                     "mensaje": ws_msg("no_iniciada"), "sigue_fin_turno": False}
        ws.send_text("{no es json")
        assert ws.receive_json()["codigo"] == "mensaje_invalido"
        ws.send_json({"type": "otro"})
        assert ws.receive_json()["codigo"] == "mensaje_invalido"
        ws.send_json({"type": "start"})
        recibir_hasta(ws, "fin_turno")
        ws.send_json({"type": "start"})
        e = ws.receive_json()
        assert e["codigo"] == "ya_iniciada" and e["sigue_fin_turno"] is False
        # texto inválido ⇒ error + fin_turno
        ws.send_json({"type": "text_answer", "text": "x" * 2001})
        msgs = recibir_hasta(ws, "fin_turno")
        assert msgs[0]["codigo"] == "texto_invalido" and msgs[0]["sigue_fin_turno"] is True
        # audio sin voz ⇒ sin_voz + fin_turno
        ws.send_bytes(b"\x1aE\xdf\xa3" + b"\x00" * 10)
        msgs = recibir_hasta(ws, "fin_turno")
        assert tipos(msgs) == ["estado", "error", "fin_turno"] and msgs[1]["codigo"] == "sin_voz"
        # audio de más de MAX_AUDIO_S ⇒ audio_largo
        ws.send_bytes(wav_silencio(121_000, rate=8000))
        msgs = recibir_hasta(ws, "fin_turno")
        assert msgs[1]["codigo"] == "audio_largo" and msgs[1]["sigue_fin_turno"] is True
        ws.send_json({"type": "end"})
        assert recibir_hasta(ws, "fin_entrevista")[-1]["respondidas"] == 0


def test_ws_audio_grande(monkeypatch, client):
    from dataclasses import replace
    srv = client.app.state.srv
    monkeypatch.setattr(srv, "s", replace(srv.s, max_audio_mb=0.001))
    sid, _ = sesion_con_diagnostico(client)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start"})
        recibir_hasta(ws, "fin_turno")
        ws.send_bytes(b"\x00" * 5000)
        msgs = recibir_hasta(ws, "fin_turno")
        assert msgs[0]["codigo"] == "audio_grande" and msgs[0]["sigue_fin_turno"] is True


def test_ws_llm_falla_usa_pregunta_semilla(monkeypatch, client):
    from app.ia.llm import LlmNoDisponible
    llm = client.app.state.srv.llm

    async def falla(*a, **k):
        raise LlmNoDisponible("caído")
        yield  # pragma: no cover

    monkeypatch.setattr(llm, "stream_turno", falla)
    sid, diag = sesion_con_diagnostico(client)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start"})
        msgs = recibir_hasta(ws, "fin_turno")
        assert "error" not in tipos(msgs)
        habla = [m["texto"] for m in msgs if m["type"] == "texto_reclutador"]
        p = next(m for m in msgs if m["type"] == "pregunta")
        assert habla[-1] == p["pregunta_semilla"] and habla[0].startswith("Hola")


def test_evaluacion_error_ndjson(monkeypatch, client):
    from app.ia import se_puente

    sid, _ = sesion_con_diagnostico(client)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start"})
        recibir_hasta(ws, "fin_turno")
        ws.send_json({"type": "text_answer", "text": RESPUESTA_LARGA})
        recibir_hasta(ws, "fin_turno")
        ws.send_json({"type": "end"})
        recibir_hasta(ws, "fin_entrevista")

    def rompe(*a, **k):
        raise RuntimeError("datos privados que no deben salir")

    monkeypatch.setattr(se_puente.se, "agregar_evaluacion", rompe)
    r = client.post(f"/api/sesiones/{sid}/evaluacion")
    lineas = [json.loads(x) for x in r.text.strip().splitlines()]
    assert lineas[-1]["tipo"] == "error" and lineas[-1]["codigo"] == "interno"
    assert "privados" not in r.text
    assert client.get(f"/api/sesiones/{sid}/resultados").status_code == 409
    monkeypatch.undo()
    r = client.post(f"/api/sesiones/{sid}/evaluacion")  # ya no queda "evaluacion_en_curso"
    assert json.loads(r.text.strip().splitlines()[-1])["tipo"] == "resultado"


def ws_msg(codigo):
    from app.api.ws import MENSAJES
    return MENSAJES[codigo]


def test_ws_ocupado_si_llega_otra_respuesta(monkeypatch, client):
    import asyncio

    sid, _ = sesion_con_diagnostico(client)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start"})
        recibir_hasta(ws, "fin_turno")

        async def stream_lento(*a, **k):
            await asyncio.sleep(0.4)  # el servidor se queda en "pensando"
            yield "Gracias, pasemos a la siguiente pregunta sobre el tema. "

        monkeypatch.setattr(client.app.state.srv.llm, "stream_turno", stream_lento)
        ws.send_json({"type": "text_answer", "text": RESPUESTA_LARGA})
        ws.send_json({"type": "text_answer", "text": RESPUESTA_LARGA})
        msgs = recibir_hasta(ws, "fin_turno")
        errores = [m for m in msgs if m["type"] == "error"]
        assert [e["codigo"] for e in errores] == ["ocupado"] and errores[0]["sigue_fin_turno"] is False
        assert sum(1 for m in msgs if m["type"] == "transcripcion") == 1
    assert client.get(f"/api/sesiones/{sid}").json()["respondidas"] == 1


def test_ws_adelantarse_corta_al_reclutador(monkeypatch, client):
    import asyncio

    srv = client.app.state.srv

    async def stream_lento(*a, **k):
        for o in ("Primera oración del reclutador, bastante larga. ", "Segunda oración que nunca debe llegar. ",
                  "¿Tercera pregunta que tampoco llega?"):
            await asyncio.sleep(0.05)
            yield o

    async def tts_lento(texto):
        await asyncio.sleep(0.3)
        return wav_silencio(50)

    monkeypatch.setattr(srv.llm, "stream_turno", stream_lento)
    monkeypatch.setattr(srv.tts, "synthesize", tts_lento)
    sid, _ = sesion_con_diagnostico(client)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start"})
        recibir_hasta(ws, "texto_reclutador")  # saludo fijo (y su WAV)
        ws.send_json({"type": "text_answer", "text": RESPUESTA_LARGA})  # contesta antes de la pregunta 1
        msgs = recibir_hasta(ws, "transcripcion")
        assert all(m["type"] != "fin_turno" for m in msgs)
    sesion = srv.sesiones.obtener(sid)
    dicho = sesion.respuestas[0].texto_reclutador
    assert dicho.startswith("Hola")
    assert "Segunda oración" not in dicho and "Tercera pregunta" not in dicho
    assert not srv.llm.lock.locked()


def test_logs_sin_datos_personales(client, caplog):
    import logging

    caplog.set_level(logging.DEBUG)
    sid, _ = sesion_con_diagnostico(client)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start"})
        recibir_hasta(ws, "fin_turno")
        ws.send_json({"type": "text_answer", "text": RESPUESTA_LARGA})
        recibir_hasta(ws, "fin_turno")
        ws.send_bytes(wav_silencio(3000))
        recibir_hasta(ws, "fin_turno")
        ws.send_json({"type": "end"})
        recibir_hasta(ws, "fin_entrevista")
    client.post(f"/api/sesiones/{sid}/evaluacion")
    texto = caplog.text
    for secreto in ("Ana Prueba", "inscripciones", "Empresa Ficticia", "Pydantic", "cliente de pruebas"):
        assert secreto not in texto, secreto
    assert repr(client.app.state.srv.sesiones.obtener(sid)).startswith("Sesion(id=")


def test_ws_muchos_si_dejan_de_reformularse(client):
    """Q1 y Q2: "sí" → reformulación → "sí" → avanza. Desde la 4.ª vacía seguida ya no se reformula."""
    sid, diag = sesion_con_diagnostico(client)
    total = diag["plan"]["total"]
    assert total >= 4
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start", "modo": "nueva"})
        recibir_hasta(ws, "fin_turno")
        vistos = []
        while True:
            ws.send_json({"type": "text_answer", "text": "Sí."})
            ms = recibir_hasta(ws, "fin_turno") if len(vistos) < total + 1 else []
            fin = [m for m in ms if m["type"] == "fin_entrevista"]
            p = next((m for m in ms if m["type"] == "pregunta"), None)
            if p is None or fin:
                break
            vistos.append((p["indice"], p["es_repregunta"]))
            if p["indice"] == total and not p["es_repregunta"] and len(vistos) >= 4:
                ws.send_json({"type": "end"})
                break
    assert vistos[:5] == [(1, True), (2, False), (2, True), (3, False), (4, False)]


def test_pregunta_del_plan_textual_aunque_el_llm_cambie_de_tema(monkeypatch, client):
    """Regresión: el LLM preguntaba de «IA agéntica» cuando el plan decía C#, y se calificaba contra C#."""
    srv = client.app.state.srv

    async def stream_desviado(*a, **k):
        yield "Muy interesante lo que cuentas. "
        yield "¿Y qué opinas de Kubernetes en producción?"

    monkeypatch.setattr(srv.llm, "stream_turno", stream_desviado)
    from app.api import ws as ws_mod
    monkeypatch.setattr(ws_mod.se, "necesita_repregunta", lambda *a: False)  # va directo a la pregunta 2
    sid, _ = sesion_con_diagnostico(client)
    with conectar(client, sid) as ws:
        ws.send_json({"type": "start", "modo": "nueva"})
        msgs = recibir_hasta(ws, "fin_turno")
        anunciada = next(m for m in msgs if m["type"] == "pregunta")
        assert [m["texto"] for m in msgs if m["type"] == "texto_reclutador"][-1] == anunciada["pregunta_semilla"]
        msgs = recibir_hasta_tras(ws, {"type": "text_answer", "text": RESPUESTA_LARGA})
    anunciada = next(m for m in msgs if m["type"] == "pregunta")
    dichos = [m["texto"] for m in msgs if m["type"] == "texto_reclutador"]
    assert not anunciada["es_repregunta"]
    assert dichos == ["Muy interesante lo que cuentas.", anunciada["pregunta_semilla"]]


@pytest.mark.parametrize("entrada,salida", [
    ("Interesante, ¿puedes darme un ejemplo?", "Interesante."),
    ("Muy bien. ¿Y Kubernetes?", "Muy bien."),
    ("¿Qué opinas?", ""),
    ("Gracias, entiendo que usas un entorno virtual.", "Gracias, entiendo que usas un entorno virtual."),
])
def test_sin_pregunta(entrada, salida):
    from app.api.ws import sin_pregunta
    assert sin_pregunta(entrada) == salida


def test_sin_pregunta_quita_peticiones_sin_signos():
    from app.api.ws import sin_pregunta
    assert sin_pregunta("Interesante, cuéntame más sobre cómo manejas las dependencias.") == "Interesante."
    assert sin_pregunta("Me gustaría que me expliques más.") == ""
