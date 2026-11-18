# Progreso del MVP

Última actualización: 2026-11-18. Rama: `mvp`.

## Resumen

| Fase | Estado | Commit |
|---|---|---|
| 0. Reconocimiento y entorno | Terminada | `7f67877` (kit inicial) |
| 1. Contrato y plan | Terminada y aprobada por el usuario | `56b7187` |
| 2. Construcción en paralelo (3 agentes) | Terminada | ver `git log` |
| 3. Integración y e2e en modo simulado | Terminada | ver `git log` |
| 4. Prueba real con GPU | `make smoke` hecho; falta la prueba del micrófono con el usuario | ver `git log` |
| 5. Revisión independiente | Terminada (altos corregidos) | ver `git log` |
| 6. Documentación y demo | Terminada | ver `git log` |

## Fase 0. Reconocimiento y entorno

- La carpeta no era un repo de git. Hice `git init` (rama `main`), un commit con el kit inicial y la rama `mvp`.
- Agregué un `.gitignore` que excluye `.env`, `.venv`, `node_modules`, `frontend/dist`, `backend/voces`, PDFs y audio (salvo los `.wav` de `backend/tests/fixtures/`).
- Leí `CLAUDE.md`, `docs/00`, `docs/01`, `docs/02`, `DESIGN.md`, los 4 agentes de `.claude/agents/` y el prototipo `referencia/simulador-voz/`.
- Un subagente Explore revisó las 13 capturas y el HTML de Stitch. Con su informe escribí `docs/INVENTARIO_UI.md`, que incluye 11 decisiones mías sobre contradicciones del diseño (§5).
- Del prototipo se reutilizan `stt.py`, `tts.py` (`TTSProvider` con Piper y uno compatible con OpenAI), `llm.py`, `pop_sentences`, `clean_for_tts`, el streaming por oraciones y el candado de inferencia. Cambian el protocolo del WebSocket, las marcas de tiempo por palabra y las latencias por turno.
- El revisor automático de seguridad señaló que el WebSocket del prototipo no revisa `Origin`. El backend nuevo lo exige en el contrato: lista permitida y cierre 1008.

### Entorno

| Pieza | Estado |
|---|---|
| Python | 3.14 en el sistema; 3.12.16 disponible en `uv` (el backend usa 3.12) |
| uv | 0.13.6 |
| Node / npm | 22.22.2 / 10.9.7 |
| GPU | RTX 4060 Laptop, 8 GB |
| Ollama | 0.21.2, sin servicio de systemd. El usuario lo levantó a mano con `OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve` |
| Modelos de Ollama | qwen2.5, qwen2.5-coder, deepseek-r1, llama3.1, mistral-nemo |
| Whisper en caché | `base` y `large-v3` (falta `small`) |
| Piper | No instalado como binario; va por `piper-tts` en el venv |
| Playwright | No instalado |

Descargas autorizadas por el usuario: voz de Piper `es_MX-claude-high` (~100 MB), Whisper `small` (~460 MB) y Chromium de Playwright (~150 MB).

## Fase 1. Contrato y plan

Archivos creados:

- `backend/app/modelos.py`: todos los modelos Pydantic (hechos, salidas del LLM, REST, resultados y mensajes WS).
- `docs/CONTRATO_API.md`: rutas, errores, protocolo WS y API pública del sistema experto. Donde difiere de la arquitectura, manda el contrato.
- `backend/app/main.py`: esqueleto de FastAPI con datos fijos. Probado: las rutas responden 200/201.
- `backend/app/api/esquemas.py`: agrega los modelos WS y NDJSON a `/openapi.json`.
- `frontend/src/lib/api-types.ts`: tipos generados con `openapi-typescript@7.4.4`.
- `backend/app/se/conocimiento/competencias.yaml`: esquema con 3 competencias completas (`pytest`, `fastapi`, `docker`) y la rúbrica especial `proyecto`.
- `backend/pyproject.toml`, `uv.lock` y `.python-version` (3.12). Dependencias instaladas y verificadas.
- `docs/adr/0001-sistema-experto-hibrido.md`, `docs/adr/0002-modelo-llm.md` y `docs/PLAN_PRUEBAS.md`.
- `docs/INVENTARIO_UI.md`.

Un subagente Plan revisó el contrato y encontró 31 puntos; apliqué 30. Los principales:

- **WebSocket:**
  - `seq` y `con_audio` para emparejar cada oración con su WAV.
  - `start` acepta `nueva` y `reanudar`.
  - Estado `interrumpida` al desconectarse, sin bloqueo fantasma.
  - `sigue_fin_turno` en los errores, para no desincronizar al cliente.
  - Reglas para adelantarse mientras habla el reclutador.
  - `WsSesion` con candidato, puesto y empresa.
  - `duracion_s` en la transcripción.
- **REST:**
  - `GET /api/sesiones/{id}` con `EstadoSesion`.
  - 409 `entrevista_activa`.
  - Invalidación del plan al cambiar el CV o la vacante.
  - Caché por sha256 de la vacante.
  - `EvaluacionError` en el NDJSON.
  - `CandidatoResumen.vacante`, recalculada sin LLM.
- **Resultados:**
  - Conteo de cada muletilla.
  - `ritmo_nota` y `muletillas_nivel`.
  - Número de respuestas por voz y por texto.
  - `evaluacion_origen` y `resumen_origen`.
  - `repregunta`.
- **Seguridad y privacidad:**
  - El CV se lee de `request.stream()` porque `UploadFile` escribe a disco a partir de 1 MB.
  - `TrustedHostMiddleware`.
  - Handler de 422 con formato `ErrorApi`.
  - `repr=False` en los textos personales.
  - `MAX_AUDIO_S=120`.
  - STT y TTS en hilos.
- **VRAM y latencia:**
  - Extracción limitada a 30 habilidades con citas de 160 caracteres.
  - `num_predict` fijo en la extracción.
  - Variables de Ollama.
- Punto no aplicado: evaluar en segundo plano durante la entrevista. Es P2.

## Fase 2. Construcción en paralelo (en curso)

Lancé 3 subagentes en segundo plano. Trabajan en carpetas disjuntas y no hacen commits; los hace el agente principal.

| Agente | Carpetas | Entrega esperada |
|---|---|---|
| `sistema-experto` | `backend/app/se/**`, `backend/tests/se/**` | Al menos 35 competencias, normalizador, evidencia, motor con R01–R10, difuso, explicación, planificador, evaluación, habla, `cv_ejemplo.txt` y `vacante_ejemplo.txt`, y pytest |
| `api-voz` | `backend/app/{main,config,sesiones}.py`, `api/`, `documentos/`, `ia/`, `voz/`, `tests/api/`, `scripts/`, `Makefile`, `.env.example` | REST y WS según el contrato, modo simulado, voz del prototipo, CV de ejemplo en PDF, `respuesta.wav` y targets de make |
| `frontend-astro` | `frontend/**`, `e2e/**` | Las 4 pantallas con todos sus estados, cliente tipado, WebSocket y micrófono, accesibilidad, Playwright y capturas |

### Estado al 2026-11-18

La sesión anterior se cortó con los tres agentes a medias (último archivo, 22:12). Lo que quedó:

- **Sistema experto:** código completo en `backend/app/se/` (52 competencias, R01–R10, motor, difuso, explicación, planificador, evaluación y habla). La API ya usa el SE real (`app/ia/se_puente.py`), no el stub. Faltaban las pruebas `backend/tests/se/`.
- **API y voz:** completa. `pytest` 33/33 tras corregir `test_ws.py`: suponía el stub y, con el SE real, la respuesta de ejemplo (que habla de FastAPI) dispara repregunta en la pregunta 1 de Python. Es el comportamiento correcto; se ajustó la prueba.
- **Frontend:** las 4 pantallas y sus scripts; `astro check` con 0 errores. Faltaba `e2e/`.

Relancé `sistema-experto` (solo `tests/se/`) y `frontend-astro` (solo `e2e/` y correcciones de frontend que salgan del e2e).

### e2e (2026-11-18)

`e2e/` con Playwright 1.65.1, proyectos `escritorio` (1440) y `movil` (390). `make e2e`: 5 pasan, 1 omitida a propósito. Cubre el flujo completo (ejemplo → diagnóstico con traza → 2 respuestas por voz falsa y 1 por texto → terminar → resultados), micrófono bloqueado con "Reintentar permiso" y sin scroll horizontal a 390 px. 26 capturas en `e2e/capturas/`.

Corregido en `resultados.ts`: las preguntas sin responder mostraban "Insuficiente"; ahora "Sin respuesta".

Pendientes para la Fase 3:
- Backend mock: `FakeSTT` calcula la duración por número de palabras (1.8 s de grabación aparecen como 31.8 s).
- `/diagnostico` redirige a `/diagnostico/`.
- En mock, un área puede salir 100 % "Sólido" con una sola respuesta.
- Diseño: el panel de transcripción no llena la columna a 1440; el botón del micrófono bloqueado es gris (diseño: azul); en móvil la bandeja del micrófono tapa el final de la tarjeta al grabar.

### Variación del porcentaje (comprobado)

Mismo CV de prueba contra 5 vacantes: backend 91 % y 89 %, frontend 63 %, Java 23 %, redes 25 %. Límites: vacantes con menos de 300 caracteres o 3 requisitos se rechazan; en mock solo se reconocen las 52 competencias del YAML (sin datos ni móvil).

## Fase 3. Integración, catálogo de TI y fidelidad visual (2026-11-18)

- **Catálogo:** 108 competencias y 16 áreas (datos e IA, móvil, frontend, C/C++/Rust, nube y DevOps, Oracle/SQL Server, QA, ciberseguridad, soporte, SAP, IoT, Unity, microservicios). El normalizador descarta coincidencias cortas dentro de otra más larga ("React Native" no cuenta como React; "SQL Server" sí implica SQL).
- **No catalogados:** en modo heurístico, las viñetas bajo "Requisitos"/"Deseable" que no están en el catálogo se vuelven requisitos libres (máx. 10) y R05 los evalúa con cita literal. Riesgo: depende de mayúsculas.
- **Porcentajes con el CV de ejemplo:** par de ejemplo 74 %, datos 30 %, móvil 35 %, soporte 40 %, ciberseguridad 29 %.
- **Agregación:** un área al 100 % con una respuesta es correcta (§3.8: promedio de sus preguntas).
- **STT simulado:** `duracion_s` es la duración real del audio (PyAV en memoria); audio ilegible → `stt_fallo`.
- **Frontend:** transcripción llena la columna; micrófono bloqueado azul con `aria-disabled`; bandeja móvil medida con `ResizeObserver`; enlaces con barra final (sin 307); ajustes móviles en Analizar, Diagnóstico y pie.
- **Pruebas:** `pytest` 121/121, `astro check` 0 errores, `make e2e` 5 pasan + 1 omitida.

## Fase 4. Prueba real con GPU (2026-11-18)

`make smoke` con `qwen2.5:7b`: 100 % en GPU, JSON válido 3/3, porcentaje 70/70/70, primera oración del LLM 1.30 s, TTS 0.20 s, STT 2.75 s para 29.3 s de audio. Detalle y análisis de las dos metas no cumplidas en `docs/metricas.md`. Se fijó `av<16` por incompatibilidad de PyAV 19 con faster-whisper. Prueba con el usuario (`make run`):
- Error inicial: corrió solo `npm run dev` (sin backend). El frontend ahora dice "No hay conexión con el servidor local" en vez de "error inesperado".
- Micrófono: el "Digital Microphone" interno (predeterminado en Fedora) entrega señal plana; se resolvió del lado del sistema cambiando de entrada. No era bug de la app.
- Voz: Piper sonaba robótico. Ahora el TTS por defecto es Kokoro-82M (`kokoro-onnx`, CPU, voz `em_alex`); ~0.6–1.4 s por oración. Piper queda de respaldo con `TTS_PROVIDER=piper`.
- Micrófono y flujo funcionando.

## Fase 5. Revisión independiente (2026-11-18)

Agente `revisor` con contexto limpio. Sin críticos. Corregidos y con prueba:
- **A1:** un PDF de 500 KB podía inflarse a cientos de MB y agotar la RAM. `documentos._sin_bomba` descomprime con tope de 5 MB por página antes de extraer texto.
- **A2:** en modo real, faster-whisper decodificaba todo el audio antes de revisar la duración (6.5 GB de RAM con un webm de 5 MB y 2 h). Ahora se mide antes con PyAV, hasta el tope.
- **M3:** las excepciones no capturadas imprimían su mensaje en el log de uvicorn. Un filtro deja solo el tipo.
- **B8:** `TTS_PROVIDER` por defecto ahora es `kokoro`; `scripts/e2e.sh` exporta `PORT` y falla si el puerto está ocupado.

Verificado bien por el revisor: subidas, ausencia de escrituras a disco y de datos en logs, XSS (cero `innerHTML`), CORS, `Origin` del WS, `TrustedHost`, candado de GPU, honestidad del texto, explicabilidad y contraste AA. El resto (3 medios, 8 bajos) está en `docs/pendientes.md`.

## Fase 5b y Fase 6 (2026-11-18)

- Medios de la revisión corregidos con prueba: M1 (requisitos del LLM con cita literal en la vacante; con el LLM real se aceptan los 5 de la vacante de ejemplo), M2 (conceptos del LLM solo si la respuesta los menciona), M4 (atajos que no secuestran controles y se pueden desactivar). B5: texto de privacidad corregido.
- Documentación: `README.md`, `docs/MAPEO_TEMARIO.md`, `docs/GUION_DEMO.md`, `docs/CHECKLIST_DEMO.md`; `docs/metricas.md` ya existía (Fase 4).
- Pruebas: `make test` 126/126, `astro check` 0 errores, `make e2e` 5 pasan + 1 omitida.

## Siguientes pasos

1. Al terminar los agentes:
   - Integrar su trabajo y sustituir los stubs del sistema experto si los hubo.
   - Resolver los campos que falten en el contrato.
   - Regenerar `api-types.ts`.
   - Correr `make test` y hacer el commit de la Fase 2.
2. Fase 3: `make e2e` en modo simulado y comparar las capturas a 1440 y 390 px con el diseño.
3. Fase 4: `make smoke` contra la GPU (Ollama ya está levantado) y la prueba del micrófono con el usuario en `http://localhost:8000`.
4. Fase 5: agente `revisor` con contexto limpio.
5. Fase 6: README, `MAPEO_TEMARIO.md`, `metricas.md`, `GUION_DEMO.md` y `CHECKLIST_DEMO.md`.

## Pendientes y riesgos conocidos

- La extracción con LLM en una vacante larga puede acercarse al timeout de 90 s. Está acotada con `num_predict`; se medirá en la Fase 4.
- Evaluar 8 preguntas tarda unos 2 minutos (8 × 10–15 s). Se muestra con progreso NDJSON.
- Whisper puede omitir muletillas; la limitación queda documentada en §3.9 de la arquitectura.

### Pruebas del sistema experto (2026-11-18)

`backend/tests/se/` con 52 pruebas (R01–R10, porcentaje, determinismo, base de conocimientos, evidencia, MYCIN, difuso, planificador, repregunta y habla). `pytest`: 85/85. El CV y la vacante de ejemplo dan **74 %, Alta, Apta** en 3 corridas (valor fijado en la prueba).

Bug corregido en R09: los consejos salían en el orden de la vacante y no por prioridad. La clave ahora es `f"{k:02d}-{r.id}"`.

El código difiere de las tablas de `docs/01_ARQUITECTURA_SE.md` §3.5 en tres decisiones (documentadas en `reglas.py`; preparar la explicación para la defensa):

1. R04: una carrera "cercana" se queda en 0.6 aunque la vacante acepte pasantes (la tabla dice 1.0).
2. R10: Alta con 1 obligatorio faltante da "Apta" (la tabla solo define Alta con 0).
3. "Cubierto": R04 y R05 también cuentan como evidencia directa, no solo R01.
