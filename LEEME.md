# Cómo usar este kit con Claude Code

Este paquete trae todo lo que Claude Code (Opus) necesita para construir el MVP sin que le expliques nada a mano. Contiene:

```
simulador-entrevistas/
├── LEEME.md                      ← este archivo (para ti)
├── CLAUDE.md                     ← reglas del proyecto; Claude Code lo lee solo al abrir la carpeta
├── .claude/agents/               ← 4 subagentes: sistema-experto, api-voz, frontend-astro, revisor
├── docs/
│   ├── 00_INSTRUCCIONES_MVP.md   ← plan maestro: fases, agentes, skills, recortes, definición de terminado
│   ├── 01_ARQUITECTURA_SE.md     ← sistema experto, modelos de IA, API, protocolo de voz, seguridad
│   ├── 02_PANTALLAS.md           ← cada pantalla, sus estados y las correcciones de texto al diseño
│   ├── design/                   ← DESIGN.md + las 13 capturas de Stitch, renombradas
│   └── proyecto/                 ← tu documento base y el inventario (en .docx y en .md)
└── referencia/simulador-voz/     ← el prototipo de voz que ya hicimos, para que lo reutilice
```

## 1. Antes de abrir Claude Code (5 minutos)

En tu terminal (fish):

```fish
cd ~/Proyectos            # o donde quieras
unzip simulador-entrevistas-kit.zip
cd simulador-entrevistas
git init; and git add -A; and git commit -m "chore: kit inicial del MVP"

ollama list               # debe aparecer qwen2.5:7b
nvidia-smi                # la 4060 debe verse
node -v                   # Astro pide Node 22 o mayor
uv --version; or sudo dnf install uv
```

Configura Ollama para que no cargue dos modelos a la vez. Claude Code te lo va a pedir, pero si lo haces de una vez, mejor:

```fish
sudo systemctl edit ollama
# pega esto y guarda:
# [Service]
# Environment="OLLAMA_NUM_PARALLEL=1"
# Environment="OLLAMA_MAX_LOADED_MODELS=1"
# Environment="OLLAMA_FLASH_ATTENTION=1"
sudo systemctl restart ollama
```

## 2. Abre Claude Code y pega esto

```fish
claude
```

Dentro: `/model opus`, después `/agents` (deben aparecer los 4 agentes del proyecto) y activa el modo plan con **Shift+Tab** hasta que diga *plan mode*. Luego pega:

```
Lee CLAUDE.md y docs/00_INSTRUCCIONES_MVP.md completo; después docs/01_ARQUITECTURA_SE.md y docs/02_PANTALLAS.md, y revisa las 13 capturas de docs/design/pantallas/. Ejecuta el plan desde la Fase 0.

Delega como dice el documento: Explore para el reconocimiento, Plan para revisar el contrato, y los subagentes del proyecto (sistema-experto, api-voz y frontend-astro en paralelo; revisor al final con contexto limpio). Usa las skills de la sección 7 si existen; si alguna no está, sigue sin ella.

Quédate en modo plan hasta terminar la Fase 1 y muéstrame el plan antes de construir. Avísame en cada checkpoint que me necesite (sudo, descargas, prueba de micrófono). La demo es mañana: si vas tarde, recorta en el orden de la sección 8 y nunca recortes lo que esa sección marca como intocable.
```

## 3. Qué va a pasar

| Momento | Qué hace Claude Code | Qué te toca a ti |
|---|---|---|
| Fase 0 | Revisa las capturas y el prototipo y verifica tu entorno | Correr `sudo` si te lo pide |
| Fase 1 | Define el contrato de API y los modelos y te muestra el plan | **Aprobar el plan** |
| Fase 2 | Lanza 3 agentes en paralelo (sistema experto, backend y voz, frontend) | Esperar. Es la parte larga |
| Fase 3 | Integra y corre e2e en modo simulado; compara capturas contra el diseño | — |
| Fase 4 | Prueba real con tu GPU y mide latencias | **Probar el micrófono** en `http://localhost:8000` y decirle qué se siente lento |
| Fase 5 | El agente revisor audita seguridad, accesibilidad y textos | — |
| Fase 6 | README, mapeo al temario, métricas y guion de demo | Leer el guion |

Descargas que va a necesitar (te pedirá permiso): la voz de Piper (~100 MB) y Whisper `small` (~460 MB). `qwen3:8b` (~5.2 GB) solo si quieres compararlo; no es necesario.

## 4. Sobre el modelo de IA

- **Qué dice tu documento:** el inventario propone **Qwen3 8B (Q4_K_M, ~5.2 GB)** como punto de partida y **Qwen3 4B** como opción ligera. El documento base no fija ninguno.
- **Qué usamos para mañana:** **`qwen2.5:7b`**.
  - Ya lo tienes instalado.
  - No tiene modo de razonamiento, así que en voz no deja silencios.
  - Su salida en JSON es confiable.
  - Cabe completo en tus 8 GB de VRAM.
  - Con Qwen3 hay reportes de que en algunas versiones de Ollama el formato JSON se ignora cuando se apaga el razonamiento. Por eso queda como alternativa que solo se activa si pasa la prueba (`make smoke`).
- **El "modelo" que pide el temario no es el LLM: es el sistema experto.** El proyecto queda como sistema experto híbrido:
  - Base de conocimientos de competencias (red semántica).
  - Motor de reglas de producción con encadenamiento hacia adelante.
  - Factores de certeza y lógica difusa.
  - Módulo de explicación.
  - Un LLM que solo hace el procesamiento de lenguaje natural (extraer, conversar, calificar contra una rúbrica).

  La tabla que relaciona cada pieza con su tema del temario está en `docs/00_INSTRUCCIONES_MVP.md` §3.

## 5. Si algo se atora

- **Los agentes no aparecen en `/agents`:** cierra y vuelve a abrir `claude` dentro de la carpeta.
- **Claude Code quiere reabrir decisiones** (cambiar de framework, de modelo, meter base de datos): dile "eso ya está decidido en la sección 2 del documento".
- **Va lento:** dile "recorta según la sección 8".
- **El micrófono no funciona en la demo:** usa "Responder por escrito". Si la GPU falla, `AI_MODE=mock`, aclarando en voz alta que es el modo simulado.
