"""Sesiones en memoria con caducidad (TTL deslizante) y limpieza periódica. Sin disco ni BD."""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

from app.modelos import (
    ArchivoInfo, CandidatoResumen, Diagnostico, ExtraccionVacante, PerfilCV, RespuestaRegistrada,
    Resultados, VacanteResumen,
)

log = logging.getLogger("simulador.sesiones")

EstadoEntrevista = Literal["ninguna", "activa", "interrumpida", "terminada"]


@dataclass(repr=False)  # repr desactivado: la sesión guarda datos personales
class Sesion:
    id: str
    expira: float  # time.time()
    # Analizar
    perfil: PerfilCV | None = None
    candidato: CandidatoResumen | None = None
    archivo: ArchivoInfo | None = None
    texto_vacante: str | None = None
    vacante: VacanteResumen | None = None
    cache_vacante: dict[str, tuple[ExtraccionVacante | None, bool]] = field(default_factory=dict)
    vacante_seq: int = 0
    # Diagnóstico
    diagnostico: Diagnostico | None = None
    # Entrevista
    entrevista: EstadoEntrevista = "ninguna"
    ws_activo: bool = False
    t0: float | None = None  # time.monotonic() del mensaje `sesion`
    duracion_s: float = 0.0
    respuestas: list[RespuestaRegistrada] = field(default_factory=list)
    repreguntadas: set[str] = field(default_factory=set)
    textos_pregunta: dict[str, str] = field(default_factory=dict)  # pregunta_id -> lo dicho
    historial: list[dict] = field(default_factory=list)  # mensajes para el LLM
    seq_audio: int = 0
    semillas_usadas: set[str] = field(default_factory=set)  # para no repetir preguntas al repetir
    # Resultados
    resultados: Resultados | None = None
    evaluando: float = 0.0  # time.monotonic() de inicio; 0 = no

    def __repr__(self) -> str:
        return f"Sesion(id={self.id[:8]}…)"

    @property
    def expira_en(self) -> str:
        return datetime.fromtimestamp(self.expira, timezone.utc).isoformat()

    def respondidas(self) -> int:
        if not self.diagnostico:
            return 0
        ids = {p.id for p in self.diagnostico.plan.preguntas}
        return len({r.pregunta_id for r in self.respuestas} & ids)

    def reiniciar_entrevista(self) -> None:
        self.respuestas = []
        self.repreguntadas = set()
        self.textos_pregunta = {}
        self.historial = []
        self.resultados = None
        self.t0 = None
        self.duracion_s = 0.0
        self.seq_audio = 0
        self.entrevista = "ninguna"

    def invalidar_diagnostico(self) -> None:
        """Otro CV, otra vacante o recalcular: los pregunta_id cambian."""
        self.diagnostico = None
        self.reiniciar_entrevista()

    def borrar(self) -> None:
        """Suelta todas las referencias a datos personales."""
        self.perfil = self.candidato = self.archivo = None
        self.texto_vacante = None
        self.vacante = None
        self.cache_vacante = {}
        self.invalidar_diagnostico()


class AlmacenSesiones:
    def __init__(self, ttl_min: int):
        self.ttl_s = ttl_min * 60
        self._sesiones: dict[str, Sesion] = {}
        self._tarea: asyncio.Task | None = None

    def crear(self) -> Sesion:
        sid = str(uuid.uuid4())
        s = Sesion(id=sid, expira=time.time() + self.ttl_s)
        self._sesiones[sid] = s
        log.info("Sesión creada %s (activas: %d)", sid[:8], len(self._sesiones))
        return s

    def obtener(self, sid: str, *, tocar: bool = True) -> Sesion | None:
        try:
            sid = str(uuid.UUID(sid, version=4))
        except (ValueError, AttributeError, TypeError):
            return None
        s = self._sesiones.get(sid)
        if s is None:
            return None
        if s.expira <= time.time() and not s.ws_activo:
            self.eliminar(sid)
            return None
        if tocar:
            s.expira = time.time() + self.ttl_s
        return s

    def eliminar(self, sid: str) -> None:
        s = self._sesiones.pop(sid, None)
        if s is not None:
            s.borrar()
            log.info("Sesión eliminada %s", sid[:8])

    def limpiar(self) -> int:
        ahora = time.time()
        vencidas = [sid for sid, s in self._sesiones.items() if s.expira <= ahora and not s.ws_activo]
        for sid in vencidas:
            self.eliminar(sid)
        return len(vencidas)

    def __len__(self) -> int:
        return len(self._sesiones)

    async def _bucle(self, cada_s: float) -> None:
        while True:
            await asyncio.sleep(cada_s)
            n = self.limpiar()
            if n:
                log.info("Limpieza TTL: %d sesiones caducadas", n)

    def iniciar_limpieza(self, cada_s: float = 60) -> None:
        if self._tarea is None:
            self._tarea = asyncio.create_task(self._bucle(cada_s))

    async def detener(self) -> None:
        if self._tarea:
            self._tarea.cancel()
            try:
                await self._tarea
            except asyncio.CancelledError:
                pass
            self._tarea = None
        for sid in list(self._sesiones):
            self.eliminar(sid)

