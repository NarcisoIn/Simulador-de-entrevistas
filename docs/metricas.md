# Métricas medidas (make smoke)

- Fecha: 2026-11-18 09:06
- Modelo: `qwen2.5:7b` (num_ctx=8192); Whisper `small` (cpu, int8, 8 hilos); TTS `piper es_MX-claude-high`
- Sistema: Linux 7.3.4-200.fc44.x86_64, Python 3.12.16
- Sistema experto: real

| Medición | Valor | Nota |
|---|---|---|
| Carga del modelo (precalentamiento) | 0.1 s |  |
| Modelo 100 % en GPU (ollama ps) | sí |  |
| Extracción CV + vacante con JSON válido | 3/3 |  |
| Tiempo de extracción CV + vacante (promedio) | 26.6 s | (meta diagnóstico ≤ 25 s; corridas: 26.4, 26.6, 26.7) |
| Porcentaje en 3 corridas | 70, 70, 70 | (debe ser igual) |
| LLM: tiempo a la primera oración | 1.30 s | (meta ≤ 2.5 s) |
| Carga de la voz de Piper | 0.38 s |  |
| TTS de la primera oración (Piper, CPU) | 0.20 s |  |
| Carga de Whisper | 1.1 s |  |
| STT de respuesta.wav | 2.75 s | (29.3 s de audio, 75 palabras; meta ≤ 1.5 s para 30 s) |

Resultado: OK

## Análisis de las metas que no se cumplen (2026-11-18)

**Extracción (26.6 s contra meta de 25 s).** El smoke suma dos llamadas que en la app ocurren en pasos distintos. Medido por separado con `qwen2.5:7b` en GPU:

| Llamada | Cuándo ocurre en la app | Tiempo |
|---|---|---|
| Extracción del CV | Al subir el PDF (paso Analizar) | 16.0 s |
| Extracción de la vacante | Al enviar la vacante (paso Analizar) | 10.9 s |
| Motor de reglas | Al pedir el diagnóstico | < 0.1 s |

La espera más larga que ve el usuario es de 16 s.

**STT (2.6–2.75 s para 29.3 s de audio contra meta de 1.5 s).** Whisper `small` en CPU int8, `beam_size=1`. Hilos medidos: 8 → 2.6 s, 12 → 2.8 s, 16 → 2.8 s; se queda en 8. Va a ~11× tiempo real, así que una respuesta típica de 10–15 s tarda ~1–1.4 s. Bajar de 1.5 s con 30 s de audio exigiría mover Whisper a la GPU (decisión de stack: la GPU es solo del LLM) o usar `base` (peor precisión en términos técnicos). Se deja como está.

**Compatibilidad.** `faster-whisper` 1.2.1 llama a `av.open(..., metadata_errors=...)`, que PyAV 19 eliminó. Se fijó `av>=11,<16` en `backend/pyproject.toml`.
