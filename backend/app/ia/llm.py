"""Servicio de LLM: Ollama real (GPU) o FakeLLM (AI_MODE=mock, §9).

Basado en referencia/simulador-voz/app/llm.py. Reglas (§2): candado global para TODA llamada,
`num_ctx` fijo, `temperature=0` para extraer y evaluar, JSON Schema de Pydantic en `format`,
un reintento con el error de validación y después degradación. Ollama caído ⇒ LlmNoDisponible (503).
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Literal, TypeVar

import httpx
from ollama import AsyncClient, ResponseError
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.ia import prompts
from app.ia.se_puente import se
from app.modelos import (
    Diagnostico, EvaluacionLLM, ExtraccionCV, ExtraccionVacante, HabilidadLLM, PreguntaPlan, Resultados,
    ResumenLLM,
)

log = logging.getLogger("simulador.llm")
M = TypeVar("M", bound=BaseModel)
OrigenEval = Literal["llm", "simulada"]


def _cerrar_truncado(contenido: str) -> str:
    """Si la salida se cortó por `num_predict` dentro de la última lista (requisitos, habilidades…),
    la cierra tras el último objeto completo. Reintentar no sirve: el límite de tokens es el mismo.
    ponytail: solo cubre el corte dentro de la última lista del esquema, que es donde ocurre."""
    try:
        json.loads(contenido)
        return contenido
    except ValueError:
        pass
    i = contenido.rfind("}")
    while i > 0:
        candidato = contenido[:i + 1] + "]}"
        try:
            json.loads(candidato)
            log.warning("Salida JSON truncada: se conservan los elementos completos")
            return candidato
        except ValueError:
            i = contenido.rfind("}", 0, i)
    return contenido


class LlmNoDisponible(Exception):
    """Ollama no responde, el modelo no está descargado o se agotó el tiempo."""

    def __init__(self, mensaje: str):
        super().__init__(mensaje)
        self.mensaje = mensaje


class SalidaInvalida(Exception):
    """El modelo respondió dos veces con JSON que no cumple el esquema."""


def _errores(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc'])) or 'raíz'}: {e['msg']}"
                     for e in exc.errors(include_input=False, include_url=False))[:600]


def _vacios_a_none(obj: M) -> M:
    """El LLM a veces responde "" en lugar de null en campos opcionales de primer nivel."""
    cambios = {k: None for k, f in type(obj).model_fields.items()
               if f.default is None and isinstance(getattr(obj, k), str) and not getattr(obj, k).strip()}
    return obj.model_copy(update=cambios) if cambios else obj


class ServicioLLM:
    modo: Literal["real", "mock"]
    modelo: str
    lock: asyncio.Lock

    async def disponible(self) -> bool: ...
    async def modelo_en_gpu(self) -> bool | None: ...
    async def precalentar(self) -> None: ...
    async def extraer_cv(self, texto: str) -> tuple[ExtraccionCV | None, bool]: ...
    async def extraer_vacante(self, texto: str) -> tuple[ExtraccionVacante | None, bool]: ...
    async def resumen_diagnostico(self, d: Diagnostico) -> str | None: ...
    async def resumen_desempeno(self, r: Resultados) -> str | None: ...
    async def evaluar(self, p: PreguntaPlan, pregunta_dicha: str, respuesta: str) -> tuple[EvaluacionLLM, OrigenEval]: ...
    def stream_turno(self, mensajes: list[dict], p: PreguntaPlan, *, es_repregunta: bool,
                     primera: bool) -> AsyncIterator[str]: ...
    async def aclose(self) -> None: ...


# =========================================================================== Ollama
class OllamaLLM(ServicioLLM):
    modo = "real"

    def __init__(self, s: Settings):
        self.s = s
        self.modelo = s.ollama_model
        self.client = AsyncClient(host=s.ollama_host)
        self.http = httpx.AsyncClient(base_url=s.ollama_host, timeout=2.5)
        self.lock = asyncio.Lock()  # una sola inferencia a la vez (8 GB de VRAM)

    def _extra(self) -> dict:
        return {"think": self.s.ollama_think} if self.s.ollama_think is not None else {}

    def _opciones(self, temperatura: float, num_predict: int | None = None) -> dict:
        o = {"num_ctx": self.s.ollama_num_ctx, "temperature": temperatura}
        if num_predict:
            o["num_predict"] = num_predict
        return o

    @staticmethod
    def _traducir(exc: BaseException) -> LlmNoDisponible:
        if isinstance(exc, ResponseError) and exc.status_code == 404:
            return LlmNoDisponible("El modelo configurado no está descargado en Ollama (ollama pull).")
        if isinstance(exc, TimeoutError):
            return LlmNoDisponible("El modelo de IA tardó demasiado en responder. Intenta de nuevo.")
        return LlmNoDisponible("El modelo de IA local no responde. Revisa que Ollama esté corriendo "
                               "e intenta de nuevo.")

    async def _chat(self, mensajes: list[dict], *, schema: dict | None, temperatura: float,
                    timeout: float, num_predict: int | None = None) -> str:
        try:
            async with self.lock:
                async with asyncio.timeout(timeout):
                    r = await self.client.chat(
                        model=self.modelo, messages=mensajes, stream=False, format=schema,
                        options=self._opciones(temperatura, num_predict), keep_alive=self.s.ollama_keep_alive,
                        **self._extra())
        except (ConnectionError, httpx.HTTPError, ResponseError, TimeoutError, OSError) as exc:
            log.warning("Ollama falló: %s", type(exc).__name__)
            raise self._traducir(exc) from None
        return r.message.content or ""

    async def _json(self, modelo: type[M], mensajes: list[dict], *, timeout: float,
                    num_predict: int | None = None, etiqueta: str) -> M:
        """Una llamada + un reintento con el error de validación. Lanza SalidaInvalida o LlmNoDisponible."""
        schema = modelo.model_json_schema()
        msgs = list(mensajes)
        for intento in (1, 2):
            t0 = time.perf_counter()
            contenido = await self._chat(msgs, schema=schema, temperatura=0, timeout=timeout,
                                         num_predict=num_predict)
            try:
                obj = _vacios_a_none(modelo.model_validate_json(_cerrar_truncado(contenido)))
                log.info("%s OK en %.2f s (intento %d, %d caracteres)", etiqueta, time.perf_counter() - t0,
                         intento, len(contenido))
                return obj
            except ValidationError as exc:
                log.warning("%s: JSON inválido en intento %d (%d errores)", etiqueta, intento, exc.error_count())
                msgs = [*mensajes, {"role": "assistant", "content": contenido[:4000]},
                        prompts.correccion_json(_errores(exc))]
        raise SalidaInvalida(etiqueta)

    async def disponible(self) -> bool:
        try:
            r = await self.http.get("/api/version")
            return r.status_code == 200
        except httpx.HTTPError:
            return False

    async def modelo_en_gpu(self) -> bool | None:
        try:
            r = await self.http.get("/api/ps")
            r.raise_for_status()
            modelos = r.json().get("models", [])
        except (httpx.HTTPError, ValueError):
            return None
        for m in modelos:
            if m.get("name") == self.modelo or m.get("model") == self.modelo:
                return bool(m.get("size")) and m.get("size_vram") == m.get("size")
        return False

    async def precalentar(self) -> None:
        await self._chat([{"role": "user", "content": "ok"}], schema=None, temperatura=0, timeout=120,
                         num_predict=1)

    async def extraer_cv(self, texto: str) -> tuple[ExtraccionCV | None, bool]:
        try:
            return await self._json(ExtraccionCV, prompts.mensajes_extraccion_cv(texto, self.s.max_cv_chars),
                                    timeout=self.s.timeout_extraccion_s,
                                    num_predict=self.s.ollama_num_predict_extraccion, etiqueta="Extracción CV"), False
        except SalidaInvalida:
            return None, True

    async def extraer_vacante(self, texto: str) -> tuple[ExtraccionVacante | None, bool]:
        try:
            return await self._json(ExtraccionVacante,
                                    prompts.mensajes_extraccion_vacante(texto, self.s.max_vacante_chars),
                                    timeout=self.s.timeout_extraccion_s,
                                    num_predict=self.s.ollama_num_predict_extraccion,
                                    etiqueta="Extracción vacante"), False
        except SalidaInvalida:
            return None, True

    async def _resumen(self, mensajes: list[dict], etiqueta: str) -> str | None:
        try:
            r = await self._json(ResumenLLM, mensajes, timeout=self.s.timeout_evaluacion_s, num_predict=200,
                                 etiqueta=etiqueta)
            return r.resumen.strip() or None
        except (SalidaInvalida, LlmNoDisponible):
            return None  # se queda la plantilla

    async def resumen_diagnostico(self, d: Diagnostico) -> str | None:
        return await self._resumen(prompts.mensajes_resumen_diagnostico(d), "Resumen diagnóstico")

    async def resumen_desempeno(self, r: Resultados) -> str | None:
        return await self._resumen(prompts.mensajes_resumen_desempeno(r), "Resumen desempeño")

    async def evaluar(self, p: PreguntaPlan, pregunta_dicha: str, respuesta: str) -> tuple[EvaluacionLLM, OrigenEval]:
        try:
            ev = await self._json(EvaluacionLLM, prompts.mensajes_evaluacion(p, pregunta_dicha, respuesta),
                                  timeout=self.s.timeout_evaluacion_s, num_predict=900,
                                  etiqueta=f"Evaluación {p.id}")
            return ev, "llm"
        except (SalidaInvalida, LlmNoDisponible):
            return se.evaluacion_simulada(respuesta, p), "simulada"

    async def stream_turno(self, mensajes: list[dict], p: PreguntaPlan, *, es_repregunta: bool,
                           primera: bool) -> AsyncIterator[str]:
        """Streaming del entrevistador. El candado se suelta al terminar o al cancelar (finally)."""
        try:
            async with self.lock:
                async with asyncio.timeout(self.s.timeout_turno_s):
                    stream = await self.client.chat(
                        model=self.modelo, messages=mensajes, stream=True, options=self._opciones(0.7),
                        keep_alive=self.s.ollama_keep_alive, **self._extra())
                    try:
                        async for chunk in stream:
                            piece = chunk.message.content
                            if piece:
                                yield piece
                    finally:
                        await stream.aclose()
        except (ConnectionError, httpx.HTTPError, ResponseError, TimeoutError, OSError) as exc:
            log.warning("Ollama falló en el turno: %s", type(exc).__name__)
            raise self._traducir(exc) from None

    async def aclose(self) -> None:
        await self.http.aclose()


# =========================================================================== Fake
class FakeLLM(ServicioLLM):
    """Determinista y sin red: extracción por alias, preguntas semilla, evaluación por alias."""

    modo = "mock"
    modelo = "simulado"

    def __init__(self, s: Settings):
        self.s = s
        self.lock = asyncio.Lock()
        self.llamadas: dict[str, int] = {}

    def _contar(self, k: str) -> None:
        self.llamadas[k] = self.llamadas.get(k, 0) + 1

    async def disponible(self) -> bool:
        return True

    async def modelo_en_gpu(self) -> bool | None:
        return None

    async def precalentar(self) -> None:
        return None

    async def extraer_cv(self, texto: str) -> tuple[ExtraccionCV | None, bool]:
        self._contar("extraer_cv")
        habs = [HabilidadLLM(termino=h.termino[:80], cita=h.evidencia[:160]) for h in se.barrer_alias(texto)][:30]
        primera = next((ln.strip() for ln in texto.splitlines() if ln.strip()), "")
        nombre = primera if (len(primera) <= 60 and not any(c.isdigit() for c in primera)
                             and "@" not in primera and len(primera.split()) >= 2) else None
        return ExtraccionCV(nombre=nombre, habilidades=habs), False

    async def extraer_vacante(self, texto: str) -> tuple[ExtraccionVacante | None, bool]:
        self._contar("extraer_vacante")
        return None, False  # el SE usa barrido por alias + heurística; no es "parcial" en mock

    async def resumen_diagnostico(self, d: Diagnostico) -> str | None:
        return None

    async def resumen_desempeno(self, r: Resultados) -> str | None:
        return None

    async def evaluar(self, p: PreguntaPlan, pregunta_dicha: str, respuesta: str) -> tuple[EvaluacionLLM, OrigenEval]:
        self._contar("evaluar")
        return se.evaluacion_simulada(respuesta, p), "simulada"

    async def stream_turno(self, mensajes: list[dict], p: PreguntaPlan, *, es_repregunta: bool,
                           primera: bool) -> AsyncIterator[str]:
        self._contar("turno")
        if es_repregunta:
            texto = (f"Entiendo, gracias. ¿Me puedes dar un ejemplo concreto de algo que hayas hecho "
                     f"relacionado con {p.competencia}?")
        elif primera:
            texto = f"Empecemos. {p.pregunta_semilla}"
        else:
            texto = f"Gracias por tu respuesta, pasemos a otro tema. {p.pregunta_semilla}"
        async with self.lock:
            for palabra in texto.split(" "):
                await asyncio.sleep(0)
                yield palabra + " "

    async def aclose(self) -> None:
        return None


def crear_llm(s: Settings) -> ServicioLLM:
    return FakeLLM(s) if s.mock else OllamaLLM(s)
