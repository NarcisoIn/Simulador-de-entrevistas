# ADR 0001. Sistema experto híbrido (reglas + LLM como capa de PLN)

- Estado: aceptada (2026-11-17)

## Contexto
El proyecto integrador de SCC-1012 debe demostrar temas de la Unidad 4 (sistemas de producción) y 5.5/5.6 (PLN y sistemas expertos). Un porcentaje de compatibilidad "inventado" por un LLM no es reproducible ni explicable, y el LLM local de 7B alucina habilidades.

## Decisión
- El **sistema experto** (`backend/app/se/`, Python puro) decide todo lo numérico: base de conocimientos YAML (red semántica `implica`/`relacionadas`), motor propio con encadenamiento hacia adelante, agenda por prioridad y refracción, reglas R01–R10, factores de certeza MYCIN, etiquetas difusas trapezoidales, módulo de explicación y planificador de la entrevista.
- El **LLM** (`qwen2.5:7b` vía Ollama) solo hace PLN: extrae hechos con JSON Schema y `temperature=0`, conversa como reclutador y califica respuestas contra una rúbrica cerrada.
- Antialucinación: toda cita del LLM se verifica contra el CV (`rapidfuzz.partial_ratio ≥ 90`); si no está, el hecho se descarta.
- Motor propio en lugar de `experta` (sin mantenimiento, rota en Python ≥ 3.10) y porque es más fácil de defender.

## Consecuencias
- Mismo CV + misma vacante ⇒ mismo porcentaje. Cada conclusión trae regla, hechos, FC y evidencia.
- Cobertura limitada a la base de conocimientos (≥ 35 competencias); lo no catalogado solo cuenta por R05 (aparición literal).
- Hay que mantener el YAML (ciclo de vida 4.4): validación Pydantic + pruebas.
