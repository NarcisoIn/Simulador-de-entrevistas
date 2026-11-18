# Simulador de Entrevistas Técnicas

Aplicación web local para estudiantes por egresar. Subes tu CV, pegas una vacante de TI y el sistema:

1. **Analiza** el CV y la vacante (habilidades, requisitos obligatorios y deseables).
2. **Diagnostica** la compatibilidad con un motor de reglas y explica cómo llegó al resultado.
3. **Entrevista** por voz: un reclutador técnico hace preguntas planeadas según tus brechas.
4. **Evalúa** cada respuesta y da un plan para cerrar las brechas.

Todo corre en tu máquina. El CV y el audio se procesan en memoria y se borran con «Borrar mis datos ahora» o tras 2 horas sin actividad. Nada se envía a servicios externos.

Proyecto integrador de Inteligencia Artificial (TecNM, SCC-1012). La relación con el temario está en [`docs/MAPEO_TEMARIO.md`](docs/MAPEO_TEMARIO.md).

## Arquitectura

Es un **sistema experto híbrido**: el LLM solo procesa lenguaje natural; las decisiones (porcentaje, niveles, plan de preguntas) las toma un motor de reglas con factores de certeza.

```
┌─────────────────────── Navegador (Astro, estático) ───────────────────────┐
│ Analizar → Diagnóstico → Entrevista (micrófono push-to-talk) → Resultados │
└──────────────┬──────────────────────────────────────┬────────────────────┘
          REST /api                              WebSocket /ws
┌──────────────┴──────────────────────────────────────┴────────────────────┐
│ FastAPI (backend/app)                                                     │
│  documentos/  PDF/TXT → texto (PyMuPDF, en memoria)                      │
│  ia/          Ollama qwen2.5:7b: extracción JSON, diálogo, evaluación    │
│  se/          SISTEMA EXPERTO (Python puro, determinista)                │
│               base de conocimientos YAML (108 competencias, red semántica)│
│               motor R01–R10 con encadenamiento hacia adelante + MYCIN     │
│               lógica difusa, explicación, planificador, evaluación        │
│  voz/         faster-whisper small (STT, CPU) · Kokoro / Piper (TTS, CPU) │
│  sesiones.py  memoria con TTL de 2 h, sin base de datos                   │
└───────────────────────────────────────────────────────────────────────────┘
             GPU: solo el LLM (Ollama). Whisper y TTS en CPU.
```

Más detalle: [`docs/01_ARQUITECTURA_SE.md`](docs/01_ARQUITECTURA_SE.md) y el contrato de la API en [`docs/CONTRATO_API.md`](docs/CONTRATO_API.md).

## Requisitos

- Linux (probado en Fedora 44), 16 GB de RAM.
- GPU NVIDIA con 8 GB de VRAM para el LLM (probado con RTX 4060 Laptop). Sin GPU funciona el modo simulado.
- [Ollama](https://ollama.com) con el modelo `qwen2.5:7b` (`ollama pull qwen2.5:7b`).
- Python gestionado con [`uv`](https://docs.astral.sh/uv/) (instala Python 3.12 solo).
- Node.js 22 o mayor y npm.
- `make` y `curl`.

En Fedora: `sudo dnf install uv nodejs make`.

## Instalación

Los comandos funcionan igual en fish y en bash.

```fish
git clone <repo> simulador-entrevistas
cd simulador-entrevistas
make setup
```

`make setup` crea `.env` desde `.env.example`, instala dependencias (backend y frontend), descarga la voz de Piper (~100 MB) y Kokoro (~350 MB) en `backend/voces/` y genera los archivos de ejemplo. Whisper `small` (~460 MB) se descarga la primera vez que se usa.

## Uso

En una terminal, levanta Ollama con una petición y un modelo a la vez:

```fish
OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve
```

En otra:

```fish
make run
```

Abre **http://localhost:8000**. Usa ese puerto: el 4321 es solo del modo de desarrollo y necesita el backend corriendo aparte.

| Comando | Qué hace |
|---|---|
| `make run` | Compila el frontend y sirve todo en http://localhost:8000 |
| `make dev` | Backend con recarga en :8000 y `astro dev` en :4321 (proxy a `/api` y `/ws`) |
| `make test` | pytest (126 pruebas) y chequeo de tipos del frontend |
| `make e2e` | Playwright con `AI_MODE=mock` y micrófono falso (requiere el puerto 8000 libre o `E2E_PORT=8765`) |
| `make smoke` | Prueba real contra Ollama y GPU; escribe [`docs/metricas.md`](docs/metricas.md) |

### Configuración (`.env`)

| Variable | Por defecto | Para qué |
|---|---|---|
| `AI_MODE` | `real` | `mock` usa IA simulada (sin GPU); la interfaz lo avisa |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Modelo del LLM |
| `INTERVIEW_QUESTIONS` | `8` | Preguntas por entrevista (3 para la demo) |
| `TTS_PROVIDER` | `kokoro` | `kokoro`, `piper` o `voicestudio` |
| `KOKORO_VOICE` | `em_alex` | `em_alex`, `em_santa` o `ef_dora` |
| `WHISPER_MODEL` | `small` | Modelo de voz a texto |

## Solución de problemas

**"No hay conexión con el servidor local".** El backend no está corriendo. Usa `make run` (o `make dev`), no solo `npm run dev`.

**El modelo no carga en la GPU o va lento.** Revisa `ollama ps`: la columna PROCESSOR debe decir `100% GPU`. Si dice CPU, cierra otros programas que usen VRAM (`nvidia-smi`) y reinicia `ollama serve`. `make smoke` confirma el estado.

**El micrófono no graba (las barras no se mueven).** El navegador está usando una entrada sin señal. En KDE: Configuración del sistema → Sonido → Dispositivos de entrada; habla y marca como predeterminada la entrada cuya barra se mueva. En el navegador: candado de la URL → Configuración del sitio → Micrófono. Recarga la página. Si nada funciona, responde por escrito: siempre está disponible.

**"La grabación fue muy corta".** Es push-to-talk: mantén presionado el botón (o Espacio) mientras hablas y suelta al terminar.

**"El PDF parece escaneado".** El simulador no hace OCR. Exporta el CV desde Word o Google Docs como PDF con texto seleccionable, o súbelo como TXT.

**`make e2e` dice que el puerto está en uso.** Cierra `make run` o corre `E2E_PORT=8765 make e2e`.

**La voz suena robótica.** Usa `TTS_PROVIDER=kokoro` (por defecto). Piper es más rápido pero menos natural.

## Estructura

```
backend/app/     FastAPI: api/, documentos/, ia/, se/ (sistema experto), voz/
backend/tests/   pytest: se/ (reglas R01–R10, catálogo, componentes) y api/
frontend/src/    Astro: pages/, scripts/ (TS del cliente), styles/, lib/
e2e/             Playwright y capturas
scripts/         smoke_real.py, bench_modelos.py, generadores de ejemplos
docs/            arquitectura, contrato, ADRs, métricas, mapeo al temario, guion de demo
```

## Limitaciones conocidas

- Whisper `small` en CPU tarda ~2.6 s en transcribir 30 s de audio.
- Extraer el CV con el LLM toma ~16 s y la vacante ~11 s.
- En modo simulado, una tecnología fuera del catálogo escrita toda en minúsculas no se detecta en la vacante.
- Whisper puede omitir muletillas al transcribir, lo que subestima su conteo.
- Pendientes de la revisión de seguridad (bajos): [`docs/pendientes.md`](docs/pendientes.md).
