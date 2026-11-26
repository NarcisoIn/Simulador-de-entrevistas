# Simulador de Entrevistas Técnicas

Aplicación web **local** para estudiantes por egresar que se preparan para su primera entrevista de TI. Subes tu CV, pegas una vacante y el sistema:

1. **Analiza** el CV y la vacante: habilidades, proyectos, formación y requisitos obligatorios y deseables.
2. **Diagnostica** la compatibilidad con un motor de reglas y explica paso a paso cómo llegó al resultado.
3. **Entrevista** por voz: un reclutador técnico hace preguntas planeadas según tus fortalezas y brechas.
4. **Evalúa** cada respuesta, mide cómo hablaste y te da un plan para cerrar las brechas.

Todo corre en tu máquina. El CV y el audio se procesan en memoria y nunca se escriben a disco ni a logs. Se borran con «Borrar mis datos ahora» o tras 2 horas sin actividad. Nada se envía a servicios externos.

> Proyecto integrador de **Inteligencia Artificial** (TecNM, Ingeniería en Sistemas Computacionales, SCC-1012). La relación de cada componente con el temario está en [`docs/MAPEO_TEMARIO.md`](docs/MAPEO_TEMARIO.md).

![Diagnóstico de compatibilidad](e2e/capturas/03-diagnostico-1440.png)

## Contenido

- [Por qué un sistema experto híbrido](#por-qué-un-sistema-experto-híbrido)
- [Flujo de la aplicación](#flujo-de-la-aplicación)
- [Arquitectura](#arquitectura)
- [El sistema experto](#el-sistema-experto)
- [Modelos de IA](#modelos-de-ia)
- [Privacidad y seguridad](#privacidad-y-seguridad)
- [Requisitos](#requisitos)
- [Instalación y uso](#instalación-y-uso)
- [Configuración](#configuración)
- [Pruebas](#pruebas)
- [Métricas medidas](#métricas-medidas)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Documentación](#documentación)
- [Estado del proyecto](#estado-del-proyecto)
- [Solución de problemas](#solución-de-problemas)
- [Limitaciones conocidas](#limitaciones-conocidas)
- [Licencia](#licencia)

## Por qué un sistema experto híbrido

Si un LLM decide el porcentaje de compatibilidad, el resultado no es reproducible ni explicable, y un modelo local de 7B inventa habilidades que el CV no tiene. Por eso el trabajo se divide así:

| Pieza | Qué hace | Qué **no** hace |
|---|---|---|
| **Sistema experto** (Python puro, determinista) | Calcula el porcentaje, los niveles, el dictamen, el plan de preguntas y la calificación final por competencia. Explica cada conclusión. | No interpreta texto libre. |
| **LLM local** (`qwen2.5:7b` en Ollama) | Procesamiento de lenguaje natural: extrae hechos del CV y la vacante en JSON validado, conversa como reclutador y califica respuestas contra una rúbrica cerrada. | No decide números ni niveles. |

Consecuencias:

- **Mismo CV + misma vacante = mismo porcentaje.** Verificado con 3 corridas del LLM real: 70, 70, 70.
- **Cada conclusión trae su regla, sus hechos, su factor de certeza y la cita del CV** que la respalda.
- **Antialucinación:** toda cita que devuelve el LLM se busca en el texto original (`rapidfuzz`, similitud ≥ 90). Si no aparece, el hecho se descarta.

La decisión está documentada en [`docs/adr/0001-sistema-experto-hibrido.md`](docs/adr/0001-sistema-experto-hibrido.md).

## Flujo de la aplicación

| Paso | Pantalla | Qué pasa |
|---|---|---|
| 1 | **Analizar** | Subes el CV (PDF o TXT, máx. 5 MB y 10 páginas) y pegas la vacante. Se muestran los criterios detectados y una vista previa de cumplimiento. Hay un botón «Usar ejemplo» para probar sin datos propios. |
| 2 | **Diagnóstico** | Porcentaje, nivel (Baja, Moderada, Alta), dictamen (Apta, Apta con brechas, Con brechas críticas), requisitos cumplidos y faltantes con su evidencia, consejos y la sección «Cómo se calculó» con la traza de reglas disparadas. |
| 3 | **Entrevista** | Conversación por voz con *push-to-talk* (botón o barra espaciadora). El reclutador hace preguntas, repregunta cuando la respuesta es vaga y muestra la transcripción. Siempre se puede responder por escrito. |
| 4 | **Resultados** | Calificación por competencia (Sólido, En desarrollo, Por reforzar), métricas de habla (palabras por minuto, muletillas, pausas) y plan de mejora. |

| Analizar | Entrevista | Resultados |
|---|---|---|
| ![Analizar](e2e/capturas/02-analizar-con-ejemplo-1440.png) | ![Entrevista](e2e/capturas/07-entrevista-grabando-1440.png) | ![Resultados](e2e/capturas/12-resultados-1440.png) |

La interfaz es responsiva. Vista móvil (390 px):

| Analizar | Diagnóstico | Entrevista |
|---|---|---|
| ![Analizar móvil](e2e/capturas/02-analizar-con-ejemplo-390.png) | ![Diagnóstico móvil](e2e/capturas/03-diagnostico-390.png) | ![Entrevista móvil](e2e/capturas/06-entrevista-reclutador-390.png) |

> Las capturas se generan con `make e2e` en modo simulado (`AI_MODE=mock`), por eso muestran la franja «Modo simulado». El diseño de referencia está en [`docs/design/`](docs/design/).

## Arquitectura

```
┌─────────────────────── Navegador (Astro, estático) ───────────────────────┐
│ Analizar → Diagnóstico → Entrevista (micrófono push-to-talk) → Resultados │
└──────────────┬──────────────────────────────────────┬────────────────────┘
          REST /api                              WebSocket /ws
┌──────────────┴──────────────────────────────────────┴────────────────────┐
│ FastAPI (backend/app)                                                     │
│  documentos/  PDF/TXT → texto (PyMuPDF, en memoria, con tope anti-bomba)  │
│  ia/          Ollama qwen2.5:7b: extracción JSON, diálogo, evaluación     │
│  se/          SISTEMA EXPERTO (Python puro, determinista)                 │
│               base de conocimientos YAML (108 competencias, red semántica)│
│               motor R01–R10 con encadenamiento hacia adelante + MYCIN     │
│               lógica difusa, explicación, planificador, evaluación        │
│  voz/         faster-whisper small (STT, CPU) · Kokoro / Piper (TTS, CPU) │
│  sesiones.py  memoria con TTL de 2 h, sin base de datos                   │
└───────────────────────────────────────────────────────────────────────────┘
             GPU: solo el LLM (Ollama). Whisper y TTS en CPU.
```

### Stack

| Pieza | Herramienta |
|---|---|
| Frontend | Astro (salida estática) + TypeScript en el cliente |
| Backend | Python 3.12, FastAPI y Uvicorn; dependencias con `uv` |
| LLM | Ollama local, `qwen2.5:7b` (configurable) |
| Voz a texto | faster-whisper `small`, CPU, int8 |
| Texto a voz | Kokoro-82M (ONNX, CPU) por defecto; Piper `es_MX-claude-high` de respaldo |
| Persistencia | Ninguna: sesiones en memoria con caducidad |
| Pruebas | pytest, `astro check`, Playwright |

### Comunicación

- **REST (`/api`)**: subir CV, enviar vacante, pedir diagnóstico, obtener resultados y borrar la sesión. La evaluación final se envía como progreso NDJSON para que la interfaz muestre el avance.
- **WebSocket (`/ws`)**: la entrevista. El cliente envía audio o texto; el servidor responde con la transcripción, el texto del reclutador oración por oración y el audio sintetizado de cada oración, para que la voz empiece antes de que el LLM termine.
- Contrato completo en [`docs/CONTRATO_API.md`](docs/CONTRATO_API.md). Los tipos TypeScript del frontend se generan desde los modelos Pydantic.

### Cómo cabe en 8 GB de VRAM

- La GPU es solo del LLM (~5.2 GB con `num_ctx=8192`). Whisper y TTS corren en CPU.
- Un solo `asyncio.Lock` global: una inferencia a la vez.
- El modelo se precalienta al arrancar y se queda cargado 30 minutos (`keep_alive`).

## El sistema experto

Vive en [`backend/app/se/`](backend/app/se/). Es un sistema de producción clásico escrito desde cero (sin `experta`, que no funciona en Python ≥ 3.10), para que cada pieza sea defendible.

| Componente | Archivo | Tema del temario |
|---|---|---|
| Base de conocimientos: 108 competencias de TI con relaciones `implica` y `relacionadas` (red semántica), editable en YAML y validada con Pydantic | `conocimiento/competencias.yaml`, `base_conocimiento.py` | 3.1, 3.3, 4.4 |
| Memoria de trabajo (hechos) | `hechos.py` | 4.3 |
| Motor de inferencia: encadenamiento hacia adelante, agenda por prioridad, refracción y punto fijo | `motor.py` | 4.3 |
| Reglas de producción R01–R10 | `reglas.py` | 4.1, 4.2 |
| Factores de certeza (MYCIN) | `motor.py` (`combinar_fc`) | 3.5 |
| Etiquetas difusas trapezoidales | `difuso.py` | 3.5.4, 5.4 |
| Módulo de explicación | `explicacion.py` | 5.6 |
| Verificación de evidencia (antialucinación) | `evidencia.py` | 5.5, 5.6 |
| Normalización por alias y coincidencia difusa | `normalizador.py` | 5.5 |
| Planificador de la entrevista (heurística con restricciones) | `planificador.py` | 1.5, 2.4 |
| Evaluación y agregación por competencia | `evaluacion.py` | 5.6 |
| Métricas de habla | `habla.py` | 5.5 |

### Las 10 reglas

| Regla | Nombre | Prioridad | Qué concluye |
|---|---|---|---|
| R01 | Evidencia directa | 100 | El CV menciona la competencia con una cita verificada |
| R02 | Implicación semántica | 90 | Una competencia del CV implica la requerida (FastAPI → Python) |
| R03 | Competencia transferible | 60 | Una competencia relacionada aporta evidencia parcial |
| R04 | Formación afín | 90 | La carrera cumple el requisito de formación |
| R05 | Requisito no catalogado | 80 | Busca en el CV un término que no está en la ontología |
| R06 | Experiencia por proyectos | 70 | Los proyectos del CV cuentan como experiencia |
| R07 | Combinación de evidencias | 50 | Combina los FC de varias reglas: FC = FC₁ + FC₂·(1 − FC₁) |
| R08 | Omisión | 40 | El requisito no tiene evidencia: brecha |
| R09 | Consejos para la entrevista | 20 | Elige los 3 consejos más prioritarios |
| R10 | Dictamen | 10 | Apta, Apta con brechas o Con brechas críticas |

Cada regla tiene su prueba en [`backend/tests/se/test_reglas.py`](backend/tests/se/test_reglas.py).

### Planificador de la entrevista

Ordena las preguntas sin repetir competencia: calentamiento con una fortaleza obligatoria, luego brechas obligatorias, después deseables, y si hay 5 preguntas o más, una pregunta final abierta sobre el proyecto más relevante del CV. El plan del diagnóstico es reproducible. Cada entrevista nueva dentro de la misma sesión vuelve a planear con un poco de azar: cambian el orden y las preguntas semilla, sin repetir las ya hechas y sin que una deseable pase delante de una obligatoria. El porcentaje del diagnóstico no cambia.

### El reclutador como agente

Percibe la respuesta (transcripción), decide si repregunta (respuesta corta o sin conceptos de la rúbrica) o avanza a la siguiente pregunta, y actúa hablando. La lógica está en [`backend/app/api/ws.py`](backend/app/api/ws.py) y `necesita_repregunta` en [`backend/app/se/evaluacion.py`](backend/app/se/evaluacion.py).

## Modelos de IA

| Uso | Modelo | Dónde corre | Por qué |
|---|---|---|---|
| Extracción, diálogo, evaluación | `qwen2.5:7b` (Q4_K_M) | GPU (Ollama) | JSON confiable con `format` (JSON Schema) y `temperature=0`; sin modo de razonamiento, así que no hay silencios. Ver [`docs/adr/0002-modelo-llm.md`](docs/adr/0002-modelo-llm.md). |
| Voz a texto | faster-whisper `small`, int8 | CPU | Buen español técnico a ~11× tiempo real en CPU. |
| Texto a voz | Kokoro-82M (`em_alex`) | CPU | Voz más natural que Piper, ~0.6–1.4 s por oración. |
| Texto a voz (respaldo) | Piper `es_MX-claude-high` | CPU | Más rápido (~0.2 s por oración), menos natural. |

Descartados: `deepseek-r1:8b` (razona antes de contestar), `mistral-nemo` (7.1 GB, no deja margen) y `qwen2.5-coder:7b` (no es apto para diálogo).

Sin GPU, `AI_MODE=mock` sustituye el LLM, Whisper y el TTS por versiones simuladas. El sistema experto sigue siendo el real y la interfaz muestra una franja de «Modo simulado».

## Privacidad y seguridad

- **Sin disco ni logs para datos personales.** El CV, la vacante y el audio viven solo en memoria. Las excepciones se registran sin su mensaje para no filtrar contenido.
- **Borrado:** botón «Borrar mis datos ahora» o caducidad a las 2 horas sin actividad.
- **Sin servicios externos.** Todo se procesa en la máquina local.
- **El CV y la vacante son datos, no instrucciones.** Van entre delimitadores en el prompt y toda salida del LLM se valida con Pydantic; las citas se verifican contra el texto original.
- **Sin XSS.** El texto del LLM o del usuario nunca va a `innerHTML`; siempre `textContent`.
- **Archivos hostiles:** límites de tamaño y páginas, tope de descompresión por página contra bombas de PDF y verificación de la duración del audio antes de decodificarlo.
- **Red:** CORS restringido, `TrustedHost`, validación del `Origin` del WebSocket.
- **Nada falso en la interfaz:** ninguna métrica, cifrado ni latencia que el sistema no tenga.

Un agente revisor independiente auditó el código contra OWASP Top 10 y OWASP LLM Top 10. Los hallazgos altos y medios están corregidos con prueba; los bajos están en [`docs/pendientes.md`](docs/pendientes.md).

## Requisitos

- Linux (probado en Fedora 44) o Windows 10/11, 16 GB de RAM.
- GPU NVIDIA con 8 GB de VRAM para el LLM (probado con RTX 4060 Laptop). Sin GPU funciona el modo simulado.
- [Ollama](https://ollama.com) con el modelo `qwen2.5:7b` (~4.7 GB).
- [`uv`](https://docs.astral.sh/uv/) (instala Python 3.12 por su cuenta).
- Node.js 22 o mayor y npm.
- Git. En Linux, también `make` y `curl`.

## Instalación y uso

### Linux

Los comandos funcionan igual en bash y en fish.

1. Instala las dependencias del sistema. En Fedora:

   ```bash
   sudo dnf install git uv nodejs make curl
   curl -fsSL https://ollama.com/install.sh | sh
   ```

   En Ubuntu o Debian, instala `git make curl` con `apt`, uv con `curl -LsSf https://astral.sh/uv/install.sh | sh` y Node 22 desde [nodejs.org](https://nodejs.org) o con `nvm`.

2. Descarga el modelo:

   ```bash
   ollama pull qwen2.5:7b
   ```

3. Clona el repositorio e instala el proyecto:

   ```bash
   git clone https://github.com/NarcisoIn/Simulador-de-entrevistas.git simulador-entrevistas
   cd simulador-entrevistas
   make setup
   ```

   `make setup` crea `.env` desde `.env.example`, instala las dependencias del backend y del frontend, descarga las voces de Piper (~100 MB) y Kokoro (~350 MB) en `backend/voces/` y genera los archivos de ejemplo. Whisper `small` (~460 MB) se descarga la primera vez que se usa.

4. En una terminal, levanta Ollama con una petición y un modelo a la vez (si Ollama ya corre como servicio de systemd, omite este paso):

   ```bash
   make ollama
   # equivale a: OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve
   ```

5. En otra terminal, dentro de `simulador-entrevistas`:

   ```bash
   make run
   ```

6. Abre **http://localhost:8000**.

Para probar sin GPU: `AI_MODE=mock make run` en bash, o `env AI_MODE=mock make run` en fish.

### Windows

Todo se hace en **PowerShell**, sin WSL ni `make`.

1. Instala las dependencias con winget. Al terminar, **cierra y vuelve a abrir PowerShell** para que se actualice el PATH:

   ```powershell
   winget install Git.Git astral-sh.uv OpenJS.NodeJS.LTS Ollama.Ollama
   ```

2. Descarga el modelo. La app de Ollama queda corriendo en segundo plano (ícono junto al reloj); si no aparece, ábrela desde el menú Inicio:

   ```powershell
   ollama pull qwen2.5:7b
   ```

3. Clona el repositorio en tu carpeta de usuario (no en `C:\Windows\System32`, donde abre PowerShell como administrador) e instala el proyecto:

   ```powershell
   cd ~
   git clone https://github.com/NarcisoIn/Simulador-de-entrevistas.git simulador-entrevistas
   cd simulador-entrevistas
   .\setup.cmd
   ```

   `setup.cmd` hace lo mismo que `make setup` (también funciona con doble clic en el Explorador). Si ya habías clonado antes, corre `git pull` primero.

4. Levanta la aplicación (backend y frontend juntos; Ctrl+C detiene ambos):

   ```powershell
   .\dev.cmd
   ```

5. Abre **http://localhost:4321**.

Para probar sin GPU, antes del paso 4: `$env:AI_MODE = "mock"`.

Si prefieres WSL2 (Ubuntu), sigue los pasos de Linux dentro de WSL y clona el repo en tu carpeta de WSL (`~/`), no en `/mnt/c/`.

### Comandos de make (Linux)

| Comando | Qué hace |
|---|---|
| `make setup` | Instala dependencias y descarga las voces |
| `make ollama` | Levanta Ollama con una inferencia y un modelo a la vez |
| `make run` | Compila el frontend y sirve todo en http://localhost:8000 |
| `make lan` | Como `make run`, pero en `https://<IP-local>:8000` con certificado autofirmado, para probar desde el teléfono en la misma red |
| `make dev` | Backend con recarga en :8000 y `astro dev` en :4321 (proxy a `/api` y `/ws`) |
| `make test` | pytest del backend y chequeo de tipos del frontend |
| `make e2e` | Playwright con `AI_MODE=mock` y micrófono falso |
| `make smoke` | Prueba real contra Ollama y la GPU; escribe [`docs/metricas.md`](docs/metricas.md) |

## Configuración

Variables principales de `.env` (la lista completa y comentada está en [`.env.example`](.env.example)):

| Variable | Por defecto | Para qué |
|---|---|---|
| `AI_MODE` | `real` | `mock` usa IA simulada (sin GPU); la interfaz lo avisa |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Modelo del LLM |
| `OLLAMA_NUM_CTX` | `8192` | Contexto fijo para todas las llamadas (si cambia, Ollama recarga el modelo) |
| `INTERVIEW_QUESTIONS` | `8` | Preguntas por entrevista (3 para una demo corta) |
| `TTS_PROVIDER` | `kokoro` | `kokoro`, `piper` o `voicestudio` |
| `KOKORO_VOICE` | `em_alex` | `em_alex`, `em_santa` o `ef_dora` |
| `WHISPER_MODEL` | `small` | Modelo de voz a texto |
| `SESSION_TTL_MIN` | `120` | Minutos sin actividad antes de borrar la sesión |
| `MAX_UPLOAD_MB` / `MAX_PDF_PAGINAS` | `5` / `10` | Límites del CV |
| `MAX_AUDIO_MB` / `MAX_AUDIO_S` | `10` / `120` | Límites de cada respuesta grabada |

### Equipo sin tarjeta gráfica

Sin GPU, `qwen2.5:7b` corre en CPU a unos 3–8 tokens por segundo y se agotan los tiempos de espera (leer el CV puede tardar más de los 90 s permitidos). Usa un modelo más chico y tiempos más largos en `.env`:

```ini
OLLAMA_MODEL=qwen2.5:3b          # ~1.9 GB, 2-3 veces más rápido que el 7b
OLLAMA_NUM_CTX=4096
TIMEOUT_EXTRACCION_S=300
TIMEOUT_TURNO_S=120
TIMEOUT_EVALUACION_S=240
WHISPER_MODEL=base               # mucho más rápido que small en CPU
WHISPER_CPU_THREADS=4            # deja hilos libres para Ollama
TTS_PROVIDER=piper               # más ligero que kokoro
```

Antes, descarga el modelo con `ollama pull qwen2.5:3b`. Si sigue lento, prueba `qwen2.5:1.5b`. Un modelo más chico extrae peor los datos del CV; el porcentaje y los niveles los sigue calculando el motor de reglas, pero con lo que el modelo haya extraído. Con 8 GB de RAM, el 3b es lo máximo recomendable. Para ver solo la interfaz, `AI_MODE=mock` funciona en cualquier máquina.

Después de editar `.env`, reinicia la app: la configuración se lee solo al arrancar.

## Pruebas

```bash
make test   # 129 pruebas de pytest y astro check sin errores
make e2e    # flujo completo en el navegador con micrófono falso
make smoke  # contra el LLM real y la GPU
```

- **Sistema experto** (`backend/tests/se/`): cada regla R01–R10, porcentaje fijo con el CV y la vacante de ejemplo, determinismo, validación del catálogo, verificación de evidencia, combinación MYCIN, lógica difusa, planificador y su variación entre entrevistas, repregunta y métricas de habla.
- **API** (`backend/tests/api/`): rutas REST, protocolo del WebSocket, límites de archivos, bombas de PDF, audio largo y borrado de sesión.
- **End-to-end** (`e2e/`): las cuatro pantallas a 1440 y 390 px, y genera las capturas que se revisan contra el diseño.

## Métricas medidas

Medidas con `make smoke` el 2026-11-18 en un Ryzen 9 8945HS con RTX 4060 Laptop (8 GB). Detalle en [`docs/metricas.md`](docs/metricas.md).

| Medición | Valor | Meta |
|---|---|---|
| Modelo 100 % en GPU | sí | sí |
| Extracción con JSON válido | 3/3 | 3/3 |
| Porcentaje en 3 corridas | 70, 70, 70 | iguales |
| LLM: tiempo a la primera oración | 1.30 s | ≤ 2.5 s |
| TTS de la primera oración (Piper) | 0.20 s | |
| Extracción del CV | 16.0 s | |
| Extracción de la vacante | 10.9 s | |
| Motor de reglas (diagnóstico) | < 0.1 s | |
| STT de 29.3 s de audio | 2.75 s | ≤ 1.5 s (no se cumple) |

La meta de STT no se cumple porque Whisper corre en CPU por decisión de diseño (la GPU es del LLM). Una respuesta típica de 10–15 s se transcribe en ~1–1.4 s. El análisis completo está en [`docs/metricas.md`](docs/metricas.md).

## Estructura del repositorio

```
backend/
  app/
    api/          rutas REST, WebSocket de la entrevista, errores
    documentos/   extracción de texto de PDF y TXT en memoria
    ia/           cliente de Ollama, prompts y puente al sistema experto
    se/           sistema experto (motor, reglas, conocimiento, difuso, explicación, planificador)
    voz/          STT (faster-whisper) y TTS (Kokoro, Piper)
    sesiones.py   sesiones en memoria con TTL
    main.py       aplicación FastAPI
  tests/          pytest: se/ y api/
frontend/
  src/pages/      index (Analizar), diagnostico, entrevista, resultados
  src/scripts/    TypeScript del cliente (API, WebSocket, micrófono)
  src/styles/     estilos y tokens del diseño
e2e/              Playwright y capturas
scripts/          smoke_real.py, bench_modelos.py, generadores de ejemplos
referencia/       prototipo original del pipeline de voz
docs/             arquitectura, contrato, ADRs, métricas, temario y demo
```

## Documentación

| Documento | Contenido |
|---|---|
| [`docs/proyecto/documento-base.md`](docs/proyecto/documento-base.md) | Planteamiento del problema, solución y valor aportado |
| [`docs/proyecto/inventario.md`](docs/proyecto/inventario.md) | Inventario de software y hardware |
| [`docs/01_ARQUITECTURA_SE.md`](docs/01_ARQUITECTURA_SE.md) | Sistema experto, modelos de IA, protocolo de voz y seguridad |
| [`docs/CONTRATO_API.md`](docs/CONTRATO_API.md) | Rutas REST y mensajes del WebSocket |
| [`docs/02_PANTALLAS.md`](docs/02_PANTALLAS.md) | Especificación de cada pantalla y sus estados |
| [`docs/design/DESIGN.md`](docs/design/DESIGN.md) | Sistema de diseño (fuente de verdad visual) |
| [`docs/MAPEO_TEMARIO.md`](docs/MAPEO_TEMARIO.md) | Relación de cada componente con el temario de SCC-1012 |
| [`docs/adr/`](docs/adr/) | Decisiones de arquitectura (sistema híbrido, elección del LLM) |
| [`docs/metricas.md`](docs/metricas.md) | Latencias reales y análisis de metas |
| [`docs/PROGRESO.md`](docs/PROGRESO.md) | Bitácora por fase |
| [`docs/pendientes.md`](docs/pendientes.md) | Hallazgos abiertos de la revisión de seguridad |
| [`docs/GUION_DEMO.md`](docs/GUION_DEMO.md) y [`docs/CHECKLIST_DEMO.md`](docs/CHECKLIST_DEMO.md) | Guion de 5 minutos y lista previa a la presentación |

## Estado del proyecto

MVP completo. Fases:

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Contrato: modelos Pydantic, API, tipos TypeScript | Hecha |
| 2 | Sistema experto, API con voz, frontend Astro y e2e | Hecha |
| 3 | Catálogo de TI ampliado (108 competencias) y fidelidad visual | Hecha |
| 4 | Prueba real con GPU y con el usuario; Kokoro como voz por defecto | Hecha |
| 5 | Revisión independiente de seguridad, privacidad y accesibilidad | Hecha (bajos pendientes) |
| 6 | Documentación, mapeo al temario y guion de la demo | Hecha |

Siguientes pasos posibles: cerrar los hallazgos bajos de [`docs/pendientes.md`](docs/pendientes.md), mostrar en cada tarjeta del diagnóstico qué reglas la produjeron y ampliar la base de conocimientos a otras áreas.

## Solución de problemas

**«No hay conexión con el servidor local».** El backend no está corriendo. Usa `make run` (o `make dev`), no solo `npm run dev`.

**«Recurso no encontrado» (404) en `localhost:8000`.** Estás en modo desarrollo (`make dev` o `dev.cmd`): el puerto 8000 es solo la API y la página está en **http://localhost:4321**. Con `make run`, la página sí está en el 8000.

**¿Qué configuración está usando la app?** Con la app corriendo, abre http://localhost:8000/api/salud: muestra el modelo, la voz a texto, la voz del reclutador y si el modelo está en la GPU. Al arrancar, la terminal también imprime `AI_MODE=…, modelo=…`.

**Cambié `.env` y la app no toma los valores.** Reinicia la app (Ctrl+C y vuelve a arrancar). Si sigue igual:

- Debe llamarse `.env` y estar en la raíz del repo. En Windows, el Bloc de notas puede guardarlo como `.env.txt`; revísalo con `Get-ChildItem -Force .env*` y renómbralo con `Move-Item -Force .env.txt .env`.
- Si existe también `backend\.env`, ganan los valores del `.env` de la raíz.
- Si lo creaste con `echo` o `>` en PowerShell 5.1, quedó en UTF-16 y Python no lo lee. Conviértelo con `(Get-Content .env) | Set-Content -Encoding UTF8 .env`.
- Las variables de entorno del sistema ganan sobre `.env`. Revisa con `Get-ChildItem env: | Where-Object Name -match "OLLAMA|WHISPER|TTS|TIMEOUT"`.

**El modelo no carga en la GPU o va lento.** Con la app abierta, corre `ollama ps`: la columna PROCESSOR debe decir `100% GPU`. Si dice `CPU` o un reparto como `40%/60% CPU/GPU`, el modelo no cabe completo en la VRAM: cierra otros programas que la usen (`nvidia-smi`), actualiza el driver de la tarjeta y reinicia Ollama (en Linux, `ollama serve`; en Windows, cierra y abre la app de Ollama). La primera carga desde disco puede tardar más de un minuto; si pasa siempre, revisa lo anterior. `make smoke` confirma el estado. Si la máquina no tiene tarjeta, usa el perfil de [Equipo sin tarjeta gráfica](#equipo-sin-tarjeta-gráfica).

**El micrófono no graba (las barras no se mueven).** El navegador usa una entrada sin señal. En KDE: Configuración del sistema → Sonido → Dispositivos de entrada; habla y marca como predeterminada la entrada cuya barra se mueva. En el navegador: candado de la URL → Configuración del sitio → Micrófono. Recarga la página. Si nada funciona, responde por escrito: siempre está disponible.

**«La grabación fue muy corta».** Es *push-to-talk*: mantén presionado el botón (o Espacio) mientras hablas y suelta al terminar.

**«El PDF parece escaneado».** El simulador no hace OCR. Exporta el CV desde Word o Google Docs como PDF con texto seleccionable, o súbelo como TXT.

**`make e2e` dice que el puerto está en uso.** Cierra `make run` o corre `E2E_PORT=8765 make e2e`.

**La voz suena robótica.** Usa `TTS_PROVIDER=kokoro` (por defecto). Piper es más rápido pero menos natural.

### En Windows

**«No se puede cargar el archivo …setup.ps1 porque la ejecución de scripts está deshabilitada».** Usa `.\setup.cmd` y `.\dev.cmd` en lugar de los `.ps1`: ya aplican el permiso solo para ese comando.

**`setup.cmd` falla en `npm install`.** Corre `git pull` y vuelve a ejecutarlo; los pasos que ya terminaron se saltan.

**El backend se reinicia solo una y otra vez.** Versiones anteriores de `dev.ps1` vigilaban también `.venv`, y el antivirus tocaba esos archivos. Corre `git pull`.

**El repo quedó en `C:\Windows\System32`.** Pasa al abrir PowerShell como administrador. Clónalo de nuevo desde tu carpeta de usuario (`cd ~`) y borra la copia de System32.

**Aviso de `HF_TOKEN` de Hugging Face.** Es inofensivo: sale la primera vez que se descarga Whisper.

## Limitaciones conocidas

- La cobertura depende de la base de conocimientos (108 competencias de TI). Un requisito fuera del catálogo solo cuenta si aparece literal en el CV (R05).
- Whisper `small` en CPU tarda ~2.6 s en transcribir 30 s de audio.
- Extraer el CV con el LLM toma ~16 s y la vacante ~11 s.
- Whisper puede omitir muletillas al transcribir, lo que subestima su conteo.
- En modo simulado, una tecnología fuera del catálogo escrita toda en minúsculas no se detecta en la vacante.
- No hay OCR para PDF escaneados.
- Diseñado para un solo usuario local; no hay cuentas ni persistencia.

## Licencia

Distribuido bajo la licencia MIT. Ver [`LICENSE`](LICENSE).
