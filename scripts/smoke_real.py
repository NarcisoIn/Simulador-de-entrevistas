#!/usr/bin/env python3
"""Prueba de humo REAL (Fase 4): Ollama en GPU, extracción con JSON válido y latencias STT/LLM/TTS.

Escribe docs/metricas.md con lo medido. Requiere Ollama corriendo (en fish):
    OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve
Uso: make smoke   (o: cd backend; and AI_MODE=real uv run python ../scripts/smoke_real.py)
"""
import asyncio
import os
import platform
import sys
import time
import wave
from dataclasses import replace
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "backend"))
os.environ["AI_MODE"] = "real"

from app.config import Settings  # noqa: E402
from app.documentos import extraer_texto  # noqa: E402
from app.ia import prompts  # noqa: E402
from app.ia.llm import OllamaLLM  # noqa: E402
from app.ia.se_puente import SE_REAL, se  # noqa: E402
from app.voz.stt import SpeechToText  # noqa: E402
from app.voz.texto import clean_for_tts, pop_sentences  # noqa: E402
from app.voz.tts import PiperTTS  # noqa: E402

FIX = REPO / "backend" / "tests" / "fixtures"
CORRIDAS = 3


def leer_cv() -> tuple[str, str]:
    for nombre in ("cv_ejemplo.pdf", "cv_ejemplo.txt"):
        p = FIX / nombre
        if p.exists():
            return nombre, extraer_texto(nombre, p.read_bytes(), 10).texto
    raise SystemExit("Falta backend/tests/fixtures/cv_ejemplo.(pdf|txt). Corre make setup.")


async def primera_oracion(llm: OllamaLLM, mensajes, p) -> tuple[float, str]:
    t0 = time.perf_counter()
    buf = ""
    async for pieza in llm.stream_turno(mensajes, p, es_repregunta=False, primera=True):
        buf += pieza
        oraciones, buf = pop_sentences(buf)
        if oraciones:
            return time.perf_counter() - t0, clean_for_tts(oraciones[0])
    return time.perf_counter() - t0, clean_for_tts(buf)


async def main() -> int:
    s = Settings()
    llm = OllamaLLM(s)
    filas: list[tuple[str, str, str]] = []
    ok = True

    def fila(nombre: str, valor: str, meta: str = "") -> None:
        filas.append((nombre, valor, meta))
        print(f"  {nombre}: {valor} {meta}")

    print(f"Modelo: {s.ollama_model} | SE: {'real' if SE_REAL else 'STUB'}")
    if not await llm.disponible():
        print("Ollama no responde. Lánzalo en otra terminal (fish):\n"
              "  OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve")
        return 1

    t = time.perf_counter()
    await llm.precalentar()
    fila("Carga del modelo (precalentamiento)", f"{time.perf_counter() - t:.1f} s")
    gpu = await llm.modelo_en_gpu()
    fila("Modelo 100 % en GPU (ollama ps)", {True: "sí", False: "NO", None: "no se pudo consultar"}[gpu])
    ok &= gpu is True

    nombre_cv, texto_cv = leer_cv()
    texto_vac = (FIX / "vacante_ejemplo.txt").read_text(encoding="utf-8")
    tiempos, validos, pcts = [], 0, []
    for _ in range(CORRIDAS):
        t = time.perf_counter()
        ext_cv, parcial_cv = await llm.extraer_cv(texto_cv[:s.max_cv_chars])
        ext_v, parcial_v = await llm.extraer_vacante(texto_vac)
        tiempos.append(time.perf_counter() - t)
        validos += (not parcial_cv) and (not parcial_v)
        perfil = se.construir_perfil(texto_cv, ext_cv)
        vac = se.resumir_vacante(texto_vac, ext_v, perfil)
        d = se.diagnosticar(perfil, vac, fecha="2026-01-01", archivo_cv=nombre_cv, n_preguntas=s.interview_questions)
        pcts.append(d.porcentaje)
    fila("Extracción CV + vacante con JSON válido", f"{validos}/{CORRIDAS}")
    fila("Tiempo de extracción CV + vacante (promedio)", f"{sum(tiempos) / len(tiempos):.1f} s",
         f"(meta diagnóstico ≤ 25 s; corridas: {', '.join(f'{x:.1f}' for x in tiempos)})")
    fila("Porcentaje en 3 corridas", ", ".join(map(str, pcts)), "(debe ser igual)")
    ok &= validos == CORRIDAS and len(set(pcts)) == 1

    p = d.plan.preguntas[0]
    mensajes = [{"role": "system", "content": prompts.sistema_entrevistador(perfil, vac, p)},
                {"role": "user", "content": prompts.instruccion_turno(p, es_repregunta=False, primera=True,
                                                                       total=d.plan.total)}]
    llm_s, oracion = await primera_oracion(llm, mensajes, p)
    fila("LLM: tiempo a la primera oración", f"{llm_s:.2f} s", "(meta ≤ 2.5 s)")

    tts = PiperTTS(s.piper_model_path, s.piper_length_scale)
    t = time.perf_counter()
    await tts.precalentar()
    fila("Carga de la voz de Piper", f"{time.perf_counter() - t:.2f} s")
    t = time.perf_counter()
    await tts.synthesize(oracion or "Hola, empecemos con la entrevista.")
    fila("TTS de la primera oración (Piper, CPU)", f"{time.perf_counter() - t:.2f} s")

    wav = FIX / "respuesta.wav"
    if wav.exists():
        with wave.open(str(wav), "rb") as w:
            dur = w.getnframes() / w.getframerate()
        stt = SpeechToText(replace(s))
        t = time.perf_counter()
        await asyncio.to_thread(stt.cargar)
        fila("Carga de Whisper", f"{time.perf_counter() - t:.1f} s")
        t = time.perf_counter()
        r = await asyncio.to_thread(stt.transcribir, wav.read_bytes(),
                                    prompts.prompt_whisper(se.terminos_whisper(perfil, vac)))
        stt_s = time.perf_counter() - t
        fila("STT de respuesta.wav", f"{stt_s:.2f} s", f"({dur:.1f} s de audio, {len(r.palabras)} palabras; "
                                                       "meta ≤ 1.5 s para 30 s)")
    else:
        fila("STT", "omitido", "(falta respuesta.wav; corre make setup)")
    await llm.aclose()

    salida = REPO / "docs" / "metricas.md"
    lineas = [
        "# Métricas medidas (make smoke)", "",
        f"- Fecha: {datetime.now():%Y-%m-%d %H:%M}",
        f"- Modelo: `{s.ollama_model}` (num_ctx={s.ollama_num_ctx}); Whisper `{s.whisper_model}` "
        f"({s.whisper_device}, {s.whisper_compute_type}, {s.whisper_cpu_threads} hilos); TTS `{tts.etiqueta}`",
        f"- Sistema: {platform.system()} {platform.release()}, Python {platform.python_version()}",
        f"- Sistema experto: {'real' if SE_REAL else 'stub'}", "",
        "| Medición | Valor | Nota |", "|---|---|---|",
        *[f"| {a} | {b} | {c} |" for a, b, c in filas], "",
        f"Resultado: {'OK' if ok else 'REVISAR'}", "",
    ]
    salida.write_text("\n".join(lineas), encoding="utf-8")
    print(f"\nEscrito {salida.relative_to(REPO)} — {'OK' if ok else 'REVISAR'}")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
