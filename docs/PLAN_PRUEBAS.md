# Plan de pruebas

| Nivel | Dónde | Qué fija | Cuándo corre |
|---|---|---|---|
| Unitarias del SE | `backend/tests/se/` | YAML válido y roto; normalizador (acentos, `c#`, `node.js`, alias estrictos); evidencia (cita inventada rechazada); R01–R10 una por una; MYCIN; porcentaje fijo del CV y vacante de ejemplo; bordes difusos 35/50/65/80; orden del planificador; repregunta; fórmulas de evaluación; métricas de habla | `make test` |
| API | `backend/tests/api/` (`TestClient`, `AI_MODE=mock`) | Flujo REST completo; WS (start, audio, texto, repregunta, end, Origin inválido); NDJSON de evaluación; subidas inválidas (TXT como PDF, 6 MB, PDF sin texto, cifrado); sesión caducada; Ollama caído ⇒ 503 | `make test` |
| Tipos frontend | `frontend/` | `astro check` sin errores | `make test` |
| E2E | `e2e/` (Playwright, Chromium, micrófono falso con `respuesta.wav`) | Ejemplo → diagnóstico → 2 respuestas por voz + 1 por texto → terminar → resultados; sin errores de consola; capturas 1440 y 390 px | `make e2e` |
| Humo real | `scripts/smoke_real.py` | Modelo 100 % en GPU; extracción real con JSON válido; latencias STT/LLM/TTS ⇒ `docs/metricas.md` | `make smoke` (manual) |
| Determinismo | `tests/api` + smoke | Mismo CV + vacante ⇒ mismo porcentaje en 3 corridas | `make test` (mock) y `make smoke` (real) |
| Privacidad | revisor (Fase 5) | `grep` en logs tras una corrida: sin texto del CV, vacante ni transcripción; nada a disco | Fase 5 |
