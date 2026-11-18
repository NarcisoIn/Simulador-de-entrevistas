# Mapeo al temario (ISIC-2010-224, SCC-1012)

Relación entre cada componente del simulador y los temas de Inteligencia Artificial. La numeración puede variar según la versión del programa del campus.

| Componente del MVP | Tema del temario | Código |
|---|---|---|
| Sistema completo: base de conocimientos, motor, explicación e interfaz | 5.6 Sistemas expertos; 1.3.4 | `backend/app/se/__init__.py` (API pública), `backend/app/se/inferencia.py` (orquesta el diagnóstico) |
| Reglas SI–ENTONCES R01–R10 (conocimiento de diagnóstico) | 4.1, 4.2 | `backend/app/se/reglas.py` |
| Hechos y memoria de trabajo | 4.3 | `backend/app/se/hechos.py` |
| Mecanismo de control: encadenamiento hacia adelante, agenda por prioridad, refracción y punto fijo | 4.3 | `backend/app/se/motor.py` (`ejecutar`) |
| Adquisición de hechos del CV y la vacante | 4.3 | `backend/app/se/perfil.py`, `backend/app/se/vacante.py` |
| Base de conocimientos editable (YAML) y su validación | 4.4 Ciclo de vida de un sistema de producción | `backend/app/se/conocimiento/competencias.yaml`, `backend/app/se/base_conocimiento.py`, `backend/tests/se/test_catalogo.py` |
| Ontología de 108 competencias con relaciones `implica` y `relacionadas` | 3.1 Sistemas basados en conocimiento; 3.3 Redes semánticas | `competencias.yaml`; inferencia por la red en R02 y R03 (`reglas.py`) |
| Factores de certeza y su combinación (MYCIN) | 3.5 Razonamiento con incertidumbre | `backend/app/se/motor.py` (`combinar_fc`), R07 en `reglas.py` |
| Etiquetas difusas trapezoidales (Baja/Moderada/Alta; Sólido/En desarrollo/Por reforzar) | 3.5.4 Lógica difusa; 5.4 | `backend/app/se/difuso.py` |
| Módulo de explicación ("Cómo se calculó") | 5.6 | `backend/app/se/explicacion.py`, `PasoTraza` en `motor.py`; vista en `frontend/src/scripts/diagnostico.ts` |
| Verificación de evidencia (antialucinación del LLM) | 5.6; 5.5 | `backend/app/se/evidencia.py` |
| Normalización y barrido por alias | 5.5 Procesamiento de lenguaje natural | `backend/app/se/normalizador.py` |
| Extracción estructurada del CV y la vacante con LLM (JSON Schema) | 5.5; 1.3.1 | `backend/app/ia/llm.py`, `backend/app/ia/prompts.py` |
| Voz a texto (faster-whisper) y texto a voz (Kokoro / Piper) | 5.5 | `backend/app/voz/stt.py`, `backend/app/voz/tts.py` |
| LLM basado en transformers (qwen2.5:7b) | 5.2 Redes neuronales (desarrollos actuales) | `backend/app/ia/llm.py`; elección en `docs/adr/0002-modelo-llm.md` |
| Planificador de la entrevista: orden por prioridad con restricciones (sin repetir competencia, pregunta final de proyecto si n ≥ 5) | 1.5 Heurística; 2.4 Satisfacción de restricciones | `backend/app/se/planificador.py` |
| Reclutador como agente: percibe la respuesta, decide (repregunta o siguiente) y actúa (habla) | 1.4 Modelos de agente inteligente | `backend/app/api/ws.py` (`on_respuesta`), `necesita_repregunta` en `backend/app/se/evaluacion.py` |
| Evaluación de respuestas y agregación por competencia | 5.6 | `backend/app/se/evaluacion.py` |
| Métricas de habla (ritmo, muletillas, pausas) | 5.5 | `backend/app/se/habla.py` |

## Las 10 reglas

| Regla | Nombre | Prioridad | Qué concluye |
|---|---|---|---|
| R01 | Evidencia directa | 100 | El CV menciona la competencia con una cita verificada |
| R02 | Implicación semántica | 90 | Una competencia del CV implica la requerida (FastAPI → Python) |
| R03 | Competencia transferible | 60 | Una competencia relacionada aporta evidencia parcial |
| R04 | Formación afín | 90 | La carrera cumple el requisito de formación |
| R05 | Requisito no catalogado | 80 | Busca en el CV un término que no está en la ontología |
| R06 | Experiencia por proyectos | 70 | Los proyectos del CV cuentan como experiencia |
| R07 | Combinación de evidencias | 50 | Combina los FC de varias reglas: FC = FC₁ + FC₂·(1 − FC₁) |
| R08 | Omisión | 40 | El requisito no tiene evidencia: brecha |
| R09 | Consejos para la entrevista | 20 | Elige los 3 consejos más prioritarios |
| R10 | Dictamen | 10 | Apta, Apta con brechas o Con brechas críticas |

Cada regla tiene su prueba en `backend/tests/se/test_reglas.py`.

## Decisiones que difieren de las tablas de `01_ARQUITECTURA_SE.md` §3.5

Para la defensa. Están documentadas en `reglas.py`.

1. **R04:** una carrera "cercana" vale 0.6 aunque la vacante acepte pasantes; la tabla dice 1.0. Aceptar pasantes habla del avance en la carrera, no de qué tan afín es.
2. **R10:** compatibilidad Alta con 1 obligatorio faltante da "Apta"; la tabla solo define Alta con 0 faltantes.
3. **"Cubierto":** R04 y R05 también cuentan como evidencia directa, no solo R01, porque ambas exigen una cita literal del CV.
