"""Cliente de Ollama con streaming."""
from collections.abc import AsyncIterator

from ollama import AsyncClient

from .config import Settings


class InterviewLLM:
    def __init__(self, settings: Settings):
        self.client = AsyncClient(host=settings.ollama_host)
        self.model = settings.ollama_model
        self.keep_alive = settings.ollama_keep_alive
        self.think = settings.ollama_think
        self.options = {"num_ctx": settings.ollama_num_ctx, "temperature": 0.7}

    def _extra(self) -> dict:
        return {"think": self.think} if self.think is not None else {}

    async def stream_reply(self, messages: list[dict]) -> AsyncIterator[str]:
        stream = await self.client.chat(
            model=self.model,
            messages=messages,
            stream=True,
            options=self.options,
            keep_alive=self.keep_alive,
            **self._extra(),
        )
        async for chunk in stream:
            piece = chunk.message.content
            if piece:
                yield piece

    async def warm_up(self) -> None:
        """Carga el modelo en la GPU para que el primer turno no espere la carga."""
        await self.client.chat(
            model=self.model,
            messages=[{"role": "user", "content": "ok"}],
            options={**self.options, "num_predict": 1},
            keep_alive=self.keep_alive,
            **self._extra(),
        )
