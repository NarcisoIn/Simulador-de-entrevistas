# Especificación de pantallas

Fuente visual: `docs/design/DESIGN.md` y las capturas de `docs/design/pantallas/`. Cuando este documento y una captura no coincidan, **este documento gana** solo en los puntos de §9 (texto honesto) y en los estados nuevos marcados con **[NUEVO]**. Todo lo demás se copia de las capturas.

## 1. Cómo resolver las diferencias dentro de `DESIGN.md`

El frontmatter (tokens tipo Material) y la prosa no coinciden del todo. Regla:

| Elemento | Valor a usar |
|---|---|
| Fondo de página | `surface` `#F5FBF7`, que es lo que se ve en las capturas |
| Paneles y tarjetas | `#FFFFFF`, borde de 1 px `#D5D9D2`, radio de 10 px, padding de 24 px, **sin sombras** (aunque las capturas móviles muestren alguna) |
| Superficie sutil (chips, cajas de cita, barras de herramientas) | `#EAECE7` (prosa); en cajas internas, `surface-container-low` `#EFF5F1` |
| Botón primario, enlaces, foco y barras de progreso | `#2D5D6C`; *hover* `#234955`; activo `#1B3943`; texto blanco |
| Tinta | `#1C2220` principal y `#59625D` secundaria |
| Borde de inputs y controles | `#8C948E` |
| Estados | éxito `#3A6F4E` (fondo `#EBF3EE`), advertencia `#8A5E14` (fondo `#F9F4EB`), error `#A13A32` (fondo `#F9ECEB`) |
| Tipografía | Títulos en Lexend 600; texto en Source Sans 3; metadatos y código en JetBrains Mono. Instálalas con `@fontsource/*` para que funcionen **sin internet** |
| Mayúsculas | Prohibidas en títulos. Permitidas **solo** en etiquetas de metadatos en mono pequeñas, como en las capturas ("FASE 1 · …", "CANDIDATO", "HABILIDADES DETECTADAS…") |
| Iconos | De trazo, con 1.5 px (Lucide), siempre acompañados de texto |
| Contenedor | En Analizar, Diagnóstico y Resultados, máximo de 1380 px centrado con márgenes de 32 px. En la entrevista, ancho completo con márgenes de 32 px. En móvil, márgenes de 16 px |

Las capturas de escritorio están exportadas a una escala mayor que 1×. Usa los **tamaños de los tokens** (headline-xl 32 px, etc.), no midas píxeles en la imagen.

## 2. Índice de capturas

| Archivo | Pantalla | Estado |
|---|---|---|
| `01-analizar-desktop.png` | Paso 1 · Analizar | CV cargado y vacante pegada |
| `02-analizar-movil.png` | Paso 1 · Analizar (móvil) | Igual |
| `03-diagnostico-desktop.png` | Diagnóstico | Resultado |
| `04-diagnostico-movil.png` | Diagnóstico (móvil) | Resultado |
| `05-entrevista-desktop-reclutador-sin-microfono.png` | Entrevista | Reclutador hablando + alerta de micrófono bloqueado |
| `06-entrevista-desktop-grabando.png` | Entrevista | Grabando la respuesta |
| `07-entrevista-desktop-transcribiendo.png` | Entrevista | Transcribiendo |
| `08-entrevista-desktop-pensando.png` | Entrevista | El reclutador está pensando |
| `09-entrevista-movil-reclutador.png` | Entrevista (móvil) | Reclutador hablando |
| `10-entrevista-movil-grabando.png` | Entrevista (móvil) | Grabando |
| `11-entrevista-movil-transcripcion.png` | Entrevista (móvil) | Hoja inferior con la transcripción |
| `12-resultados-desktop.png` | Resultados | Con una pregunta desplegada |
| `13-resultados-movil.png` | Resultados (móvil) | Igual |

## 3. Componentes compartidos

- **Header (escritorio):**
  - Izquierda: "Simulador de Entrevistas" y el chip mono "Herramienta de preparación técnica".
  - Centro: *stepper* "1. Analizar / 2. Entrevista / 3. Resultados". El paso activo va subrayado en `#2D5D6C` con `aria-current="step"`. Solo son enlaces los pasos ya alcanzados en la sesión. El diagnóstico cuenta como paso 1.
  - Derecha: "Acerca de" y "Modo oscuro" (solo si se implementa). **Sin avatar**: no hay cuentas de usuario.
- **Header (móvil):**
  - Flecha de regreso, título de la pantalla y menú de tres puntos ("Acerca de", "Privacidad local", "Reiniciar sesión").
  - Debajo, la etiqueta del paso y una barra de progreso por segmentos.
- **Subbarra de contexto:** franja `#EFF5F1` con metadatos en mono. Se usa en Diagnóstico y en la Entrevista.
- **Footer:** "Herramienta académica de código abierto para egresados de computación e informática en México. Tus datos no se guardan." y los enlaces "Guía de preparación" (abre "Acerca de") y "Privacidad local" (abre un modal).
- **Átomos:** `Tarjeta`, `EncabezadoSeccion` (con el número en cuadro `#2D5D6C`), `Chip` (neutro, éxito, advertencia, error), `ChipEstado` (punto + texto mono), `Boton` (primario, secundario, terciario, peligro con contorno), `BarraProgreso`, `Kbd`, `Cita` (caja con borde y mono), `Acordeon`, `Alerta`, `Modal` (velo `#1C2220` al 40 %, sin desenfoque).
- **Franja de modo simulado [NUEVO]:** fija arriba cuando `ai_mode = "mock"`, con el texto "Modo simulado: las respuestas no vienen de un modelo de IA".

## 4. Paso 1 · Analizar (`/`, capturas 01 y 02)

| Zona | Contenido y origen de los datos | Comportamiento |
|---|---|---|
| Encabezado | Eyebrow "FASE 1 · EXTRACCIÓN Y COINCIDENCIA DE PERFIL", H1 "Compara tu perfil con una vacante real" y el párrafo de la captura | Al cargar se crea la sesión (`POST /api/sesiones`) y se guarda en `sessionStorage` |
| Caja "Puesto objetivo / Mercado" | `vacante.puesto` y `vacante.ubicacion` o `modalidad` | Antes de tener la vacante dice "Por detectar" en la tinta secundaria |
| 1 · Sube tu CV | **Vacío [NUEVO]:** zona de arrastre grande ("Arrastra tu CV aquí o selecciónalo", "PDF o TXT, límite 5 MB") y el botón terciario "Usar ejemplo". **Cargado:** tarjeta de archivo (nombre, KB, páginas, "Cambiar archivo"), "● Cargado correctamente" y "Texto en n de n páginas" | Mientras se sube y extrae: estado "Leyendo tu CV…" con esqueleto. Los errores 413, 415 y 422 se muestran como alerta dentro de la tarjeta con el mensaje del backend |
| Resumen detectado del candidato | Nombre, formación, institución (mono a la derecha) y chips de `habilidades` | El aviso de la caja (ⓘ) sale de `avisos` y aparece **solo** si ya hay vacante |
| Zona "Arrastra una nueva versión aquí" | Igual que en la captura | Reemplaza el CV y recalcula |
| 2 · Requisitos de la vacante | Selector "Pegar texto / Usar enlace": **mostrar "Usar enlace" solo si se implementa la P2**. Textarea mono y la etiqueta de la captura | Se detecta al pegar o al salir del campo (*debounce* de 1.2 s) con `POST …/vacante`. Contador "N caracteres". Con menos de 300 caracteres: aviso "Agrega más detalle para un análisis confiable"; con 300 o más y `suficiente`: "● Información suficiente para un análisis confiable". Botón "Limpiar texto" |
| Criterios técnicos identificados | Rejilla de 3 columnas (escritorio) o chips (móvil): `termino (Deseable)`. Icono por `vista_previa`: check en éxito si cumple, triángulo en advertencia si es parcial o falta, punto neutro si aún no hay CV | Mientras detecta: "Detectando requisitos…" |
| Aviso de privacidad | **Texto corregido** (§9) | — |
| Barra de acciones | Primario "Analizar compatibilidad →", secundario "Restablecer formulario" y, a la derecha, "Paso 1 de 3 ▬ Siguiente: entrevista por voz" | El primario se habilita con CV y vacante suficiente. Al hacer clic: `POST …/diagnostico`, estado "Analizando…" y luego ir a `/diagnostico` |

En móvil (02) todo se apila; los botones van a lo ancho y quedan al final. La tarjeta "Diagnóstico asistido" con imagen **se omite**, porque no hay imagen.

## 5. Diagnóstico (`/diagnostico`, capturas 03 y 04)

| Zona | Datos |
|---|---|
| Subbarra | "Fase 1 · Diagnóstico de compatibilidad curricular", la fecha de hoy (`fecha`, formato "17 de noviembre de 2026") y `archivo_cv` |
| Título | `vacante.puesto`, chip "Referencia: {vacante.referencia}" y subtítulo con empresa, modalidad y ubicación |
| Tarjeta de compatibilidad | "COMPATIBILIDAD" en mono, **`{porcentaje} %`**, "Compatibilidad técnica estimada", barra, y los chips de etiqueta difusa y dictamen (como "Moderada / Apta" de la captura móvil). A la derecha, la caja con `resumen` |
| **Cómo se calculó [NUEVO, obligatorio]** | Acordeón cerrado debajo de la tarjeta. Cada `PasoTraza` es una fila: regla en mono (R02), nombre, "SI … ENTONCES …" y FC. Al final, `formula` con los números sustituidos y los grados difusos. Es la pieza clave para defender el sistema experto |
| Lo que ya cumples | Chip con la cantidad ("4 requisitos"). Cada `Conclusion` muestra título, chip ("Cubierto" o "Inferido"), "Evidencia textual en CV:" y la `Cita` mono con la evidencia. En las inferidas, una línea con la `explicacion` |
| Lo que falta en tu CV | Chip con la cantidad ("3 omisiones"). Título, chip (Obligatorio en error, Deseable neutro, Parcial en advertencia) y la `explicacion` |
| Qué puedes hacer durante la entrevista | Los 3 `consejos` en tarjetas numeradas (el orden sí es una prioridad, así que la numeración procede). En móvil van en acordeón |
| Barra de acciones | "✓ Paso 1 de 3 completado · Siguiente: entrevista por voz", secundario "Analizar otra vacante" (hace `DELETE` de la sesión y vuelve a `/`) y primario "Iniciar entrevista por voz →" |

Si alguien entra sin sesión o sin diagnóstico, se le redirige a `/`.

## 6. Entrevista (`/entrevista`, capturas 05 a 11)

### 6.1 Distribución (escritorio)

- **Subbarra:**
  - Izquierda: "Pregunta {i} de {N}", "⏱ mm:ss" (tiempo desde el inicio) y "Puesto: {puesto} · {empresa}".
  - Derecha: "Repetir audio" (secundario) y "Terminar entrevista" (peligro con contorno).
- **Tarjeta principal** (aproximadamente el 65 % del ancho):
  - Chip de estado y, a la derecha, "ID: {pregunta.id}" en mono.
  - El texto de la pregunta: Lexend 600, unos 28 px, con un máximo de 72 caracteres por línea.
  - La caja "Guía técnica recomendada" con `pregunta.guia`.
  - Un divisor y la zona del micrófono.
- **Panel "Transcripción en vivo"** (aproximadamente el 35 %):
  - Un botón para colapsarlo.
  - Turnos con borde izquierdo (gris para el reclutador, `#2D5D6C` para el candidato), nombre y hora relativa en mono; el turno actual lleva un punto.
  - Pie en mono: "Latencia STT: {stt_s} s" y "Modelo: {modelo}" (de `/api/salud`).

### 6.2 Estados (todos obligatorios)

| Estado | Chip | Micrófono | Textos bajo el micrófono | Atajos |
|---|---|---|---|---|
| **Preparando [NUEVO]** | — | Oculto | Tarjeta "Listo para comenzar": comprueba el micrófono y lleva el botón primario "Comenzar entrevista" | — |
| Reclutador hablando (05) | "● Reclutador hablando" | Habilitado (puede adelantarse) | "Mantén presionado para responder" / "o mantén presionada la barra espaciadora (Espacio)" | Todos |
| Esperando respuesta | "● Esperando tu respuesta" | Igual | Igual | Todos |
| Grabando (06) | "● Esperando tu respuesta" | Rojo `#A13A32` con anillo; onda roja que sigue el nivel real | "● 00:23" en rojo, "Escuchando… suelta para enviar tu respuesta", "o suelta la barra espaciadora (Espacio)" | [Espacio] en rojo "Grabando…"; R deshabilitado |
| Transcribiendo (07) | "● Procesando audio" | Deshabilitado, con contorno | Indicador de carga "Transcribiendo tu respuesta…" y "El procesamiento local tomará unos instantes" | Solo T |
| Pensando (08) | "● Pensando…" | Deshabilitado, con icono de micrófono tachado | "Espera tu turno" y "El reclutador está preparando la siguiente pregunta" | R y T |
| Sin micrófono (05, alerta) | — | Deshabilitado | Alerta roja arriba con "Reintentar permiso". **La respuesta por texto queda disponible** | — |
| **Terminada [NUEVO]** | — | Oculto | "Entrevista terminada" y el primario "Ver resultados" (navega solo a los 2 s) | — |

- **Por qué existe "Preparando":** el navegador exige un gesto del usuario para reproducir audio y pedir el micrófono. El botón "Comenzar entrevista" hace las dos cosas.
- **Respuesta por texto [NUEVO, P0]:** enlace terciario "Responder por escrito" debajo de los atajos, en los estados de reclutador hablando, esperando respuesta y sin micrófono. Abre un textarea con "Enviar respuesta".
- **Atajos:**
  - `Espacio` (mantener): hablar. `R`: repetir el último audio del reclutador. `T`: mostrar u ocultar la transcripción.
  - No se activan mientras el foco está en un campo de texto.
- **"Repetir audio":** reproduce los `AudioBuffer` del último turno del reclutador, guardados en el cliente.
- **Texto de la pregunta en la tarjeta:** desde la primera oración que contiene "¿" hasta el final del turno. La reacción completa queda en la transcripción. Los términos técnicos que coincidan con alias de la base de conocimientos se pueden envolver en `<code>` (construyendo nodos con `textContent`, nunca HTML).

### 6.3 Móvil (09 a 11)

- Header con el título, un chip con el temporizador y el menú.
- "Pregunta {i} de {N}" y "Entrevista en curso", con una barra de N segmentos.
- Tarjeta de la pregunta, con la fila "Audio de la pregunta" (tocarla repite el audio) y la guía en acordeón con "(opcional)".
- Abajo, fijos: la píldora "Ver transcripción (n)", que abre una **hoja inferior** al 70 % con burbujas (las del candidato en `#104554` con texto blanco), y el micrófono de 88 px.
- **En pantallas táctiles el micrófono funciona por toque**: tocar para empezar, tocar para enviar. "Descartar" cancela la grabación y "Reiniciar" la empieza de nuevo. Así se sustituye el gesto de deslizar del diseño.
- El fragmento de código "conftest.py" de la captura 10 **no va en el MVP**.

## 7. Resultados (`/resultados`, capturas 12 y 13)

**Mientras evalúa [NUEVO]:** tarjeta con "Evaluando tu respuesta {i} de {N}…", una barra y la nota de que se procesa localmente. Los datos llegan del stream NDJSON.

| Zona | Datos |
|---|---|
| Encabezado | Eyebrow "PASO 3 · RESULTADOS Y RETROALIMENTACIÓN", H1 "Así te fue en la entrevista" y la línea con puesto, empresa, fecha, duración y candidato. Botón "Descargar reporte (PDF)" (P1: `window.print()`) |
| Tarjeta Compatibilidad del currículum | Chip "CV vs Vacante", `porcentaje` y barra; "Cumples {cumplidos_n} de {total_n} requisitos…" |
| Tarjeta Desempeño técnico evaluado | Chip "{preguntas_n} reactivos", "{puntaje} / 100", barra y `resumen` |
| Nota | `aviso_ia` con el icono ⓘ |
| Desempeño por competencia | Filas: nombre, `descripcion` en mono, barra coloreada por nivel (Sólido en éxito, En desarrollo en advertencia, Por reforzar en error), porcentaje y chip. Al final, la fila "Comunicación técnica" |
| Revisión pregunta por pregunta | Acordeón numerado "01 {tema}" con chip de nivel. La primera pregunta con nivel distinto de "Sólida" va abierta. Al abrir: "PREGUNTA DEL ENTREVISTADOR" (cita), "EXTRACTO DE TU RESPUESTA (TRANSCRIPCIÓN)" (cursiva), dos cajas "Qué estuvo bien" (borde de éxito) y "Qué faltó" (borde de error), y "Respuesta modelo sugerida" con su texto y el bloque de código si existe |
| Cómo hablaste (P1) | Tres tarjetas: ritmo ("{ppm} ppm", "Rango ideal: 110–160 ppm"), muletillas ("{total}", "({por_min} por minuto)", las más frecuentes) y pausas prolongadas ("{n} pausas", "Superiores a 4 s", en qué preguntas). Abajo, la `recomendacion`. Si no hubo respuestas por voz, va el aviso "Respondiste por texto; no hay métricas de habla" |
| Plan para cerrar brechas | Hasta 3 tarjetas con título, chip de tipo, "ACCIÓN TÉCNICA" y "MINI-PROYECTO PARA CV" |
| Acciones | "Analizar otra vacante" a la izquierda; "Repetir entrevista" a la derecha (vuelve a `/entrevista` con el mismo plan). "Practicar solo las preguntas débiles" **solo si se implementa la P2**; si no, "Repetir entrevista" pasa a ser el primario |

**Impresión (P1):** con `print.css` se ocultan el header, el footer y los botones, se abren todos los acordeones, se evitan los cortes dentro de las tarjetas y se agrega un pie con la fecha.

## 8. Modales

- **Acerca de (P1):**
  - Qué es la herramienta.
  - Un diagrama de 3 capas (Astro, FastAPI con sistema experto y servicios de voz, Ollama).
  - Los modelos en uso (de `/api/salud`) y el enlace al repositorio.
- **Privacidad local:** qué se procesa, dónde, que nada se guarda, el TTL de 2 h y cómo borrar la sesión ("Borrar mis datos ahora" llama a `DELETE`).

## 9. Correcciones de texto (obligatorias)

| En el diseño | En el MVP | Motivo |
|---|---|---|
| "Privacidad garantizada en el navegador" / "Privacidad local en el navegador" y su párrafo | Título: "Procesamiento local". Texto: "Tu CV y tu voz se procesan en el servidor local del simulador, sin servicios externos. No se guardan: se borran al cerrar la sesión o después de 2 horas." | El procesamiento ocurre en el backend, no en el navegador |
| "Cifrado local AES-256" | "Modelo: {modelo}" | No existe cifrado |
| "Latencia STT: ~180ms" | "Latencia STT: {medida} s" | Debe ser una medición real |
| "Procesando audio estéreo · Latencia 42ms" | "Grabando · mm:ss" | El audio es mono y esa latencia no existe |
| "O desliza lateralmente para cancelar grabación" | Botones "Descartar" y "Reiniciar" | El gesto no se implementa |
| "El evaluador está procesando tu respuesta técnica" | "El reclutador está preparando la siguiente pregunta" | La evaluación ocurre al final |
| "Sin recopilación de datos personales." | "Tus datos no se guardan." | Sí se procesan datos personales |
| "SIMULACIÓN ACTIVA / Configuración Simula…", "Simulación En Vivo", "RECLUTADOR HABLANDO" | "Paso 1 de 3 · Analizar", "Entrevista en curso", "Reclutador hablando" | Sentence case y textos claros |
| "Texto extraído 100%" | "Texto en {n} de {n} páginas" | Debe ser medible |
| "Siguiente: Entrevista simulada" / "Entrevista hablada" | "Siguiente: entrevista por voz" | Consistencia |
| "ALINEACIÓN GLOBAL" / "AFINIDAD CALCULADA" | "COMPATIBILIDAD" | Un solo término en toda la app |
| Rodrigo Mendoza Ramos, UNAM, Fintech Soluciones MX, 24 de mayo de 2024, VAC-2024-MX09, MX-BE-PY-03 | Datos reales de la sesión | Son placeholders del diseño (solo el CV de ejemplo usa a Rodrigo) |
| Avatar de usuario | Quitar | No hay cuentas |
| "Modo oscuro", "Usar enlace", "Practicar solo las preguntas débiles" | Mostrar solo si están implementados | No dejar botones muertos |

## 10. Accesibilidad mínima

- `lang="es-MX"`.
- Foco visible: 2 px `#2D5D6C` con 1 px de separación.
- Contraste AA verificado; objetivos táctiles de al menos 44 px.
- `aria-live="polite"` en el chip de estado y en la transcripción. El micrófono con `aria-pressed` y una etiqueta que cambia según el estado.
- Acordeones con `button[aria-expanded]` y alertas con `role="alert"`.
- Con `prefers-reduced-motion`, sin animación de onda ni del anillo.
- Todo se puede operar con teclado, incluida la respuesta por texto.

## 11. Modo oscuro (P1, propuesta de tokens; verificar el contraste)

| Token | Claro | Oscuro |
|---|---|---|
| `--fondo` | `#F5FBF7` | `#111615` |
| `--panel` | `#FFFFFF` | `#1A201E` |
| `--sutil` | `#EAECE7` | `#232A28` |
| `--linea` | `#D5D9D2` | `#2F3836` |
| `--linea-control` | `#8C948E` | `#6B746F` |
| `--tinta` / `--tinta-2` | `#1C2220` / `#59625D` | `#E6ECE9` / `#A9B3AE` |
| `--acento` (enlaces, foco, barras) | `#2D5D6C` | `#9ECEDF` |
| `--boton-primario` (fondo) | `#2D5D6C` | `#2D5D6C` (con texto blanco) |
| `--exito` / `--aviso` / `--error` | `#3A6F4E` / `#8A5E14` / `#A13A32` | `#7FBF95` / `#D9A752` / `#E5877F` |

Se activa con `prefers-color-scheme` y con el botón del header (preferencia en `localStorage` dentro de `try/catch`). Se aplica antes de pintar, con un script inline en `<head>`, para evitar el parpadeo.
