# Checklist 10 minutos antes de presentar

## Equipo

- [ ] Laptop conectada a la corriente (la GPU baja de rendimiento con batería).
- [ ] Cerrar programas que usen la GPU (juegos, navegadores con muchas pestañas de video). Revisar con `nvidia-smi`.
- [ ] Micrófono: Configuración del sistema → Sonido → Dispositivos de entrada. Hablar y confirmar que la barra se mueve. La entrada "Digital Microphone" interna no capta señal; usar la que sí se mueva.
- [ ] Volumen de salida audible para el salón (o bocinas conectadas).

## Servicios

- [ ] Terminal 1: `OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve`
- [ ] `.env` con `AI_MODE=real` e `INTERVIEW_QUESTIONS=3`.
- [ ] Terminal 2: `make run` y esperar `Uvicorn running on http://127.0.0.1:8000`.
- [ ] `curl -s localhost:8000/api/salud` devuelve `"llm_disponible":true` y `"modelo_en_gpu":true`.
- [ ] `ollama ps` muestra `qwen2.5:7b` con `100% GPU`.

## Ensayo rápido (3 minutos)

- [ ] Abrir **http://localhost:8000** (no el 4321).
- [ ] **Usar ejemplo** → pegar la vacante de la demo → ver el diagnóstico. Esto además calienta el modelo.
- [ ] Iniciar la entrevista: el navegador pide permiso del micrófono → **Permitir**. Las barras se mueven al hablar.
- [ ] El reclutador habla (se oye) y la transcripción aparece.
- [ ] Pulsar **Borrar mis datos ahora** para empezar limpio.

## Tener a la mano

- [ ] La vacante de la demo copiada en el portapapeles o en un archivo de texto.
- [ ] El CV propio en PDF con texto seleccionable (no escaneado).
- [ ] `docs/GUION_DEMO.md` abierto en otra ventana.
- [ ] Plan B listo: cambiar `AI_MODE=mock` en `.env` y reiniciar `make run` (decirlo en voz alta).
