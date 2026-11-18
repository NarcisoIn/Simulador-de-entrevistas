#!/usr/bin/env python3
"""Compara modelos de Ollama ya descargados (no descarga nada): JSON válido de 3, tiempo de extracción
y tiempo a la primera oración. Imprime una tabla Markdown para docs/adr/0002-modelo-llm.md.

Uso (fish): cd backend; and uv run python ../scripts/bench_modelos.py qwen2.5:7b qwen3:8b
"""
import asyncio
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "backend"))
sys.path.insert(0, str(REPO / "scripts"))
os.environ["AI_MODE"] = "real"

import httpx  # noqa: E402

from app.config import Settings  # noqa: E402
from app.ia import prompts  # noqa: E402
from app.ia.llm import OllamaLLM  # noqa: E402
from app.ia.se_puente import se  # noqa: E402
from smoke_real import leer_cv, primera_oracion  # noqa: E402

FIX = REPO / "backend" / "tests" / "fixtures"


async def medir(s: Settings, texto_cv: str, nombre_cv: str, texto_vac: str) -> tuple[int, float, float]:
    llm = OllamaLLM(s)
    await llm.precalentar()
    validos, tiempos, primeras = 0, [], []
    for _ in range(3):
        t = time.perf_counter()
        ext, parcial = await llm.extraer_cv(texto_cv)
        tiempos.append(time.perf_counter() - t)
        validos += not parcial
        perfil = se.construir_perfil(texto_cv, ext)
        vac = se.resumir_vacante(texto_vac, None, perfil)
        d = se.diagnosticar(perfil, vac, fecha="2026-01-01", archivo_cv=nombre_cv, n_preguntas=s.interview_questions)
        p = d.plan.preguntas[0]
        msgs = [{"role": "system", "content": prompts.sistema_entrevistador(perfil, vac, p)},
                {"role": "user", "content": prompts.instruccion_turno(p, es_repregunta=False, primera=True,
                                                                       total=d.plan.total)}]
        primeras.append((await primera_oracion(llm, msgs, p))[0])
    await llm.aclose()
    return validos, sum(tiempos) / 3, sum(primeras) / 3


async def main(modelos: list[str]) -> int:
    base = Settings()
    tags = httpx.get(f"{base.ollama_host}/api/tags", timeout=5).json().get("models", [])
    presentes = {m["name"] for m in tags}
    nombre_cv, texto_cv = leer_cv()
    texto_vac = (FIX / "vacante_ejemplo.txt").read_text(encoding="utf-8")
    print("| Modelo | JSON válido (de 3) | Extracción CV (prom.) | Primera oración (prom.) |")
    print("|---|---|---|---|")
    for m in modelos:
        if m not in presentes and f"{m}:latest" not in presentes:
            print(f"| {m} | no descargado | — | — |")
            continue
        s = replace(base, ollama_model=m, ollama_think=False if m.startswith("qwen3") else base.ollama_think)
        v, ext_s, pri_s = await medir(s, texto_cv, nombre_cv, texto_vac)
        print(f"| {m} | {v}/3 | {ext_s:.1f} s | {pri_s:.2f} s |")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:] or ["qwen2.5:7b"])))
