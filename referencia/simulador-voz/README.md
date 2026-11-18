# Simulador de entrevistas por voz (prototipo)

Pipeline de una entrevista técnica hablada, todo local:

```
micrófono → WebSocket → faster-whisper (CPU) → Ollama qwen2.5:7b (GPU) → Piper (CPU) → bocina
```

El LLM genera en streaming y cada oración completa se manda a voz mientras el modelo sigue escribiendo la siguiente, para que el entrevistador empiece a hablar sin esperar la respuesta entera.

La página en `static/index.html` es un banco de pruebas del pipeline. La interfaz final va en Astro; este backend ya expone el WebSocket que Astro va a consumir.

## Requisitos

- Python 3.12 o superior (el de Fedora 44 sirve)
- Ollama corriendo con `qwen2.5:7b`
- Navegador con micrófono (Chrome o Firefox)

## Instalación (Fedora + fish)

```fish
cd simulador-voz
python3 -m venv .venv
source .venv/bin/activate.fish
pip install -r requirements.txt

# Voz de Piper en español de México (también existe es_MX-ald-medium)
python -m piper.download_voices --download-dir voces es_MX-claude-high

cp .env.example .env
```

La primera vez que arranque, faster-whisper descarga el modelo `small` (~460 MB) de Hugging Face.

### Ollama: un modelo y una petición a la vez

Con 8 GB de VRAM conviene que Ollama no cargue dos modelos ni atienda peticiones en paralelo. Si lo instalaste con el script oficial, corre como servicio de systemd:

```fish
sudo systemctl edit ollama
```

Agrega:

```ini
[Service]
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
```

Y reinicia con `sudo systemctl restart ollama`.

## Correr

```fish
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Abre **http://localhost:8000**. Tiene que ser `localhost`: el navegador solo da acceso al micrófono en `localhost` o con HTTPS.

Usa el botón **Iniciar entrevista** y luego mantén presionado **Hablar** (o la barra espaciadora) mientras respondes.

## Medir antes de optimizar

La terminal del backend registra en cada turno:

- `STT en X s`: lo que tardó Whisper en transcribir.
- `Primera oración lista en X s`: lo que esperas en silencio antes de que hable el entrevistador.
- `Turno completo en X s`.

En otra terminal, revisa que el LLM quede completo en la GPU:

```fish
ollama ps          # PROCESSOR debe decir 100% GPU
watch -n1 nvidia-smi
```

Si el STT es lo lento, prueba `WHISPER_BEAM_SIZE=1` (ya es el default) o pásalo a GPU con `WHISPER_DEVICE=cuda` y `WHISPER_COMPUTE_TYPE=float16`, vigilando que Ollama siga en 100% GPU.

## Cambiar a VoiceStudio

El TTS está detrás de una interfaz (`app/tts.py`), así que cambiar de proveedor es solo configuración. En `.env`:

```ini
TTS_PROVIDER=voicestudio
VOICESTUDIO_BASE_URL=http://127.0.0.1:<puerto>/v1
VOICESTUDIO_MODEL=<modelo>
VOICESTUDIO_VOICE=<voz que diseñaste o clonaste>
```

El cliente usa el endpoint estilo OpenAI `POST /v1/audio/speech`. Confirma en la documentación de VoiceStudio el puerto, los nombres de modelo y de voz, y que acepte `response_format: "wav"`. Si VoiceStudio genera en GPU, revisa con `ollama ps` que no esté sacando capas del LLM a CPU.

## Protocolo del WebSocket (`/ws/entrevista`)

Cliente → servidor:

- Texto JSON para iniciar: `{"type": "start", "perfil": "...", "vacante": "...", "faltantes": [...], "palabras_clave": [...]}`
- Binario: el audio grabado de una respuesta (webm/ogg/wav).

Servidor → cliente:

- `{"type": "status", "state": "transcribiendo" | "pensando"}`
- `{"type": "transcript", "text": "..."}` lo que entendió Whisper.
- `{"type": "assistant_text", "text": "..."}` seguido de un mensaje binario con el audio de esa oración.
- `{"type": "turn_end"}` fin del turno del entrevistador.
- `{"type": "error", "message": "..."}`

Las `palabras_clave` y los `faltantes` se pasan a Whisper como `initial_prompt` para que reconozca bien términos como FastAPI, Docker o PostgreSQL.

## Estructura

```
app/
  main.py     FastAPI + WebSocket, orquesta el turno
  stt.py      faster-whisper
  llm.py      cliente de Ollama con streaming
  tts.py      Piper y proveedor compatible con OpenAI (VoiceStudio)
  prompts.py  prompt del entrevistador y utilidades de texto
  config.py   lectura del .env
static/
  index.html  página de prueba push-to-talk
```
