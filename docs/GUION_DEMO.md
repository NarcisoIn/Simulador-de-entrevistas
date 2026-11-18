# Guion de la demo (5 minutos)

Antes de empezar: revisa [`CHECKLIST_DEMO.md`](CHECKLIST_DEMO.md). Para la demo, pon `INTERVIEW_QUESTIONS=3` en `.env`.

## 1. "Acerca de" (30 s)

Abre el menú → **Acerca de**.

> "Es un sistema experto híbrido en tres capas. El navegador solo muestra. El servidor local tiene el sistema experto: una base de conocimientos de 108 competencias, un motor de reglas con factores de certeza y un módulo de explicación. El LLM, qwen2.5 en la GPU, solo hace procesamiento de lenguaje: extrae datos del CV, conversa y evalúa. El porcentaje y los niveles los calculan las reglas, no el LLM."

## 2. Analizar (45 s)

Pulsa **Usar ejemplo** (o sube tu CV) y pega una vacante real.

> "El LLM extrae las habilidades y los requisitos en JSON validado. Cada habilidad del CV se verifica contra el texto: si el modelo inventa una cita, se descarta."

Señala los criterios detectados y su vista previa de cumplimiento.

## 3. Diagnóstico (90 s)

Muestra el porcentaje y su etiqueta difusa. Abre **Cómo se calculó**.

- **R01, evidencia directa:** "Python aparece en el CV con esta cita literal; factor de certeza 1.0."
- **R02, red semántica:** "La vacante pide Python; el CV dice FastAPI. En la ontología, FastAPI *implica* Python, así que se infiere con factor 0.7."
- **R07, combinación MYCIN:** "Cuando dos reglas apoyan lo mismo, los factores se combinan. Por ejemplo, implicación (0.7) más competencia transferible (0.4): 0.7 + 0.4 × (1 − 0.7) = 0.82."
- Señala una **brecha obligatoria** (R08) y la fórmula del porcentaje con los números sustituidos.

> "Con el mismo CV y la misma vacante sale siempre el mismo porcentaje: el motor es determinista."

## 4. Entrevista (90 s)

- Responde la primera pregunta **por voz** (mantén Espacio o el botón).
- Responde la segunda **por escrito**.
- Señala las **latencias reales** al pie: STT, primera oración del LLM y TTS.

> "Las preguntas las ordenó el planificador según las brechas. Si una respuesta es corta o no toca los conceptos clave, el reclutador repregunta una vez."

## 5. Resultados (45 s)

- Puntaje por competencia.
- Despliega una pregunta: qué estuvo bien, qué faltó y la respuesta modelo.
- Plan para cerrar brechas.

> "La evaluación del LLM solo cuenta conceptos que de verdad aparecen en la respuesta; el puntaje lo agrega el sistema experto."

## Plan B

1. **Falla el micrófono:** responde todo por escrito. Es una función del sistema, no un parche.
2. **Falla la GPU u Ollama:** reinicia con `AI_MODE=mock` en `.env` y `make run`. **Di en voz alta que es el modo simulado** (la interfaz también lo indica).

## Preguntas probables

- **¿Por qué no deja que el LLM dé el porcentaje?** Porque no es reproducible ni explicable. Las reglas sí, y cada conclusión tiene su regla, sus hechos y su evidencia.
- **¿Qué pasa si el LLM alucina?** Las citas del CV y de la vacante se verifican contra el texto original; lo que no aparece se descarta.
- **¿Y con una vacante que no está en el catálogo?** R05 evalúa los términos fuera del catálogo buscando una cita literal en el CV.
- **¿Dónde quedan mis datos?** Solo en memoria del servidor local, nunca en disco ni en logs; se borran con «Borrar mis datos ahora» o tras 2 horas.
