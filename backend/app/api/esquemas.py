"""Agrega a /openapi.json los modelos que no aparecen en rutas REST (WS y NDJSON),
para que openapi-typescript genere sus tipos en frontend/src/lib/api-types.ts."""
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from pydantic.json_schema import models_json_schema

from app import modelos as m

EXTRA = [
    m.EvaluacionProgreso, m.EvaluacionFin, m.EvaluacionError, m.MuletillaConteo, m.WsStart, m.WsTextAnswer, m.WsEnd, m.WsSesion,
    m.WsPregunta, m.WsEstado, m.WsTextoReclutador, m.WsTranscripcion, m.WsLatencias,
    m.WsFinTurno, m.WsFinEntrevista, m.WsError, m.ErrorApi,
]


def instalar(app: FastAPI) -> None:
    def openapi() -> dict:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
        _, defs = models_json_schema([(x, "serialization") for x in EXTRA],
                                     ref_template="#/components/schemas/{model}")
        schema.setdefault("components", {}).setdefault("schemas", {}).update(defs.get("$defs", {}))
        app.openapi_schema = schema
        return schema

    app.openapi = openapi
