# Pendientes (Fase 5)

Hallazgos medios y bajos de la revisión independiente del 2026-11-18. Los dos altos (A1 bomba de descompresión en PDF y A2 audio largo en STT real) ya están corregidos y probados; también M3 (excepciones en logs) y B8 (TTS por defecto y `PORT` en e2e).

## Medio

- **M1. Requisitos de la vacante sin verificar** (`backend/app/se/vacante.py`, `requisitos_llm`). En modo real, un requisito alucinado por el LLM cambia el porcentaje. Corrección: aceptar solo si `texto_original` es cita literal de la vacante y contiene el término (como ya se hace con el CV).
- **M2. Inyección en la evaluación** (`backend/app/se/evaluacion.py:125`). El candidato puede pedirle al LLM que marque todos los conceptos. Corrección: aceptar un concepto del LLM solo si la respuesta tiene un alias o una coincidencia difusa; limitar `correccion` a 1 sin conceptos por alias.
- **M4. Atajos de teclado** (`frontend/src/scripts/entrevista.ts:916`). Espacio graba aunque el foco esté en otro botón; R y T son atajos de una tecla (WCAG 2.1.4). Corrección: ignorar Espacio sobre otros controles; R/T solo con el foco en la sala o con modificador.

## Bajo

- **B1.** `DELETE` con la entrevista abierta deja el WebSocket vivo; el siguiente mensaje da error `interno`. Cerrar el socket en `eliminar()`.
- **B2.** El access log de uvicorn muestra el UUID completo de la sesión. Usar `--no-access-log` o recortar la ruta.
- **B3.** Cuerpos JSON sin límite de tamaño (un POST de 40 MB se lee completo). Middleware con 413 por encima de ~64 KB salvo `/cv`.
- **B4.** Sin tope de sesiones activas; una sesión con el WebSocket abierto no caduca. Tope de ~50 y cierre tras ~15 min sin mensajes.
- **B5.** El aviso de privacidad dice "se borran al cerrar la sesión", pero cerrar la pestaña no borra nada. Cambiar a "con «Borrar mis datos ahora» o tras 2 horas sin actividad".
- **B6.** Cada tarjeta del diagnóstico no muestra qué reglas la produjeron (la traza global sí). Agregar un chip "R02 · R07".
- **B7.** Menú con `role="menu"` sin navegación por flechas; micrófono con `aria-pressed` y etiqueta cambiante.
- **B9.** Sin `Content-Security-Policy` (no hay sumideros XSS; sería defensa en profundidad).
- `make e2e` reescribe las capturas versionadas de `e2e/capturas/`.
