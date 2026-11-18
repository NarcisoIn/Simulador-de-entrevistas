# Contrato de API

Fuente de verdad de los tipos: `backend/app/modelos.py`. Este documento fija rutas, errores, protocolo WebSocket y la API pública del sistema experto. Solo lo cambia el agente principal. **Donde §5–§6 de `01_ARQUITECTURA_SE.md` difieran, manda este documento.**

## 0. Convenciones

- Base REST: `/api`. Sesión: UUID4 en la ruta. JSON en UTF-8; campos en español y snake_case. Excepción documentada: los mensajes WS usan `type`/`text` (heredado del prototipo); el NDJSON usa `tipo`.
- Todo error 4xx/5xx: `{"detail": {"codigo": "<snake_case>", "mensaje": "<texto para el usuario, es-MX>"}}` (`ErrorApi`). Nunca trazas. Hay un handler de `RequestValidationError` que mapea los 422 de Pydantic a este formato (`vacante_larga`, `entrada_invalida`).
- Sesión inexistente o caducada: `404 sesion_no_encontrada` en todas las rutas con `{id}`.
- Servidor en `127.0.0.1:8000`, con `TrustedHostMiddleware` (`localhost`, `127.0.0.1`) contra DNS rebinding. CORS solo `CORS_ORIGINS` (dev: `http://localhost:4321`). En `make run`, mismo origen.
- Privacidad: el CV se lee de `request.stream()` con tope de `MAX_UPLOAD_MB` aplicado mientras se lee (no `UploadFile`, que pasa a disco a partir de 1 MB). `PerfilCV.texto`, `RespuestaRegistrada.texto` no se imprimen (`repr=False`) y nunca van a logs. `ArchivoInfo.nombre` = basename, máximo 120 caracteres.

## 1. REST

| Método y ruta | Entrada | 2xx | Errores (`codigo`) |
|---|---|---|---|
| `GET /api/salud` | — | `Salud` | — |
| `POST /api/sesiones` | — | `201 SesionCreada` | — |
| `GET /api/sesiones/{id}` | — | `EstadoSesion` | 404 |
| `DELETE /api/sesiones/{id}` | — | `204` | — (idempotente) |
| `POST /api/sesiones/{id}/cv` | multipart `archivo` (.pdf/.txt, ≤ 5 MB, ≤ 10 páginas) | `CandidatoResumen` | 413 `archivo_grande`; 415 `tipo_no_soportado` (extensión o magic bytes); 422 `pdf_sin_texto`, `pdf_cifrado`, `pdf_invalido`, `demasiadas_paginas`, `texto_vacio`; 409 `entrevista_activa`; 503 `llm_no_disponible` |
| `POST /api/sesiones/{id}/vacante` | `VacanteEntrada {texto}` (≤ 8000) | `VacanteResumen` | 422 `vacante_corta` (< 50), `vacante_larga`; 409 `entrevista_activa`; 503 |
| `POST /api/sesiones/{id}/ejemplo` | — | `Ejemplo` | 409 `entrevista_activa` |
| `POST /api/sesiones/{id}/diagnostico` | — | `Diagnostico` (incluye `plan`) | 409 `falta_cv`, `falta_vacante`, `vacante_insuficiente`, `entrevista_activa` |
| `GET /api/sesiones/{id}/diagnostico` | — | `Diagnostico` | 409 `sin_diagnostico` |
| `POST /api/sesiones/{id}/evaluacion` | — | `application/x-ndjson`: `EvaluacionProgreso`… y al final `EvaluacionFin` (o `EvaluacionError`) | 409 `sin_respuestas`, `entrevista_activa`, `evaluacion_en_curso` |
| `GET /api/sesiones/{id}/resultados` | — | `Resultados` (caché) | 409 `sin_resultados` |

Reglas:

- **Vacante:** 50–299 caracteres ⇒ 200 con `suficiente=false` (la UI muestra "Agrega más detalle…"). `suficiente` = ≥ 300 caracteres y ≥ 3 requisitos. Caché por sha256 del texto en la sesión: el mismo texto no vuelve a llamar al LLM. Una sola extracción en vuelo por sesión: si llega otra, la anterior se descarta al terminar (gana la última).
- **CV después de la vacante:** `CandidatoResumen.vacante` trae la vacante guardada recalculada solo con el SE (`vista_previa` y `avisos`), sin LLM.
- **`vista_previa`:** `sin_cv` si aún no hay CV; si lo hay, `cumple` (cubierto/inferido), `parcial`, `falta` (omisión).
- **Avisos:** `CandidatoResumen.avisos` = solo del CV (p. ej. extracción parcial). Los que comparan CV y vacante van en `VacanteResumen.avisos`; la UI los pinta en la tarjeta del CV.
- **Invalidación:** subir otro CV, otra vacante o recalcular el diagnóstico borra diagnóstico, plan, respuestas y resultados (los `pregunta_id` cambian). Con entrevista activa ⇒ 409.
- **Diagnóstico:** determinista (mismo CV + vacante ⇒ mismo `porcentaje`; extracción con `temperature=0`). `resumen` del LLM (`resumen_origen="llm"`) o plantilla.
- **Evaluación NDJSON:** `total` = preguntas con al menos una respuesta. Si ya hay caché, el POST devuelve directamente la línea `resultado`. Si el LLM falla en una pregunta, se usa `se.evaluacion_simulada` (`evaluacion_origen="simulada"`) y sigue.
- `Ejemplo.texto_vacante` rellena el textarea; el CV de ejemplo es el ficticio de Rodrigo Mendoza Ramos.

### Ejemplos

```json
// POST /api/sesiones/{id}/cv  → 200
{"archivo": {"nombre": "cv_rodrigo.pdf", "tamano_kb": 84, "paginas": 2, "paginas_con_texto": 2, "paginas_con_texto_pct": 100},
 "nombre": "Rodrigo Mendoza Ramos",
 "formacion": {"carrera": "Ingeniería en Sistemas Computacionales", "institucion": "TecNM", "estatus": "pasante", "anio_egreso": 2026},
 "habilidades": [{"termino": "FastAPI", "competencia_id": "fastapi", "evidencia": "Desarrollo de APIs RESTful con FastAPI y PostgreSQL."}],
 "avisos": [], "extraccion_parcial": false, "vacante": null}

// 415
{"detail": {"codigo": "tipo_no_soportado", "mensaje": "Solo se aceptan archivos PDF o TXT."}}

// POST /api/sesiones/{id}/evaluacion  (NDJSON)
{"tipo":"progreso","actual":1,"total":3}
{"tipo":"progreso","actual":2,"total":3}
{"tipo":"progreso","actual":3,"total":3}
{"tipo":"resultado","datos":{ "encabezado": {…}, "compatibilidad": {…}, … }}
```

## 2. WebSocket `/ws/sesiones/{id}/entrevista`

**Antes de `accept()`:** `Origin` debe estar en la lista permitida (`http://localhost:8000`, `http://127.0.0.1:8000` y `CORS_ORIGINS`); si no, cierre `1008`. Sesión inexistente: `4404`. Sin diagnóstico: `4409`. Ya hay otro socket activo en la sesión: `4429`. Tamaño máximo de frame (`ws_max_size`) = `MAX_AUDIO_MB`.

**Cliente → servidor:** `{"type":"start","modo":"nueva"|"reanudar"}` · frame binario (webm/ogg, ≤ `MAX_AUDIO_MB` y ≤ `MAX_AUDIO_S`=120 s) · `{"type":"text_answer","text":"…"}` (1–2000) · `{"type":"end"}`.

**Servidor → cliente:** modelos `Ws*` de `modelos.py`.

### Secuencia normal

```
C: {"type":"start","modo":"nueva"}
S: {"type":"sesion","total":8,"modo":"real","modelo":"qwen2.5:7b","candidato":"…","puesto":"…","empresa":"…","indice_inicial":1}   ← t=0
S: {"type":"pregunta","indice":1,"total":8,"id":"Q01-FASTAPI","competencia":"FastAPI","guia":"…","pregunta_semilla":"…","es_repregunta":false}
S: {"type":"estado","valor":"pensando"}
S: {"type":"estado","valor":"reclutador_hablando"}                       ← con la 1.ª oración lista
S: {"type":"texto_reclutador","seq":1,"texto":"Hola, soy…","t":1.6,"con_audio":true}   S: <WAV>
S: {"type":"texto_reclutador","seq":2,"texto":"¿Cómo…?","t":3.0,"con_audio":true}      S: <WAV>
S: {"type":"latencias","stt_s":null,"llm_primera_oracion_s":1.4,"tts_s":0.3}
S: {"type":"fin_turno"}                                                  ← cliente: "esperando respuesta"
C: <audio binario>
S: {"type":"estado","valor":"transcribiendo"}
S: {"type":"transcripcion","texto":"…","t":41.0,"duracion_s":22.5,"origen":"voz"}
S: {"type":"estado","valor":"pensando"}                                  ← decide repregunta o siguiente
S: {"type":"pregunta", …}   (repregunta: mismo indice e id, es_repregunta=true)
S: … texto_reclutador/WAV … latencias (stt_s con valor) … fin_turno
…
(tras la N-ésima respuesta) S: estado pensando → texto_reclutador de cierre (1 oración) + WAV
S: {"type":"fin_entrevista","motivo":"completada","respondidas":8}      ← y cierre 1000
```

Reglas:

1. **`start`.** `nueva` borra respuestas y resultados previos de la sesión ("Repetir entrevista"). `reanudar` sigue desde la primera pregunta sin respuesta y conserva el t=0 original; si ya no quedan, responde `fin_entrevista` (`completada`). Sin entrevista previa, ambos modos son iguales. Un segundo `start` en el mismo socket ⇒ `error ya_iniciada` (`sigue_fin_turno=false`).
2. **Emparejar texto y audio.** Cada `texto_reclutador` con `con_audio=true` va seguido de exactamente un frame binario WAV (mono PCM 16 bit; en mock, 300 ms de silencio). Con `con_audio=false` (falló el TTS de esa oración) no hay frame.
3. **Texto por escrito.** `text_answer` funciona igual que el audio, pero sin `transcribiendo`. La `transcripcion` hace eco con `origen:"texto"` y `duracion_s:null`, y `latencias.stt_s` es `null`.
4. **Adelantarse.** Audio o texto recibidos mientras el reclutador habla o mientras el servidor espera la respuesta se aceptan. El servidor cancela el turno en curso: cierra el stream de Ollama, libera el candado en `finally` y deja de mandar oraciones. Después manda `estado: transcribiendo` (o `pensando`). El cliente detiene la reproducción en cuanto recibe cualquier `estado` distinto de `reclutador_hablando`. `RespuestaRegistrada.texto_reclutador` guarda solo las oraciones ya enviadas.
5. **Mensajes fuera de tiempo.** Audio o texto recibidos durante `transcribiendo` o `pensando` ⇒ `error ocupado` con `sigue_fin_turno=false`. El estado del servidor no cambia.
6. **Errores del turno.** Fallos de STT, del LLM o de un audio vacío o demasiado grande ⇒ `error` con `sigue_fin_turno=true`, seguido de `fin_turno`. Los códigos son `sin_voz`, `audio_grande`, `audio_largo`, `stt_fallo`, `llm_no_disponible`, `interno` y `texto_invalido`.
   - Si el LLM falla al formular una pregunta, el servidor habla la `pregunta_semilla` (si el TTS funciona) y no manda error.
7. **`end`.** Se acepta en cualquier estado. Cancela el turno, responde `fin_entrevista` con `motivo:"terminada_por_usuario"` y cierra con 1000. Las respuestas dadas se conservan para evaluar.
   - Si `respondidas=0`, el cliente no muestra "Ver resultados" y ofrece volver a empezar.
8. **Desconexión.** Si el socket se cierra sin `end`, la entrevista queda `interrumpida`: se libera el socket activo (no hay 4429 fantasma) y se conservan las respuestas. Al recargar, el cliente consulta `GET /api/sesiones/{id}`. Si la entrevista está `interrumpida`, ofrece continuar (`start reanudar`); si está `terminada`, ofrece ver resultados o repetir.
9. **Repregunta.** Hay como máximo una por pregunta (`se.necesita_repregunta`).
10. **Fin.** Tras `fin_entrevista`, el cliente termina de reproducir el WAV de cierre antes de navegar automáticamente (2 s después de que acaba el audio).
11. **Bloqueo.** STT y TTS corren en hilos (`asyncio.to_thread`) para no bloquear el ping del WS. Hay un candado global de inferencia para Ollama.
12. **Registro.** Cada respuesta se guarda como `RespuestaRegistrada`, solo en memoria.

## 3. API pública del sistema experto (`backend/app/se/__init__.py`)

Es Python puro, determinista y sin E/S, salvo la lectura del YAML al importar. `BaseConocimiento`, `Competencia` y `Area` son modelos Pydantic internos de `se/base_conocimiento.py`. La API la consume `api-voz`; mientras no exista, `api-voz` usa stubs con estas firmas.

```python
from app.modelos import *

# Base de conocimientos
def kb() -> BaseConocimiento                      # cargada y validada al importar
#   .competencias: dict[str, Competencia]; .areas: dict[str, Area]; .proyecto (rúbrica especial)
#   Competencia: id, nombre, area, peso_base, aliases, alias_estrictos, implica, relacionadas,
#                conceptos_clave[{id, texto, aliases}], preguntas_semilla, guia,
#                consejo_entrevista{titulo, texto}, plan_brecha{accion, mini_proyecto}

# Adquisición de hechos
def normalizar(texto: str) -> str
def barrer_alias(texto: str) -> list[Habilidad]                          # origen="alias", con evidencia
def construir_perfil(texto_cv: str, ext: ExtraccionCV | None) -> PerfilCV  # verifica citas, normaliza, fusiona
def resumir_vacante(texto: str, ext: ExtraccionVacante | None, perfil: PerfilCV | None) -> VacanteResumen
#   ext=None ⇒ requisitos por barrido de alias + heurística de "deseable". Ids REQ01…
#   Calcula referencia "VAC-{AAAA}-{sha256[:6]}", caracteres, suficiente, vista_previa y avisos.
def terminos_whisper(perfil: PerfilCV | None, vacante: VacanteResumen | None) -> list[str]

# Inferencia
def diagnosticar(perfil: PerfilCV, vacante: VacanteResumen, *, fecha: str, archivo_cv: str,
                 n_preguntas: int) -> Diagnostico
#   resumen = plantilla (resumen_origen="plantilla"); la API lo puede sustituir por el del LLM.
#   Incluye plan = planificar(...) y candidato = perfil.nombre.
def planificar(conclusiones: list[Conclusion], perfil: PerfilCV, n: int) -> PlanEntrevista
def necesita_repregunta(respuesta: str, pregunta: PreguntaPlan) -> bool

# Evaluación
def conceptos_por_alias(texto: str, pregunta: PreguntaPlan) -> list[str]     # ids
def evaluacion_simulada(texto: str, pregunta: PreguntaPlan) -> EvaluacionLLM  # mock y respaldo
def metricas_habla(respuestas: list[RespuestaRegistrada], plan: PlanEntrevista) -> Habla | None
def agregar_evaluacion(diagnostico: Diagnostico, perfil: PerfilCV,
                       respuestas: list[RespuestaRegistrada],
                       evaluaciones: dict[str, tuple[EvaluacionLLM, Literal["llm", "simulada"]]],
                       *, duracion_min: int) -> Resultados
#   evaluaciones: por pregunta_id; clave ausente = sin respuesta (puntaje 0, "Insuficiente",
#   evaluacion_origen="ninguna"). La API garantiza una evaluación (LLM o simulada) por pregunta respondida.
#   desempeno.resumen = plantilla (resumen_origen="plantilla"); la API puede sustituirlo por el del LLM.
def resumen_plantilla_diagnostico(d: Diagnostico) -> str
```

Convenciones del SE:

- **Pregunta abierta final.** Si `n ≥ 5`, la última pregunta usa `competencia_id="proyecto"`, `area_id=None` y `objetivo="proyecto"`. Su rúbrica vive en la clave `proyecto` del YAML, que no es una competencia catalogada para R01–R03, y alimenta "Comunicación técnica".
- **Repregunta.** Las `RespuestaRegistrada` de la misma `pregunta_id` (respuesta y repregunta) se concatenan para evaluarlas. `PreguntaResultado.repregunta` guarda el texto de la repregunta.
- **Comunicación técnica.** El área `comunicacion` es la última fila de `Resultados.areas`. Si `habla=None`, se calcula solo con la especificidad: `100 · especificidad_prom/2`.
- **Longitudes.** Las respuestas se recortan a 2000 caracteres antes del LLM. El CV se recorta a 12 000 y la vacante a 8 000.

## 4. Configuración

Ver `.env.example` (§11 de `01_ARQUITECTURA_SE.md`), más:

- `MAX_AUDIO_S=120`.
- `OLLAMA_NUM_PREDICT_EXTRACCION=1500`, para que la extracción no supere su timeout.

Ollama se lanza con estas variables, porque en esta máquina no corre como servicio de systemd:

```fish
OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve
```

`modelo_en_gpu` vale verdadero cuando `size_vram == size`, según `GET /api/ps` de Ollama.
