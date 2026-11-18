# Inventario de UI

Fuentes: `docs/design/pantallas/01…13.png`, `docs/design/DESIGN.md`, `docs/02_PANTALLAS.md` y `Simulador/*/code.html` (exportado de Stitch con Tailwind CDN).
Marcas: **[§9]** texto que se corrige según §9 de 02_PANTALLAS. **[NUEVO]** estado sin captura. **[DECIDIDO]** incoherencia resuelta por el agente principal (ver §5).

> El HTML de Stitch redefine `borderRadius` (`DEFAULT 2px, lg 4px, xl 8px, full 12px`): `rounded-full` no es círculo. No copiar clases de radio; usar 6 px en controles y chips y 10 px en paneles.

## 1. Componentes reutilizables

### 1.1 Header (escritorio)
- Alto 64 px, fondo `#FFFFFF`, borde inferior 1 px `#D5D9D2`. Tres zonas en `justify-between`, `px` 24 dentro del contenedor.
- Izquierda: "Simulador de Entrevistas" (Lexend 600, 16/24) + chip mono 12 "Herramienta de preparación técnica" (oculto bajo `sm`). Variante de 12 (icono `terminal` y subtítulo apilado): **[DECIDIDO]** se usa la variante con chip en todas.
- Centro: stepper (oculto bajo `md`).
- Derecha: "Acerca de" (14 px, tinta 2) y "Modo oscuro" solo si se implementa. **[§9]** sin avatar.

### 1.2 Stepper
- "1. Analizar / 2. Entrevista / 3. Resultados", Source Sans 14, separación 16, "/" en `#8C948E`.
- Inactivo: tinta 2, hover tinta 1. Activo: semibold, `border-bottom 2px #2D5D6C`, `padding-bottom 2px`, `aria-current="step"`.
- **[DECIDIDO]** Diagnóstico marca "1. Analizar"; Entrevista marca "2. Entrevista". Solo son enlaces los pasos alcanzados.

### 1.3 Header (móvil)
- Flujo (02, 04, 13): 64 px, `px` 16, fondo sólido con borde inferior 1 px (se quitan sombra y blur). Botón regreso 44×44 (flecha 20), bloque de dos líneas (eyebrow mono 10 mayúsculas + título Lexend 16 truncado), menú tres puntos 44×44 ("Acerca de", "Privacidad local", "Reiniciar sesión"). **[§9]** "SIMULACIÓN ACTIVA / …" → "Paso n de 3 · {pantalla}"; sin avatar.
- Debajo: etiqueta del paso en mono 12 secundario + barra de 3 segmentos (separación 6, alto 6). **[DECIDIDO]** Diagnóstico = "Paso 1 de 3 · Diagnóstico" (no "Fase 2").
- Entrevista (09–11): header 80 px, "Simulador de Entrevistas" Lexend 16 en acento; chip temporizador (icono timer 16 + "mm:ss" mono 12, fondo `#EAECE7`, `px 8 py 4`); menú (224 px: "Repetir audio", "Ocultar transcripción", divisor, "Terminar entrevista" en rojo). Fila "Pregunta 3 de 8" (mono 12) + "Entrevista en curso" **[§9]**. Barra de N segmentos (separación 2, alto 4): hechos `#104554`, actual `#2D5D6C`, pendientes `#DEE4E0`.

### 1.4 Subbarra de contexto
- Fondo `#EFF5F1` a todo el ancho (también en Entrevista: **[DECIDIDO]** se sigue §3), `py` 16 en Diagnóstico, 8 en Entrevista.
- Diagnóstico: "**Fase 1** · Diagnóstico de compatibilidad curricular" (mono 12, "Fase 1" en acento semibold). Derecha: calendario 16 + fecha, "|", icono documento en acento + nombre truncado a 280 px.
- Entrevista: "Pregunta i de N" (Lexend 16/600) · reloj 16 + "mm:ss" (mono 12) · "Puesto: … · …" (Source Sans 14, tinta 2). Derecha: "Repetir audio" (secundario pequeño) y "Terminar entrevista" (peligro con contorno).

### 1.5 Footer
- Fondo blanco, borde superior 1 px, `py` 24. Texto 14 tinta 2, ancho máx. 672 px: "Herramienta académica de código abierto para egresados de computación e informática en México. Tus datos no se guardan." **[§9]**
- Enlaces "Guía de preparación" y "Privacidad local", separación 24, a la derecha; apilados en móvil. No aparece en capturas móviles (se puede mostrar al final igualmente).

### 1.6 Tarjeta
- Regla final: `#FFFFFF`, borde 1 px `#D5D9D2`, radio 10, `p` 24 (16 en móvil), sin sombra.
- Tarjeta de pregunta en Entrevista: `p` 32 en `lg`, `min-height` ~580 px. Transcripción: `p` 16.
- Subtarjeta: fondo `#EFF5F1`, radio 6–8, `p` 16. Sin borde en items de diagnóstico y consejos; con borde 1 px en guía técnica y aviso.

### 1.7 EncabezadoSeccion
- Numerado (01): cuadro 24×24 `#2D5D6C`, número blanco mono 12, radio 6; H2 Lexend 20/28. Derecha: metadato mono 12 ("PDF o TXT (máx. 5 MB)") o segmentado. Móvil: cuadro 24 (mono 11) y título Lexend 16.
- Con icono (03, 12): icono 20 (check en éxito, info en error, bombilla en acento), H2 Lexend 16/24, chip contador a la derecha ("4 requisitos", "3 omisiones").
- Resultados (12): H2 Lexend 20 + descripción Source Sans 14 tinta 2 (separación 4).
- Encabezado de tarjeta (01 "Resumen detectado del candidato"): Lexend 16, borde inferior 1 px, metadato mono a la derecha (institución).

### 1.8 Chip
Base: mono 12/16, 500, `px 8 py 4`, radio 6, borde 1 px.

| Variante | Uso | Estilo |
|---|---|---|
| Neutro | habilidades, contadores, "CV vs Vacante", "N reactivos", "Referencia: …", "Deseable" (diagnóstico) | fondo `#EAECE7`, borde `#D5D9D2`, tinta `#1C2220` |
| Éxito | "Cubierto", "Inferido", "Sólido/Sólida", contador de cumplidos | fondo `#EBF3EE`, borde y texto `#3A6F4E` |
| Advertencia | "Parcial", "En desarrollo", "Deseable" (plan de brechas) | fondo `#F9F4EB`, borde y texto `#8A5E14` |
| Error | "Obligatorio", "Por reforzar", "Insuficiente", contador de omisiones | fondo `#F9ECEB`, borde y texto `#A13A32` |

- Criterios en móvil (02): chip con icono 14 (check en éxito, triángulo en advertencia, punto neutro sin CV).

### 1.9 ChipEstado
- `inline-flex`, gap 4, `px 10 py 4`, fondo `#EAECE7`, borde 1 px; punto 8 px + mono 12/500; `aria-live="polite"`.
- Punto: reclutador hablando `#2D5D6C`; esperando tu respuesta `#59625D`; procesando audio `#2D5D6C`; pensando `#104554`.
- Móvil: sentence case **[§9]** (no mayúsculas). A la derecha de la cabecera de tarjeta: "ID: …" mono 12 tinta 2 (chip neutro en móvil).

### 1.10 Boton
- Primario: `#2D5D6C`, blanco, Source Sans 600, flecha 18 a la derecha (gap 4), alto 48 (`px` 24–32) en barras de acción, 44 mín. en el resto; hover `#234955`, activo `#1B3943`. Móvil: a lo ancho, 48 px, en bandeja inferior fija.
- Secundario: blanco, borde 1 px `#8C948E`, tinta 1, semibold; hover `#EAECE7`. Pequeño (subbarra, alerta): `px 12 py 6`, 14 px, icono 16–18 ("Repetir audio" con replay; "Reintentar permiso" con refresh).
- Terciario: transparente, tinta 2, sin borde; hover tinta 1 y fondo `#EAECE7` ("Usar ejemplo", "Responder por escrito"). **[DECIDIDO]** "Analizar otra vacante" usa secundario con contorno (como 12).
- Peligro con contorno: blanco, texto y borde `#A13A32` (borde al 50 %), icono cancel 18; hover fondo `#F9ECEB`.
- Deshabilitado: fondo `#EAECE7`, texto y borde atenuados (06, 07 "Repetir audio").
- Enlaces: "Cambiar archivo" 14 semibold subrayado en acento; "Limpiar texto" mono 12 subrayado tinta 2.
- Segmentado ("Pegar texto / Usar enlace"): solo si existe P2; si no, no se pinta.

### 1.11 BarraProgreso
- Pista `#EAECE7`, relleno `#2D5D6C`, plana. Compatibilidad: 8 px. Resumen de resultados: 10 px. Competencias: 8 px con relleno por nivel (éxito `#3A6F4E`, advertencia `#8A5E14`, error `#A13A32`). Mini de pasos (01): 48×6 al 33 %.
- El medidor circular de 04 se descarta (§5 pide barra).

### 1.12 Kbd
- `px 6 py 2`, fondo `#EAECE7`, borde 1 px `#8C948E`, radio 4, mono 11, tinta 1; etiqueta mono 12 tinta 2 (gap 4). Grupos separados por "·" y 16 px.
- Grabando: fondo `#A13A32`, borde `#822A23`, texto blanco; etiqueta "Grabando…" en rojo. Deshabilitado: opacidad 0.45.
- Etiquetas: "Espacio Hablar", "R Repetir audio", "T Ocultar transcripción" / "T Mostrar transcripción" **[DECIDIDO]**.

### 1.13 Cita
- Evidencia (03): bloque mono 14/20 tinta 2, fondo blanco, borde 1 px `#D5D9D2`, `p` 8, radio 6, con comillas “…”, dentro de la subtarjeta. Encima "Evidencia textual en CV:" mono 12 tinta 2. Igual en móvil.
- Extracto de respuesta (12): `p` 12, fondo `#F5FBF7`, `border-left 2px #2D5D6C`, Source Sans 14 cursiva tinta 2.
- Pregunta del entrevistador (12): Source Sans 16 semibold entre comillas, sin caja.

### 1.14 Acordeon
- Pregunta por pregunta (12): fila cerrada blanca, borde 1 px, radio 6, `p` 16: "01" mono 12 tinta 2 + título 16 semibold + chip de nivel + chevron 20. Hover `#EFF5F1`. Separación 12. Abierta: borde `#2D5D6C`; cabecera fondo `#EFF5F1` con borde inferior y `px` 24; cuerpo `p` 24, bloques separados por 24.
- Móvil (04 consejos, 13 reactivos, 09 guía): mismo patrón, `p` 16, chevron que gira 180°; número en cuadro de §1.7. Guía: "Guía técnica recomendada (opcional)".
- [NUEVO] "Cómo se calculó": mismo patrón, cerrado por defecto.
- `button[aria-expanded]` + región con `aria-controls`.

### 1.15 Alerta
- Micrófono bloqueado (05): a todo el ancho sobre la tarjeta, fondo `#F9ECEB`, borde 1 px `#A13A32`, radio 10, `p` 16, `role="alert"`; icono mic-off 20 rojo; "**Permiso de micrófono no detectado** o bloqueado por el navegador. Habilita el acceso en los ajustes del navegador para interactuar por voz." (negrita en rojo); "Reintentar permiso" secundario pequeño a la derecha.
- Aviso informativo (01): fondo `#EFF5F1`, borde 1 px, `p` 8, icono info 18 en `#8A5E14`, texto 14 tinta 2 con términos en tinta 1.
- Nota de IA (12): sin caja, icono info 18 + texto 14 tinta 2.
- Recomendación (12): fondo `#EFF5F1`, borde 1 px, `p` 16, icono 20 en acento, "**Recomendación:** …".
- Resumen (03): fondo `#EFF5F1`, radio 6, `p` 16, Source Sans 16 `line-height` 1.6.
- [NUEVO] errores 413/415/422 dentro de la tarjeta del CV (variante error) y franja fija de modo simulado (variante advertencia, a todo el ancho).

### 1.16 Modal y hoja inferior
- Modal: blanco, borde 1 px `#8C948E`, radio 10, velo `#1C2220` al 40 % sin blur, foco atrapado, Esc cierra.
- Hoja inferior (11): velo 40 %, hoja blanca ~70 % de alto, radio superior 10, sin sombra; asa 36×4 `#C0C8CB`. Cabecera: punto, "Transcripción en vivo" Lexend 16, chip "n turnos", botones 44 "Minimizar" y "Cerrar". Burbujas máx. 92 %: reclutador izquierda fondo `#EFF5F1` (radio 8, esquina sup. izq. 2); candidato derecha fondo `#104554` texto blanco. Encabezado de turno: nombre mono 12 semibold + hora mono 12 tinta 2. Pie: "Latencia STT: {s} s" y "Modelo: {modelo}" **[§9]**.

### 1.17 Zona de arrastre
- "Nueva versión" (01): borde 1 px discontinuo `#8C948E`, fondo `#EFF5F1` (hover borde acento, fondo `#EAECE7`), radio 6, `p` 16, `min-height` 96, contenido centrado (se copia la captura). Icono upload 20 + "Arrastra una nueva versión aquí" (14 semibold) + "Soporta archivos .pdf o .txt (límite 5 MB)" (mono 12 tinta 2).
- [NUEVO] Vacía grande: "Arrastra tu CV aquí o selecciónalo" / "PDF o TXT, límite 5 MB" + terciario "Usar ejemplo". Debe ser operable con teclado (botón que abre el `input type=file`).

### 1.18 Micrófono
- Escritorio reposo (05): 72×72, radio 12, fondo `#2D5D6C`, borde 1 px `#104554`, icono mic blanco 32. Encima medidor de 14 barras (4 px de ancho, 8–20 de alto, gap 4) en `#DEE4E0`, contenedor 24 px. Debajo "Mantén presionado para responder" (16 semibold) y "o mantén presionada la barra espaciadora (Espacio)" (14 tinta 2); luego fila de Kbd. Zona separada de la guía por borde superior 1 px, `pt` 24, gap 16.
- Grabando (06): fondo `#A13A32`, borde 2 px `#822A23`; anillo 86 px (borde 2 px rojo al 40 %, fondo rojo al 10 %); sin `ping` ni sombra. Onda de barras rojas 4 px hasta 44 alto (contenedor 48, gap 6) que sigue el nivel real. Debajo: punto rojo + "00:23" (Lexend 16 rojo), "Escuchando… suelta para enviar tu respuesta", "o suelta la barra espaciadora (Espacio)".
- Transcribiendo (07): fondo `#EAECE7`, borde `#C0C8CB`, icono mic 30 `#8C948E`, deshabilitado; anillo giratorio 82 px (1.5 px, tramo superior acento); spinner 14 + "Transcribiendo tu respuesta…" + "El procesamiento local tomará unos instantes".
- Pensando (08): fondo `#EAECE7`, icono mic-off, opacidad 0.6; medidor al 40 %; "Espera tu turno" + "El reclutador está preparando la siguiente pregunta" **[§9]**.
- Móvil: botón 88 px **[DECIDIDO]** (icono 40). 10 (grabando): fondo `#A13A32`, sin anillos animados; píldora roja "● mm:ss" (fondo `#F9ECEB`); textos: "Grabando · mm:ss" **[§9]**, "Toca para enviar" (modo táctil); botones "Reiniciar" y "Descartar" en rejilla 2×44 px. Bandeja inferior fija: fondo `#F5FBF7`, `pt` 12, `pb` 32, borde superior 1 px; píldora "Ver transcripción (n)" (fondo `#DEE4E0`, radio 12, `px 14 py 6`, icono chat 16) + micrófono.
- Con `prefers-reduced-motion`: sin onda animada ni anillo giratorio.

### 1.19 Otros átomos
- Tarjeta de archivo (01): icono documento 24 en acento dentro de cuadro 40 (fondo `#EAECE7`, borde 1 px); nombre 16 semibold truncado; "184 KB · 1 página" mono 12; enlace "Cambiar archivo"; borde superior y fila "● Cargado correctamente" (punto 8 + mono 12 en `#3A6F4E`) con "Texto en n de n páginas" a la derecha **[§9]**.
- Caja Puesto/Mercado (01): blanca, borde 1 px, `px 16 py 8`; "Puesto objetivo" mono 12 + valor Lexend 16; divisor vertical 32 px; "Mercado" mono 12 + valor 14. Sin datos: "Por detectar" en tinta 2.
- Textarea (01): mono 14/20, `p` 8, borde 1 px `#8C948E`, 11 filas, `resize: vertical`, foco 2 px acento. Etiqueta Source Sans 14 semibold: "Descripción de la posición o publicación de LinkedIn / OCC / Computrabajo"; a la derecha "Detección automática de requisitos" mono 12. Pie con borde superior: "N caracteres • ● Información suficiente para un análisis confiable" (mono 12, indicador en éxito) y "Limpiar texto".
- Rejilla de criterios (01): caja `#EFF5F1`, borde 1 px, `p` 16; etiqueta "CRITERIOS TÉCNICOS IDENTIFICADOS EN LA VACANTE" mono 12 mayúsculas; rejilla de 3 columnas (2 en `sm`), gap 4; icono 16 (check `#3A6F4E` / triángulo `#8A5E14` / punto neutro) + Source Sans 14 "termino (Deseable)".
- Turno de transcripción (05): `article` con `border-left 2px` (`#C0C8CB` reclutador, `#2D5D6C` candidato) y `pl` 16; cabecera nombre 14 semibold (tinta 2 reclutador, acento candidato) + `time` mono 12; texto 14 `line-height` 1.6; `code` mono 12 fondo `#EAECE7`. Turno actual: fondo `#EFF5F1` al 40 % y punto 6 px. Separación 24; alto máx. 640 con scroll. Cabecera del panel `#EFF5F1` con borde inferior, `px 16 py 8`, icono notas y botón colapsar. Pie `#EFF5F1`, `p` 8, mono 12.

## 2. Por pantalla

### 2.1 Analizar, escritorio (01)
- Contenedor máx. 1380 px, márgenes 32.
- Orden: (1) intro: texto (máx. 768 px) a la izquierda y caja Puesto/Mercado a la derecha (`align-items: end`), borde inferior, `pb` 24, `mb` 32; (2) rejilla 12 columnas gap 24: **CV 5 col (~42 %)**, **vacante 7 col (~58 %)**, cada columna con bloques separados 16; (3) aviso de privacidad a todo el ancho; (4) barra de acciones (tarjeta `p` 16, `justify-between`).
- Columna CV: encabezado 1, tarjeta de archivo (o zona vacía), resumen del candidato, zona "nueva versión". Columna vacante: encabezado 2, tarjeta del textarea, criterios.
- Textos: eyebrow icono + "FASE 1 · EXTRACCIÓN Y COINCIDENCIA DE PERFIL" (mono 12 mayúsculas); H1 "Compara tu perfil con una vacante real" (32/40, −0.02em); párrafo 18/28 tinta 2: "Analiza la compatibilidad técnica de tu currículum frente a los requisitos del puesto antes de iniciar la simulación de entrevista por voz." **[DECIDIDO]**. "Sube tu CV" con "PDF o TXT (máx. 5 MB)" **[DECIDIDO]**. Resumen: "CANDIDATO", nombre, formación, "HABILIDADES DETECTADAS EN EL DOCUMENTO" + chips. Privacidad: título "Procesamiento local" + texto de §9. Acciones: "Analizar compatibilidad →", "Restablecer formulario", "**Paso 1 de 3** ▬ Siguiente: entrevista por voz".
- Estados: CV cargado + vacante suficiente (captura); [NUEVO] CV vacío, "Leyendo tu CV…" con esqueleto, errores 413/415/422, vacante < 300 ("Agrega más detalle para un análisis confiable"), "Detectando requisitos…", criterios con punto neutro sin CV, primario deshabilitado, "Analizando…".

### 2.2 Analizar, móvil (02)
- Una columna, `px` 16: header, progreso, H1 26/34, párrafo 16, chip puesto, (tarjeta "Diagnóstico asistido" se omite), "1 Sube tu CV" con "Cambiar archivo", tarjeta de archivo (píldora de éxito "Cargado correctamente · Texto en n de n páginas"), subcaja "CANDIDATO DETECTADO", "2 Requisitos de la vacante", textarea editable con contador y "Limpiar texto" **[DECIDIDO]**, criterios en chips, privacidad, bandeja inferior (primario 48 a lo ancho + "Restablecer formulario" 44).

### 2.3 Diagnóstico, escritorio (03)
- Subbarra; contenedor `py` 32, bloques separados 32.
- Orden: (1) H1 24/32 + chip "Referencia: …" + línea "empresa · modalidad / ubicación" (16 tinta 2); (2) tarjeta de compatibilidad en fila: izquierda (máx. 448 px) "COMPATIBILIDAD" mono, "68 %" (32 px acento), "Compatibilidad técnica estimada", barra, chips etiqueta + dictamen; derecha caja de resumen `flex: 1`; (3) [NUEVO] acordeón "Cómo se calculó"; (4) rejilla 2 columnas iguales gap 24 `align-items: start`: "Lo que ya cumples" y "Lo que falta en tu CV"; (5) "Qué puedes hacer durante la entrevista" con rejilla 3 columnas gap 16 (título mono 12 semibold acento numerado + texto 14); (6) barra de acciones: "✓ Paso 1 de 3 completado · Siguiente: entrevista por voz", secundario "Analizar otra vacante", primario "Iniciar entrevista por voz →".
- Item cumplido: título 16 semibold, chip, "Evidencia textual en CV:", Cita; inferidos además una línea con la `explicacion`. Item faltante: título, chip, explicación 14 tinta 2.

### 2.4 Diagnóstico, móvil (04)
- Header, progreso 3 segmentos ("Paso 1 de 3 · Diagnóstico"), tarjeta de vacante (ref, H2 20, empresa; sin "● Activa"), tarjeta de compatibilidad ("COMPATIBILIDAD", "68 %", "Compatibilidad técnica estimada" + "Moderada / Apta" mono acento, barra, resumen en caja), "Cómo se calculó", cumplidos (con Cita), faltantes, "Qué puedes hacer durante la entrevista" en acordeón (primero abierto), bandeja fija ("Iniciar entrevista por voz →" + "Analizar otra vacante").

### 2.5 Entrevista, escritorio (05–08)
- Header, subbarra, alerta (si aplica). Ancho completo con 32 px de margen, `py` 24. Rejilla 12 col gap 24 `align-items: start`: **tarjeta 8 col**, **transcripción 4 col**.
- Tarjeta (`flex-col`): ChipEstado + ID; pregunta Lexend 600 28 px `max-width: 72ch` **[DECIDIDO]**; caja "Guía técnica recomendada" (fondo `#EFF5F1`, borde, radio 6, `p` 16, icono bombilla 20, título 14 semibold, texto 14 tinta 2); divisor; zona del micrófono.
- Transcripción: "Reclutador técnico" y "{nombre} (Tú)" (o "Tú"), hora relativa mono "mm:ss". Pie: "Latencia STT: {stt_s} s" y "Modelo: {modelo}".
- Estados: 05 reclutador hablando + sin micrófono; 06 grabando ("Repetir audio" deshabilitado, guía al 90 %); 07 transcribiendo (solo T); 08 pensando (R y T). [NUEVO] Preparando, Esperando respuesta, Terminada, "Responder por escrito" con textarea y "Enviar respuesta", panel colapsado.

### 2.6 Entrevista, móvil (09–11)
- 09: header de entrevista; tarjeta (`p` 24) con chip de estado (sentence case), ID, pregunta Lexend 16 con términos de la KB en `code` (mono 12, fondo `#EAECE7`, acento); fila "Audio de la pregunta" (fondo `#EFF5F1`, `p` 12; tocar repite); acordeón de guía "(opcional)"; bandeja fija con píldora y micrófono.
- 10: grabando (ver 1.18). Se omiten el chip "Python / Backend", la eyebrow y el bloque "conftest.py".
- 11: hoja inferior sobre el contenido atenuado. Textos "CANAL DE AUDIO ACTIVO / Códec Opus 48kHz" no van.
- Táctil: tocar para empezar, tocar para enviar, "Descartar" y "Reiniciar".

### 2.7 Resultados, escritorio (12)
- Contenedor máx. 1380, secciones separadas 40, `pb` 64.
- Orden: (1) encabezado (texto máx. 768 + botón "Descargar reporte (PDF)" a la derecha; borde inferior, `pb` 24): eyebrow "PASO 3 · RESULTADOS Y RETROALIMENTACIÓN", H1 "Así te fue en la entrevista", línea "puesto · empresa · fecha · Duración: n min · Candidato: nombre"; (2) rejilla 2 col gap 24: "COMPATIBILIDAD DEL CURRÍCULUM" (chip "CV vs Vacante", "68 %", "Compatibilidad técnica estimada" **[DECIDIDO]**, barra, borde superior + "Cumples n de m requisitos…") y "DESEMPEÑO TÉCNICO EVALUADO" (chip "n reactivos", "72 / 100" con "/ 100" en 20 px tinta 2, "Puntaje técnico global", barra, resumen); (3) nota de IA; (4) "Desempeño por competencia": tarjeta con filas divididas (`p` 16/24): nombre (1/3, 16 semibold + descripción mono 12), barra `flex: 1`, porcentaje mono 12 (40 px), chip (144 px); última fila "Comunicación técnica"; (5) "Revisión pregunta por pregunta (n preguntas)": acordeones (título sin prefijo "Pregunta n ·" **[DECIDIDO]**); cuerpo: "PREGUNTA DEL ENTREVISTADOR", "EXTRACTO DE TU RESPUESTA (TRANSCRIPCIÓN)", cajas "Qué estuvo bien" (borde éxito) y "Qué faltó" (borde error), "Respuesta modelo sugerida" con texto y bloque de código (mono 12, fondo `#EFF5F1`, borde, `p` 16, sin resaltado de sintaxis); (6) "Cómo hablaste": 3 tarjetas (valor Lexend 24): ritmo "{ppm} ppm", "Rango ideal: 110–160 ppm" **[DECIDIDO]**; muletillas "{n}" "({x} por minuto)" + más frecuentes; pausas "{n} pausas" "Superiores a 4 s" + en qué preguntas; debajo la recomendación; (7) "Plan para cerrar brechas": 3 columnas, tarjetas con pie `#EFF5F1` a sangre; "ACCIÓN TÉCNICA" y "MINI-PROYECTO PARA CV"; (8) acciones (`border-top`, `pt` 32): "Analizar otra vacante" izquierda; "Repetir entrevista" primario derecha.
- Estados: [NUEVO] "Evaluando tu respuesta i de N…" con barra; sin voz: "Respondiste por texto; no hay métricas de habla"; impresión.

### 2.8 Resultados, móvil (13)
- Header ("Paso 3 de 3 · Resultados"), botón "Descargar PDF", H1 y línea, rejilla 2 col de métricas ("Compatibilidad CV {n} %", "Desempeño técnico {n} / 100"), tarjeta de resumen con nota de IA (12 px), competencias compactas, "Revisión pregunta por pregunta" (acordeón; "Qué faltó"), "Cómo hablaste" en rejilla de 3 mini tarjetas, plan de brechas compacto, bandeja fija ("Repetir entrevista" primario + "Analizar otra vacante").

## 3. Tokens

| Uso | Valor |
|---|---|
| Fondo | `#F5FBF7` |
| Paneles | `#FFFFFF` |
| Cajas internas | `#EFF5F1` |
| Chips, kbd, pistas | `#EAECE7` |
| Medidor inactivo / segmentos pendientes | `#DEE4E0` |
| Bordes estructurales | `#D5D9D2` |
| Bordes de control | `#8C948E` |
| Acento | `#2D5D6C` (hover `#234955`, activo `#1B3943`) |
| Burbuja candidato móvil / segmentos hechos | `#104554` |
| Tinta | `#1C2220` / `#59625D` |
| Éxito | `#3A6F4E` / `#EBF3EE` |
| Advertencia | `#8A5E14` / `#F9F4EB` |
| Error | `#A13A32` / `#F9ECEB` (borde grabando `#822A23`) |

- Tipografía: Lexend 600 (32/40 −0.02em, 26/34, 24/32, 20/28, 16/24); Source Sans 3 400/600 (18/28, 16/24, 14/20); JetBrains Mono 500 (14/20, 12/16; ad hoc 11 y 10). Mayúsculas con `letter-spacing` solo en etiquetas mono. Fuentes con `@fontsource`.
- Iconos: Lucide trazo 1.5 px (el HTML usa Material Symbols), siempre con texto.
- Radios: 6 controles y chips; 10 paneles; 12 micrófono.
- Espaciado (base 8): 4, 8, 16, 24, 32, 48. Alturas: header 64 (80 entrevista móvil), primario 48, táctiles ≥ 44.
- Sin sombras ni blur en ningún tamaño.

## 4. Frontmatter frente a prosa de DESIGN.md

| Aspecto | Frontmatter | Prosa | Resolución (§1 de 02_PANTALLAS) |
|---|---|---|---|
| Fondo | `#F5FBF7` | `#F4F5F2` | `#F5FBF7` |
| Paneles | `#FFFFFF` | `#FFFFFF`, borde `#D5D9D2`, radio 10, p 24 | Prosa, sin sombras |
| Superficie sutil | `#E9EFEC` / `#EFF5F1` | `#EAECE7` | `#EAECE7` chips/barras; `#EFF5F1` cajas |
| Acento | `primary #104554`, `primary-container #2D5D6C` | Solo `#2D5D6C` | `#2D5D6C`; `#104554` solo burbuja móvil |
| Tinta | `#171D1B`, `#40484B`, `#57605B` | `#1C2220` / `#59625D` | Prosa |
| Bordes | `#C0C8CB`, `#71787B` | `#D5D9D2`, `#8C948E` | Prosa |
| Estados | `#11492B`, `#BA1A1A`, sin advertencia | `#3A6F4E`, `#8A5E14`, `#A13A32` | Prosa con fondos tenues |
| Radios | 2/4/6/8/12 | 6 controles, 10 paneles | 6 y 10 |
| Tipografía | escala completa | familias y pesos | Prosa + escala del frontmatter |
| Layout | — | split 40/60 tipo IDE | No aplica: entrevista 65/35, móvil con hoja inferior |
| Modales | — | velo 40 % sin blur, borde `#8C948E` | Igual |
| Foco | — | 2 px `#2D5D6C`, separación 1 px | Igual |

## 5. Decisiones del agente principal sobre los puntos abiertos

1. Radio de controles y chips: 6 px. Micrófono: 12 px.
2. Texto de la pregunta: 28 px Lexend 600, `max-width: 72ch` (24 px bajo 1024 px; 18 px en móvil).
3. Micrófono móvil: 88 px (§6.3).
4. Rango ideal de ritmo: 110–160 ppm (§7).
5. Subbarra de la Entrevista: `#EFF5F1` (§3).
6. Stepper: Diagnóstico activa "1. Analizar"; Entrevista "2. Entrevista"; Resultados "3. Resultados".
7. Header de escritorio: variante con chip en todas las pantallas.
8. "Analizar otra vacante": secundario con contorno.
9. Kbd T alterna "Ocultar/Mostrar transcripción"; R dice "Repetir audio".
10. Resultados: "Compatibilidad técnica estimada" (un solo término); títulos del acordeón sin "Pregunta n ·".
11. Analizar: párrafo dice "entrevista por voz"; formato "PDF o TXT (máx. 5 MB)".
