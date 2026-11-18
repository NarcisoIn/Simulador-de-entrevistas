"""Errores de la API con el formato del contrato: {"detail": {"codigo", "mensaje"}}. Nunca trazas."""
from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("simulador.api")


class ApiError(HTTPException):
    def __init__(self, status: int, codigo: str, mensaje: str):
        super().__init__(status_code=status, detail={"codigo": codigo, "mensaje": mensaje})
        self.codigo = codigo


def sesion_no_encontrada() -> ApiError:
    return ApiError(404, "sesion_no_encontrada",
                    "La sesión no existe o caducó. Vuelve a empezar desde Analizar.")


def entrevista_activa() -> ApiError:
    return ApiError(409, "entrevista_activa",
                    "Hay una entrevista en curso. Termínala antes de cambiar el CV o la vacante.")


def llm_no_disponible(mensaje: str | None = None) -> ApiError:
    return ApiError(503, "llm_no_disponible", mensaje or (
        "El modelo de IA local no responde. Revisa que Ollama esté corriendo e intenta de nuevo."))


_GENERICOS = {
    400: ("solicitud_invalida", "La solicitud no es válida."),
    404: ("no_encontrado", "El recurso no existe."),
    405: ("metodo_no_permitido", "Método no permitido."),
}


def instalar(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        if isinstance(exc.detail, dict) and "codigo" in exc.detail:
            detail = exc.detail
        else:
            codigo, mensaje = _GENERICOS.get(exc.status_code, (f"http_{exc.status_code}", "Error."))
            detail = {"codigo": codigo, "mensaje": mensaje}
        return JSONResponse({"detail": detail}, status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, exc: RequestValidationError):
        codigo, mensaje = "entrada_invalida", "Los datos enviados no son válidos."
        for err in exc.errors():
            loc = [str(x) for x in err.get("loc", ())]
            if "texto" in loc and err.get("type") == "string_too_long":
                codigo, mensaje = "vacante_larga", "La vacante supera los 8000 caracteres. Recórtala."
                break
            if "texto" in loc and err.get("type") == "string_too_short":
                codigo, mensaje = "vacante_corta", "La vacante es demasiado corta. Pega el texto completo."
                break
        return JSONResponse({"detail": {"codigo": codigo, "mensaje": mensaje}}, status_code=422)

    @app.exception_handler(Exception)
    async def _interno(request: Request, exc: Exception):
        # Solo el tipo de excepción y la ruta: el mensaje podría contener datos del CV.
        log.error("Error interno en %s %s: %s", request.method, request.url.path, type(exc).__name__)
        return JSONResponse({"detail": {"codigo": "interno", "mensaje": "Ocurrió un error interno."}},
                            status_code=500)
