# ADR 0002. Modelo LLM: qwen2.5:7b

- Estado: aceptada (2026-11-17)

## Contexto
RTX 4060 Laptop con 8 GB de VRAM, 16 GB de RAM. La GPU es solo para el LLM; Whisper y Piper corren en CPU. La voz exige poca latencia a la primera oración (meta ≤ 2.5 s) y la extracción exige JSON confiable.

## Decisión
- `qwen2.5:7b` (Q4_K_M, ~4.7 GB + ~0.5 GB de KV con `num_ctx=8192` fijo). Sin modo de razonamiento ⇒ sin silencios. Ya instalado.
- `qwen3:8b` queda como alternativa con `OLLAMA_THINK=false` y `num_ctx=6144`, solo si `make smoke` valida el JSON 3 de 3 (hay reportes de que `format` se ignora con `think=false`).
- Descartados: `deepseek-r1:8b` (razona antes de contestar), `mistral-nemo` (7.1 GB), `qwen2.5-coder:7b` (no apto para diálogo).
- Un solo `asyncio.Lock` global para Ollama; precalentado con `num_predict=1`; `keep_alive=30m`.

## Consecuencias
- Configurable con `OLLAMA_MODEL`. Las métricas reales van en `docs/metricas.md` (Fase 4).

## Benchmark
Pendiente (`scripts/bench_modelos.py`, Fase 4, solo con autorización para descargar `qwen3:8b`).
