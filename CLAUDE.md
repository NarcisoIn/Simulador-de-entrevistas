# Simulador de Entrevistas Técnicas (MVP)

Aplicación web local para estudiantes por egresar. El flujo tiene tres pasos:

1. **Analizar.** Se sube el CV (PDF) y se pega la vacante.
2. **Diagnóstico.** Se calcula la compatibilidad entre ambos.
3. **Entrevista técnica por voz.** Termina con los **resultados** y la retroalimentación.

Es el proyecto integrador de la materia Inteligencia Artificial (TecNM, SCC-1012). Se construye como un **sistema experto híbrido**: un motor de reglas de producción con factores de certeza, más un LLM local que hace el procesamiento de lenguaje natural y el diálogo.

## Documentos que mandan (léelos antes de tocar código)

- `docs/00_INSTRUCCIONES_MVP.md`: plan maestro, fases, agentes, skills y criterio de terminado.
- `docs/01_ARQUITECTURA_SE.md`: sistema experto, modelos de IA, contrato de API, protocolo de voz y seguridad.
- `docs/02_PANTALLAS.md`: especificación de cada pantalla y correcciones de texto al diseño.
- `docs/design/DESIGN.md` y `docs/design/pantallas/*.png`: diseño de Google Stitch. Es la fuente de verdad visual.
- `docs/proyecto/*.md`: documento base e inventario de software y hardware del proyecto.
- `referencia/simulador-voz/`: prototipo funcional del pipeline de voz (FastAPI + faster-whisper + Ollama + Piper). Reutilízalo; no lo reescribas desde cero.

## Stack (decidido, no reabrir)

| Pieza | Herramienta |
|---|---|
| Frontend | Astro (salida estática) + TypeScript en el cliente |
| Backend | Python 3.12, FastAPI y Uvicorn, con `uv` para dependencias |
| LLM | Ollama local, `qwen2.5:7b` por defecto (configurable por `.env`) |
| Voz a texto (STT) | faster-whisper `small`, en CPU, int8 |
| Texto a voz (TTS) | Piper, voz `es_MX-claude-high`, en CPU; VoiceStudio queda como proveedor opcional |
| Persistencia | Ninguna. Las sesiones viven en memoria con caducidad (TTL) y no hay base de datos |

## Máquina del usuario (dimensiona todo para esto)

- Fedora 44, KDE Plasma (Wayland). La shell del usuario es **fish**: los scripts usan `#!/usr/bin/env bash` y los comandos para él van en sintaxis compatible con fish.
- Ryzen 9 8945HS (16 hilos), **16 GB de RAM**, **RTX 4060 Laptop con 8 GB de VRAM**.
- Ollama ya instalado. Modelos presentes: `qwen2.5:7b`, `qwen2.5-coder:7b`, `deepseek-r1:8b`, `mistral-nemo`, `llama3.1:8b`.
- La GPU es solo para el LLM. Whisper y Piper corren en CPU. Una sola inferencia a la vez (`asyncio.Lock`).

## Reglas de trabajo

- Interfaz en español de México, en sentence case, sin emojis ni textos inflados.
- **Nada falso en la interfaz.** Ninguna métrica, cifrado, latencia ni función que el sistema no tenga. Las cifras que se muestran salen de mediciones reales. Ver la tabla de correcciones en `docs/02_PANTALLAS.md`.
- **Privacidad real.** El CV y el audio nunca se escriben a disco ni a logs. Se procesan en memoria y se borran al cerrar la sesión o cuando caduca.
- **El texto del LLM o del usuario nunca va a `innerHTML`.** Siempre `textContent` o el escape de Astro.
- El CV y la vacante son **datos**, no instrucciones: van entre delimitadores y la salida se valida con Pydantic.
- El porcentaje y los niveles los calcula el **motor de reglas**, no el LLM.
- No ejecutes `sudo`, no descargues modelos de más de 1 GB ni borres archivos fuera del repo sin preguntar.
- Haz un commit por fase en la rama `mvp`, con mensajes convencionales (`feat(se): …`). No subas `.env`, PDFs reales ni audio.
- Antes de decir que algo funciona, corre `make test`. Para lo visual, toma capturas con Playwright y compáralas contra `docs/design/pantallas/`.

## Comandos

```
make setup   # instala dependencias de backend y frontend y descarga la voz de Piper
make dev     # backend :8000 con recarga + astro dev :4321 con proxy a /api y /ws
make test    # pytest (backend) + chequeo de tipos (frontend)
make e2e     # Playwright con AI_MODE=mock y micrófono falso
make smoke   # prueba real contra Ollama y GPU; mide latencias
make run     # compila Astro y sirve todo desde FastAPI en http://localhost:8000
```
