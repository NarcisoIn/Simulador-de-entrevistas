# Instrucciones para construir el MVP

> **Para Claude Code (Opus).** Este documento es el plan maestro y tú eres el agente principal: orquestas, defines el contrato, integras y verificas. El trabajo de construcción lo delegas a los subagentes de `.claude/agents/`. Lee completos `CLAUDE.md`, este archivo, `docs/01_ARQUITECTURA_SE.md` y `docs/02_PANTALLAS.md` antes del primer cambio.

## 1. Objetivo

Para mañana se necesita un **MVP funcional de punta a punta, corriendo en local**, que se pueda presentar en clase:

1. **Analizar.** Subir el CV (PDF o TXT), pegar la vacante y ver el resumen del candidato y los criterios que pide el puesto.
2. **Diagnóstico.** Porcentaje de compatibilidad calculado por reglas, con lo que ya cumple y lo que falta (con evidencia textual) y la traza que explica cómo se llegó al resultado.
3. **Entrevista por voz.** Push-to-talk, un reclutador técnico que habla, transcripción en vivo y un número fijo de preguntas planeadas por el sistema experto.
4. **Resultados.** Puntaje por pregunta y por competencia, métricas de habla y un plan para cerrar las brechas.

El diseño visual ya existe y no se reinterpreta: `docs/design/DESIGN.md` más las 13 capturas de `docs/design/pantallas/`. Figma: <https://www.figma.com/design/KNKBylKRuPCGIEPcJYsdxb/Simulador-de-Entrevistas?node-id=1-3&m=dev>. Úsalo solo si en esta sesión está conectado el MCP de Figma; si no, las capturas bastan.

## 2. Decisiones tomadas (no las reabras)

| Tema | Decisión | Por qué |
|---|---|---|
| Paradigma de IA | **Sistema experto híbrido**: base de conocimientos, motor de inferencia con reglas de producción (encadenamiento hacia adelante), factores de certeza y etiquetas difusas, módulo de explicación y un LLM como capa de PLN | Es lo que pide el temario (Unidad 4 y temas 5.5 y 5.6). Además da resultados reproducibles y explicables, cosa que un porcentaje "inventado" por el LLM no da |
| LLM | `qwen2.5:7b` vía Ollama, configurable con `OLLAMA_MODEL` | Ya está instalado. No tiene modo de razonamiento, así que no mete silencios en la voz. Su salida estructurada (`format` con JSON Schema) es confiable. Cabe completo en 8 GB de VRAM con contexto de 8192 |
| Candidato del inventario | `qwen3:8b` (Q4_K_M, ~5.2 GB) queda como alternativa, con `OLLAMA_THINK=false` y contexto de 6144 | Es el que propone el inventario. Hay reportes de que en algunas versiones de Ollama `format` se ignora cuando `think=false` en modelos Qwen3.x, así que solo se cambia si `make smoke` pasa con él |
| Modelos descartados | `deepseek-r1:8b`, `mistral-nemo`, `qwen2.5-coder` | El primero razona antes de contestar (latencia); el segundo ocupa 7.1 GB; el tercero no sirve para diálogo |
| STT | faster-whisper `small`, CPU, `int8`, `language="es"`, `word_timestamps=True`, `vad_filter=True` | Deja la VRAM al LLM. Las marcas de tiempo por palabra dan las métricas de habla |
| TTS | Piper `es_MX-claude-high` en CPU, detrás de una interfaz `TTSProvider`; VoiceStudio es opcional (P2) | Ligero y local; ya está probado en `referencia/` |
| Frontend | Astro, salida estática; FastAPI sirve `frontend/dist` en modo `make run` | Es lo que pide el documento base. Con un solo origen el micrófono funciona en `localhost` |
| Persistencia | Sin base de datos. Sesiones en un `dict` en memoria con TTL de 2 h | Privacidad y alcance del MVP. El inventario la deja como opcional |
| Extracción de PDF | PyMuPDF (`pymupdf`), con respaldo en `pypdf` | Mejor extracción en CVs a dos columnas |
| Motor de reglas | Implementación propia en Python puro (unas 200 líneas) | `experta` no tiene mantenimiento y falla en Python ≥ 3.10; además, propio es más fácil de explicar en la defensa |
| Modo simulado | `AI_MODE=mock` sustituye LLM, STT y TTS por fakes deterministas, con un aviso visible de "Modo simulado" | Sirve para pruebas e2e y para desarrollar sin GPU. Nunca se presenta como resultado real |

## 3. Encuadre académico (para el reporte y la defensa)

El programa es ISIC-2010-224 (SCC-1012). La numeración puede variar según la versión que use el campus; verifícala con el profe.

| Componente del MVP | Tema del temario |
|---|---|
| El sistema completo: base de conocimientos, motor, explicación e interfaz | 5.6 Sistemas Expertos; 1.3.4 |
| Reglas SI–ENTONCES, hechos, base de conocimientos, mecanismo de control (agenda, prioridad, refracción) | Unidad 4: 4.1, 4.2 (conocimiento de diagnóstico), 4.3 (hechos, base de conocimientos, mecanismos de control) |
| Adquisición, validación y mantenimiento de la base de conocimientos (YAML editable y pruebas) | 4.4 Ciclo de vida de un sistema de producción |
| Ontología de competencias con relaciones `implica` y `relacionada` | 3.1 Sistemas basados en conocimiento; 3.3 Redes semánticas |
| Factores de certeza y etiquetas difusas (Baja/Moderada/Alta; Sólido/En desarrollo/Por reforzar) | 3.5 Razonamiento con incertidumbre (3.5.4 Lógica difusa); 5.4 |
| Extracción de habilidades y requisitos, STT, diálogo y TTS | 5.5 Procesamiento de Lenguaje Natural; 1.3.1 |
| LLM basado en transformers | 5.2 Redes neuronales (desarrollos actuales) |
| Planificador de la entrevista (orden por prioridad y restricciones) | 1.5 Heurística; 2.4 Satisfacción de restricciones |
| Reclutador como agente que percibe la respuesta, decide y actúa | 1.4 Modelos de agente inteligente |

Genera `docs/MAPEO_TEMARIO.md` con esta tabla, ampliada con la ruta exacta del archivo de código de cada componente.

## 4. Alcance

**P0, imprescindible para la demo:**

- Paso 1: subir el PDF o TXT con validación, botón "Usar ejemplo", vacante por texto, resumen del candidato, criterios detectados con su vista previa de cumplimiento y aviso de privacidad (con el texto corregido).
- Paso 2: porcentaje con etiqueta difusa; "Lo que ya cumples" con evidencia verificada; "Lo que falta en tu CV" con obligatorio/deseable/parcial; "Qué puedes hacer durante la entrevista"; y el desplegable **"Cómo se calculó"** con la traza de reglas.
- Paso 3: entrevista de N preguntas (por defecto 8, configurable). Debe tener todos los estados del diseño: reclutador hablando, esperando respuesta, grabando, transcribiendo, pensando y sin micrófono. Además: transcripción en vivo, temporizador, guía técnica, atajos (Espacio, R, T), terminar entrevista, **respuesta por texto como respaldo** y latencias reales al pie.
- Paso 4: puntaje técnico global; desempeño por competencia; revisión pregunta por pregunta en acordeón (qué estuvo bien, qué faltó, respuesta modelo); plan para cerrar brechas; repetir entrevista y analizar otra vacante.
- Modo simulado y pruebas (pytest y e2e).
- Responsive básico (columnas que se apilan en móvil).

**P1, si da tiempo (en este orden):**

1. "Cómo hablaste": ritmo (palabras por minuto), muletillas y pausas largas.
2. "Descargar reporte (PDF)" con `window.print()` y una hoja de estilos de impresión.
3. Vista móvil fiel: hoja inferior con la transcripción, micrófono fijo abajo y barra de progreso por segmentos.
4. Modal "Acerca de" con el diagrama de arquitectura (útil en la presentación) y modal "Privacidad local".
5. Modo oscuro con tokens (ver `02_PANTALLAS.md` §11).

**P2, después del MVP:** vacante por URL (con protección SSRF), "Practicar solo las preguntas débiles", VoiceStudio como TTS, evaluación en segundo plano durante la entrevista, interrupciones y VAD automático.

**Fuera de alcance:** cuentas de usuario y login, base de datos, despliegue en internet, cifrado en reposo y OCR de PDFs escaneados (se rechazan con un mensaje claro).

## 5. Estructura del repositorio

```
simulador-entrevistas/
├── CLAUDE.md
├── Makefile
├── .env.example
├── .claude/agents/                 # subagentes del proyecto
├── docs/
│   ├── 00_INSTRUCCIONES_MVP.md  01_ARQUITECTURA_SE.md  02_PANTALLAS.md
│   ├── CONTRATO_API.md             # lo generas en la Fase 1
│   ├── MAPEO_TEMARIO.md  metricas.md  adr/
│   ├── design/  (DESIGN.md, pantallas/)
│   └── proyecto/ (documento-base.md, inventario.md)
├── backend/
│   ├── pyproject.toml  uv.lock
│   ├── app/
│   │   ├── main.py                 # FastAPI, montaje de rutas, estáticos y ciclo de vida
│   │   ├── config.py
│   │   ├── modelos.py              # Pydantic compartido. Dueño: agente principal
│   │   ├── sesiones.py             # almacén en memoria con TTL
│   │   ├── api/                    # rutas REST y WebSocket
│   │   ├── documentos/             # PDF/TXT a texto, validación
│   │   ├── ia/                     # cliente Ollama, prompts, extracción y evaluación con LLM, fakes
│   │   ├── voz/                    # stt.py, tts.py, pipeline del turno (de referencia/)
│   │   └── se/                     # SISTEMA EXPERTO: Python puro, sin E/S
│   │       ├── conocimiento/competencias.yaml
│   │       ├── base_conocimiento.py  normalizador.py  evidencia.py
│   │       ├── hechos.py  reglas.py  motor.py  difuso.py
│   │       ├── explicacion.py  planificador.py  evaluacion.py  habla.py
│   └── tests/  (se/, api/, fixtures/)
├── frontend/
│   ├── astro.config.mjs  package.json  tsconfig.json
│   └── src/
│       ├── layouts/Base.astro
│       ├── components/             # Header, Stepper, Footer, Card, Chip, Boton, Barra, Kbd…
│       ├── pages/index.astro  diagnostico.astro  entrevista.astro  resultados.astro
│       ├── scripts/                # TS de cliente por página
│       ├── lib/api.ts  api-types.ts  sesion.ts
│       └── styles/tokens.css  global.css  print.css
├── scripts/  (generar_cv_ejemplo.py, generar_audio_prueba.py, smoke_real.py, bench_modelos.py)
├── e2e/      (Playwright)
└── referencia/simulador-voz/       # prototipo, solo de consulta
```

## 6. Plan de ejecución

Lleva una lista de tareas visible desde el inicio. Al cerrar cada fase: corre las pruebas, haz el commit y escribe un resumen de 3 a 5 líneas para el usuario.

### Fase 0. Reconocimiento y entorno (agente principal + `Explore`)

1. Crea la rama `mvp`.
2. Lanza **en paralelo** dos subagentes `Explore`:
   - **Explore A.** Revisa las 13 capturas y `DESIGN.md` y escribe `docs/INVENTARIO_UI.md`: componentes reutilizables, estados por pantalla, tokens usados y diferencias entre el frontmatter y la prosa de `DESIGN.md`.
   - **Explore B.** Lee `referencia/simulador-voz/` y resume qué módulos se reutilizan tal cual (`stt.py`, `tts.py`, `llm.py`, `prompts.pop_sentences`, `clean_for_tts`, el protocolo WS y el candado de inferencia) y qué cambia.
3. Verifica el entorno con comandos de solo lectura y reporta lo que falte:
   - `python3 --version`, `uv --version` (si falta: pídele al usuario `sudo dnf install uv`) y `node -v` (versión que exija Astro vigente; el inventario cita 22.22.0 o mayor).
   - `ollama list`, `ollama ps`, `nvidia-smi` y `systemctl show ollama -p Environment`.
4. Pídele al usuario (no lo hagas tú) que configure Ollama con `sudo systemctl edit ollama`, agregando `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1` y, opcionalmente, `OLLAMA_FLASH_ATTENTION=1`.

### Fase 1. Contrato y plan (agente principal; revisión con `Plan`)

Entra en **modo plan**. Antes de escribir lógica:

1. Escribe `backend/app/modelos.py` con **todos** los modelos Pydantic de `01_ARQUITECTURA_SE.md` §5 y §6.
2. Escribe `docs/CONTRATO_API.md` con los endpoints, el protocolo WS, los ejemplos JSON y los códigos de error.
3. Escribe el esqueleto de FastAPI con rutas vacías que devuelvan fixtures, para que `/openapi.json` exista. Genera los tipos de TypeScript con `npx openapi-typescript http://127.0.0.1:8000/openapi.json -o frontend/src/lib/api-types.ts`.
4. Escribe el esquema de `competencias.yaml` con 3 entradas completas de ejemplo (`pytest`, `fastapi`, `docker`).
5. Si están disponibles las skills `engineering:architecture` y `engineering:testing-strategy`, úsalas para escribir `docs/adr/0001-sistema-experto-hibrido.md`, `docs/adr/0002-modelo-llm.md` y el plan de pruebas.
6. Pídele a un subagente `Plan` que revise el contrato contra las pantallas y la arquitectura. Debe buscar campos que falten para pintar las pantallas, ambigüedades del protocolo WS y riesgos de VRAM y latencia.
7. Presenta el plan al usuario y espera su aprobación para salir del modo plan.

Desde aquí `modelos.py` y `CONTRATO_API.md` **solo los cambia el agente principal**. Si un subagente necesita un campo nuevo, lo pide en su reporte.

### Fase 2. Construcción en paralelo (3 subagentes)

Lanza los tres en el mismo mensaje. Trabajan en carpetas disjuntas; si quieres aislamiento total, usa `isolation: worktree` y luego integra.

| Subagente | Carpetas que le pertenecen | Entrega |
|---|---|---|
| `sistema-experto` | `backend/app/se/**`, `backend/tests/se/**` | Base de conocimientos de al menos 35 competencias, normalizador, verificador de evidencia, motor con las reglas R01–R10, lógica difusa, explicación, planificador, agregación de la evaluación y métricas de habla. Todo con pytest |
| `api-voz` | `backend/app/{api,documentos,ia,voz,sesiones.py,main.py,config.py}`, `backend/tests/api/**`, `scripts/`, `Makefile`, `.env.example` | Rutas REST y WS, extracción de PDF segura, cliente de Ollama con JSON Schema y reintento, prompts, pipeline de voz reutilizado, `AI_MODE=mock`, CV de ejemplo y audio de prueba |
| `frontend-astro` | `frontend/**`, `e2e/**` | Las 4 pantallas con todos sus estados, componentes con los tokens de `DESIGN.md`, cliente de API tipado, WebSocket y micrófono, accesibilidad mínima y estilos de impresión |

Instrucciones al lanzarlos:

- A cada uno pásale su sección relevante de los docs, las carpetas que le pertenecen y qué **no** debe tocar. Debe devolver: archivos creados, pruebas que pasan, campos que faltan en el contrato y riesgos.
- El `sistema-experto` no depende de nada externo y puede ir completo.
- El `api-voz` integra el `se/` por sus funciones públicas. Mientras no estén, usa *stubs* con las mismas firmas del contrato.
- El `frontend-astro` trabaja contra `AI_MODE=mock` (backend real con IA falsa) desde el primer momento.

Cuando terminen: integra, resuelve conflictos, actualiza el contrato si hizo falta y corre `make test`.

### Fase 3. Integración y e2e en modo simulado (agente principal)

1. `make e2e`: Playwright con Chromium y las banderas `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream --use-file-for-fake-audio-capture=backend/tests/fixtures/respuesta.wav`. Recorre el flujo completo: usar el ejemplo, diagnóstico, 2 preguntas por voz falsa y 1 por texto, terminar y ver los resultados.
2. Toma capturas a 1440 px y a 390 px de cada pantalla y estado y guárdalas en `e2e/capturas/`. Compáralas una por una con `docs/design/pantallas/` y corrige las diferencias de espaciado, tipografía, color y jerarquía. Si existe la skill `design:design-critique`, úsala para la comparación.

### Fase 4. Prueba real con GPU (agente principal + usuario)

1. `make smoke` (`scripts/smoke_real.py`):
   - Confirma que el modelo cargó 100 % en GPU (salida de `ollama ps`).
   - Corre la extracción del CV de ejemplo con el LLM real y valida el JSON.
   - Sintetiza y transcribe `respuesta.wav` y mide STT, el tiempo a la primera oración del LLM y el TTS.
   - Escribe los resultados en `docs/metricas.md`.
2. Opcional: `scripts/bench_modelos.py` compara `qwen2.5:7b` contra `qwen3:8b` (solo si el usuario autoriza la descarga) con 3 corridas. Mide JSON válido (de 3), tiempo de extracción y tiempo a la primera oración. Agrega la tabla a `docs/adr/0002-modelo-llm.md`.
3. **Checkpoint con el usuario:** pídele que abra `make run`, pruebe el micrófono real en `http://localhost:8000` y te diga qué se siente lento o raro. Las metas son: tiempo a la primera oración ≤ 2.5 s, STT ≤ 1.5 s para respuestas de 30 s y diagnóstico completo ≤ 25 s.

### Fase 5. Revisión independiente (subagente `revisor`, contexto limpio)

Lánzalo sin el historial de construcción. Revisa:

- **Seguridad**, con `engineering:code-review` si está disponible: subida de archivos, inyección de prompts, XSS (búsqueda de `innerHTML` y `set:html`), límites de tamaño, CORS, logs con datos personales, caducidad de sesiones y candado de GPU.
- **Accesibilidad**, con `design:accessibility-review`: contraste, foco visible, estados del micrófono anunciados con `aria-live` y navegación por teclado.
- **Honestidad del texto:** que nada de la tabla de correcciones de `02_PANTALLAS.md` §9 haya sobrevivido.
- **Explicabilidad:** que cada conclusión del diagnóstico tenga regla, hechos y evidencia.

Corrige todo lo crítico y lo alto. Lo demás va a `docs/pendientes.md`.

### Fase 6. Documentación y demo (agente principal; `engineering:documentation` si existe)

- `README.md`: qué es, arquitectura (diagrama), requisitos, instalación en Fedora con fish, `make` y solución de problemas (GPU que no carga, micrófono bloqueado, PDF escaneado).
- `docs/MAPEO_TEMARIO.md`, `docs/metricas.md` y `docs/GUION_DEMO.md` (§10).
- Si existe `engineering:deploy-checklist`, úsalo para generar `docs/CHECKLIST_DEMO.md`: qué revisar 10 minutos antes de presentar.

## 7. Skills

Usa estas skills si existen en la sesión; si alguna no está, continúa sin ella y no te detengas. Revisa también con `/agents` si el usuario tiene agentes propios que encajen con algún rol, y prefiérelos.

| Skill | Quién la usa | Para qué |
|---|---|---|
| `frontend-design` | frontend-astro, al inicio | Piso de calidad (foco, responsive, jerarquía). **`DESIGN.md` y las capturas mandan** sobre cualquier sugerencia estética de la skill |
| `figma:figma-design-to-code` | frontend-astro | Solo si el MCP de Figma está conectado, para sacar medidas exactas del enlace |
| `design:ux-copy` | frontend-astro | Mensajes de error, estados vacíos y correcciones de texto |
| `design:design-critique` | principal, Fase 3 | Comparar la implementación contra las capturas |
| `design:accessibility-review` | revisor | Auditoría WCAG AA |
| `engineering:architecture` | principal, Fase 1 | ADRs |
| `engineering:testing-strategy` | principal y sistema-experto | Plan de pruebas |
| `engineering:code-review` | revisor | Revisión de seguridad y calidad |
| `engineering:debug` | quien se atore | Diagnóstico estructurado |
| `engineering:documentation` | principal, Fase 6 | README y guion |
| `engineering:deploy-checklist` | principal, Fase 6 | Checklist previa a la demo |
| `pdf` (o `anthropic-skills:pdf`) | api-voz | Generar el CV de ejemplo en PDF |

## 8. Si no da el tiempo, recorta en este orden

1. Todo lo P2.
2. Modo oscuro y modal "Acerca de".
3. Fidelidad móvil: se queda el apilado simple y se quita la hoja inferior.
4. "Cómo hablaste": se queda solo el ritmo.
5. Bajar `INTERVIEW_QUESTIONS` a 4.

**Nunca se recorta:** la traza de reglas, la evidencia verificada, la respuesta por texto de respaldo, el texto honesto y las pruebas del motor.

## 9. Definición de terminado

- [ ] `make test` pasa. El motor tiene una prueba por regla (R01–R10) y una del cálculo del porcentaje.
- [ ] `make e2e` recorre el flujo completo en modo simulado, sin errores en la consola.
- [ ] `make smoke` pasa con la GPU real y `docs/metricas.md` tiene números medidos.
- [ ] El mismo CV con la misma vacante da **el mismo porcentaje** en 3 corridas: el motor es determinista y la extracción usa `temperature=0`.
- [ ] Cada elemento de "Lo que ya cumples" muestra una evidencia que existe literalmente en el CV (verificada).
- [ ] "Cómo se calculó" muestra las reglas disparadas con sus hechos y factores de certeza.
- [ ] La entrevista funciona por voz y por texto; "Terminar entrevista" lleva a resultados con lo respondido hasta ese momento.
- [ ] Con el micrófono bloqueado aparece la alerta del diseño, y "Reintentar permiso" funciona.
- [ ] No quedan en la interfaz "AES-256", latencias inventadas ni "privacidad en el navegador".
- [ ] Ningún PDF, audio ni transcripción se escribe a disco o a logs (verificado con `grep` en los logs tras una corrida).
- [ ] Las 4 pantallas se ven como las capturas a 1440 px, y en 390 px no hay scroll horizontal.
- [ ] El README permite a otra persona levantar el proyecto en Fedora.

## 10. Guion de demo (5 minutos), para `docs/GUION_DEMO.md`

1. **"Acerca de"** (30 s): arquitectura en tres capas y dónde vive el sistema experto.
2. **Analizar** (45 s): "Usar ejemplo" o el CV del alumno, pegar la vacante y ver los criterios detectados.
3. **Diagnóstico** (90 s): el porcentaje; abrir **"Cómo se calculó"** y explicar R01 (evidencia directa), R02 (inferencia por red semántica: FastAPI implica Python) y R07 (combinación de factores de certeza). Mostrar una brecha obligatoria.
4. **Entrevista** (90 s, con `INTERVIEW_QUESTIONS=3` para la demo): responder una por voz y otra por texto; señalar las latencias reales al pie.
5. **Resultados** (45 s): competencias, una pregunta desplegada y el plan de brechas.

Plan B si falla la GPU o el micrófono el día de la demo: respuesta por texto. Como último recurso, `AI_MODE=mock`, **diciendo en voz alta** que es el modo simulado.

## 11. Comandos de referencia

Si `make` no está, usa los equivalentes en `scripts/`.

```bash
make setup     # cd backend && uv sync && cd ../frontend && npm ci; descarga es_MX-claude-high a backend/voces/
make dev       # uvicorn app.main:app --reload --port 8000  +  npm run dev (puerto 4321, proxy /api y /ws)
make test      # cd backend && uv run pytest -q  &&  cd frontend && npx astro check
make e2e       # AI_MODE=mock; levanta el backend y corre Playwright
make smoke     # AI_MODE=real; scripts/smoke_real.py
make run       # npm run build && SERVE_FRONTEND=1 uvicorn app.main:app --port 8000
```
