# Pendientes (Fase 5)

Hallazgos bajos de la revisión independiente del 2026-11-18. Los medios (M1–M4) y los dos altos (A1 bomba de descompresión en PDF y A2 audio largo en STT real) ya están corregidos y probados; también M3 (excepciones en logs) y B8 (TTS por defecto y `PORT` en e2e).

## Medio (corregidos)

- **M1.** Requisitos del LLM se aceptan solo si la cita existe en la vacante y nombra el término (`se/vacante.py`). Con el LLM real se aceptaron los 5 de la vacante de ejemplo.
- **M2.** Los conceptos que marca el LLM cuentan solo si la respuesta menciona un alias (exacto o difuso ≥ 85); sin conceptos, la corrección se limita a 1 (`se/evaluacion.py`).
- **M4.** Espacio, R y T no actúan con el foco en otro control; botón "Desactivar atajos" (WCAG 2.1.4), recordado por navegador.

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
