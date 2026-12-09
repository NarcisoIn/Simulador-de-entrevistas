# Progreso del MVP

Última actualización: 2026-11-25. Rama: `mvp`.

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

## Prueba con CV y vacante reales (2026-11-25)

Antes de la revisión del profesor se probó el sistema completo en modo real (Ollama `qwen2.5:7b` en GPU, Whisper, Kokoro y el sistema experto) con un CV real de un integrante y una vacante pública de SOC (Deloitte, Cyber Monitoring SOC Threat Specialist). Un cliente de prueba manejó el flujo por HTTP y WebSocket y respondió por voz. Se hicieron varias corridas contestando "Sí" a todo y una con respuestas de unas 30 palabras.

### Problemas encontrados y corrección

| Problema | Causa | Corrección |
|---|---|---|
| Con "Sí" la entrevista entraba en bucle: la misma pregunta reformulada una y otra vez | El LLM no seguía el plan y además tenía la regla "si no tiene sentido, pide que repita" | Respuesta vacía (3 palabras o menos): se reformula una vez desde otro ángulo; al segundo "sí" se cierra el tema ("Entiendo, lo dejamos aquí y seguimos con la siguiente pregunta"). Con 4 vacías seguidas (`MAX_VACIAS_SEGUIDAS` en `ws.py`) ya no se reformula. A cada turno se le pasa al LLM la pregunta del plan de forma literal |
| El saludo inventaba nombre ("Carlos") y duración ("la próxima hora") | Texto libre del LLM | Saludo fijo `prompts.saludo()` |
| Extracción del CV: 106 s y JSON inválido dos veces (perfil parcial) | El LLM copiaba la línea completa como "cita" de 28 habilidades y se acababa `num_predict` | Citas de 1 a 6 palabras, máximo 15 habilidades y descripciones de una oración: 26 s y JSON válido |
| Extracción de la vacante: 47 s | `texto_original` con párrafos completos | Fragmento de hasta 12 palabras: 39 s |
| Whisper transcribía "Sí" como "SIEM" | El prompt de términos domina en audios de medio segundo | Sin prompt de términos en audios de menos de 2 s (`stt.py`) |
| Comunicación 52 contestando "Sí" a todo | Ritmo y muletillas puntuaban sin habla que medir | Solo cuentan si las respuestas tienen en promedio 20 palabras o más |
| Compatibilidad 41 %: 8 de 17 requisitos eran habilidades blandas, que siempre salen no cumplidas | No se pueden comprobar en un CV | Lista `habilidades_blandas` en la base de conocimientos: no cuentan y se avisa cuáles en la pantalla Analizar. Resultado: 77 % |
| La vacante no reconocía MISP, SOAR, CSIRT, Caldera, protección perimetral ni Wireshark | Faltaban alias | Alias nuevos en `siem`, `pentesting`, `firewalls` y `tcp_ip` |
| El CV no tenía proyectos detectados | "PROYECTOS TÉCNICOS" no era encabezado conocido y el PDF pierde las viñetas | Encabezados nuevos y `_parece_titulo()` en `perfil.py` |

Pruebas: `make test` 137/137 y `astro check` 0 errores. Tests nuevos para respuesta vacía, reformulación, muchos "sí", habilidades blandas, proyectos sin viñetas, vacante SOC y comunicación sin habla.

### Pendiente

- **Commit:** los cambios están en la copia de trabajo de `main`, sin commit; falta pasarlos a `mvp`.
- **Micrófono:** prueba con voz real en el navegador. La entrada Mic1 de la laptop da señal plana; usar otro micrófono.
- **R06 y R07:** el diagnóstico da 77 % "Alta" para una vacante que pide 3 años liderando un SOC, porque los proyectos cuentan como experiencia parcial. Decidir si se endurece cuando la vacante pide años específicos.
- **Segunda pregunta:** de vez en cuando el LLM agrega otra pregunta antes de la del plan (1 de 8 turnos en una corrida).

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

### Correcciones de extracción y catálogo ampliado (2026-11-26)

Origen: un análisis real con el CV del usuario y una vacante de Head of Engineering.

- **Habilidades inventadas.** El alias `cms` hacía que "prescindiendo de CMS" contara como WordPress. Se quitaron los alias genéricos que nombraban a otra cosa (Tableau ya no cuenta como Power BI, una VPN no cuenta como firewall, "pruebas unitarias" no cuenta como pytest, etc.). Además, la coincidencia difusa ya no acepta palabras que contienen al alias o están contenidas en él ("acentos" ≠ CentOS, "elemento" ≠ Elementor, "Studio" ≠ RStudio) y exige alias de 7 letras o más.
- **Vacante lenta (más de 2 min).** La salida del LLM pasaba de `num_predict` y el JSON quedaba truncado; el reintento se truncaba igual. Ahora se conservan los requisitos completos (`_cerrar_truncado`). Vacante de 4 000 caracteres: unos 55 s en un intento.
- **Obligatorio marcado como deseable.** Al fusionar, gana obligatorio; la sección de requisitos o deseables manda sobre la introducción del puesto; solo es "formación" lo que nombra licenciatura, ingeniería o carrera.
- **Habilidades descartadas fuera del catálogo** (Kali Linux, SSH): si la cita del LLM no es literal, vale el término escrito tal cual en el CV.
- **Catálogo:** de 108 a 162 competencias y nueva área "Arquitectura y gestión". Entre otras: DevSecOps, VPN, Zero Trust, respaldos y recuperación, SRE, IaC, serverless, desarrollo asistido por IA, web scraping, SIG, NoSQL, data warehouse, BI, NLP, visión por computadora, MLOps, protección de datos, criptografía, forense, Microsoft 365, Windows, arquitectura de software, gestión de proyectos, RPA, low-code, n8n/Zapier, Salesforce, Ruby/Rails, R, Scala, COBOL, NestJS, Svelte, Unreal, Godot, ROS y JUnit.
- **Cambio de cifra:** el par de ejemplo pasa de 74 % "Alta, Apta" a **67 % "Moderada, Apta con brechas"**: la vacante de ejemplo pide pruebas unitarias y pytest, y el CV de ejemplo no menciona ninguna de las dos.
- `make test`: 145 pruebas. `make e2e`: 5 pasan, 1 omitida.

### Correcciones de la entrevista a partir de un reporte real (2026-11-26)

Reporte revisado: vacante Desarrollador de Software Jr, 8 preguntas, 14/100.

- **El entrevistador cambiaba de tema** (preguntó por "IA agéntica" cuando el plan decía C#, y por Docker Compose cuando decía Python) y luego se calificaba contra la rúbrica del plan. Ahora, en preguntas nuevas, el LLM solo escribe una oración de reacción y el sistema dice la pregunta del plan textual (`ws.py`, `sin_pregunta`). Las repreguntas siguen siendo del LLM, limitadas a la competencia.
- **Pregunta repetida** (async/await salió dos veces): el plan nunca repite una semilla; completa con habilidades del CV y, si no alcanza, queda más corto. Las semillas de entrevistas anteriores solo se evitan si hay alternativa.
- **Calificación injusta:** cada pregunta se califica con los conceptos que toca su semilla (`conceptos_de_pregunta`), no con los 5 de la competencia. Cualquier concepto correcto de la misma competencia también suma, con tope de 100 %. La respuesta de requirements.txt y entorno virtual pasa de "Insuficiente" a 75, "Sólida".
- **Títulos** desde el plan, no del LLM (salía "decisiones técnicas y 轧"); se limpian caracteres CJK del texto del evaluador.
- **Evaluador:** no inventa resultados del candidato, el código debe ser ejecutable (adiós `cat requirements.txt | xargs pip install`) y no reclama temas que la pregunta no pidió.
- **Rúbrica del proyecto** con alias del habla real ("lo que resolvía", "desarrollé", "para evitar", "aprendí").
- `make test`: 155 pruebas. `make e2e`: 5 pasan, 1 omitida.

### Instalación en otras máquinas: teléfono, Windows y equipos sin GPU (2026-11-26)

Origen: probar la app desde un teléfono en la misma red e instalarla en las laptops de dos compañeros (una con Windows y GPU, otra AMD sin tarjeta gráfica).

- **`make lan`** (commit `d7c66ca`): sirve la app en `https://<IP-local>:8000` con un certificado autofirmado (en `~/.local/share/simulador-certs/`, fuera del repo). El micrófono del navegador solo funciona en HTTPS o en `localhost`, y el backend solo aceptaba `localhost` en `ALLOWED_HOSTS` y en el origen del WebSocket. La IP se detecta sola; no hace falta editar `.env`. Probado por IP en el puerto 8443: 200.
- **Windows sin WSL** (commits `d7c66ca`, `1077fd6`, `8bea778`): `setup.cmd` y `dev.cmd` en la raíz llaman a `scripts/setup.ps1` y `scripts/dev.ps1` con `-ExecutionPolicy Bypass`, así que funcionan con doble clic. `.gitattributes` fija CRLF para `.cmd` y `.ps1`. Fallos encontrados y corregidos:
  - PowerShell bloqueaba los `.ps1` por la política de ejecución.
  - `npm.ps1` lanzaba `IndexOutOfRangeException` al llamarse desde una función; ahora los scripts usan `npm.cmd`.
  - `dev.ps1` podía lanzar error al cerrarse en PowerShell 5.1 (stderr de `taskkill`).
- **`npm install` limpio fallaba con ERESOLVE** (commit `c94868d`): `openapi-typescript` 7 exige TypeScript 5 y el proyecto usa TypeScript 6. Se quitó de `devDependencies`; `npm run tipos` lo baja con `npx` cuando hace falta. Verificado con instalación limpia, con y sin `package-lock.json`, y `make test` en verde.
- **El backend se reiniciaba en bucle en Windows** (commit `957f62e`): `--reload` vigilaba todo `backend/`, incluido `.venv`, y el antivirus tocaba esos archivos; cada reinicio recargaba Whisper y Kokoro. Ahora `dev.ps1` y `dev.sh` usan `--reload-dir app`. `dev.ps1` avisa que la página está en `:4321` (el 8000 es solo la API, y daba 404 en `/`).
- **Equipo sin GPU:** `qwen2.5:7b` en CPU va a unos 3–8 tokens/s y se agotan los tiempos de espera (extracción: 90 s). Perfil recomendado en `.env`: `qwen2.5:3b`, `OLLAMA_NUM_CTX=4096`, Whisper `base`, Piper y tiempos de espera de 300/120/240 s. El compañero sin GPU ya lo resolvió.
- **README** (commits `4bd8762`, `e47dead`): pasos de instalación separados para Linux y Windows (clonar desde la carpeta del usuario, no desde `System32`), sección "Equipo sin tarjeta gráfica" y problemas frecuentes: el 404 en `:8000` en modo desarrollo, `/api/salud` para ver la configuración activa, `.env` que no se lee en Windows (`.env.txt`, UTF-16, variables del sistema), `ollama ps` para confirmar la GPU y el aviso de `HF_TOKEN`.
- **Pendiente:** los scripts de Windows no se probaron en esta máquina; los confirmó el compañero (setup completo y arranque). Falta confirmar con `ollama ps` que en su laptop el modelo cargue al 100 % en GPU (la primera carga tardó 1 min 40 s).
