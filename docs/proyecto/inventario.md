**INVENTARIO TÉCNICO**

Herramientas de software  
y requerimientos de hardware

**Proyecto: Simulador de Entrevistas Técnicas y Analizador de CVs (NLP + LLMs)**

|     |
|-----|

# Alcance y criterio de inventario

El documento base define una aplicación web que recibe un CV en PDF y una vacante (enlace o texto), compara sus requisitos, produce un diagnóstico de compatibilidad y utiliza un modelo de lenguaje local para simular una entrevista técnica. La arquitectura explícita separa tres capas: Astro para la interfaz, FastAPI para la lógica de aplicación y Ollama para ejecutar el LLM localmente.

| **Cómo leer las recomendaciones:** “Base del proyecto” identifica componentes definidos en el documento de origen. “Complementario recomendado” señala herramientas necesarias o convenientes para implementar, probar, proteger y operar esa arquitectura; no implica que ya estén elegidas. |
|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

## Vista general de la arquitectura

| **Capa**                | **Responsabilidad**                                                                                      | **Interacción principal**                                        |
|-------------------------|----------------------------------------------------------------------------------------------------------|------------------------------------------------------------------|
| Frontend — Astro        | Formulario para CV y vacante; vista del análisis y chat de entrevista.                                   | Envía entradas y muestra respuestas mediante HTTP/JSON.          |
| Backend — FastAPI       | Validación de entradas, extracción del texto del PDF, lógica de compatibilidad y estado de conversación. | Recibe peticiones del navegador y solicita inferencias a Ollama. |
| IA local — Ollama + LLM | Analiza el perfil y la vacante; genera observaciones, preguntas y respuestas de entrevista.              | Expone una API local utilizada por FastAPI.                      |

# 1. Software

La lista está organizada por función y prioridad. El núcleo mínimo es Astro + FastAPI + Ollama; las herramientas de soporte completan el procesamiento de PDFs, la comunicación entre servicios, las pruebas y la protección de datos.

## 1.1. Componentes principales definidos por la arquitectura

| **Herramienta**        | **Uso en el proyecto**                                                                                                                                    | **Prioridad / notas**                                                                                                                                                     |
|------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Astro                  | Framework del frontend: pantallas para cargar el CV, introducir la vacante, consultar el diagnóstico y conversar con el entrevistador virtual.            | Base del proyecto. Requiere Node.js y un gestor de paquetes. La interacción dinámica puede resolverse con JavaScript/TypeScript o componentes interactivos puntuales.     |
| Node.js + npm (o pnpm) | Entorno de ejecución y gestión de dependencias del frontend Astro; scripts de desarrollo y compilación.                                                   | Necesario para desarrollar Astro. Usar la versión LTS compatible con la documentación vigente; al momento de consulta, Astro indica Node.js 22.22.0 o superior \[1\].     |
| Python                 | Lenguaje recomendado para implementar los servicios backend, el procesamiento documental y la integración con el modelo.                                  | Base práctica para FastAPI y sus librerías. Se recomienda fijar una versión compatible en todo el equipo y gestionar dependencias en un entorno virtual.                  |
| FastAPI                | API de aplicación: recibe el archivo y la vacante, coordina el análisis, maneja el flujo de la entrevista y entrega resultados estructurados al frontend. | Base del proyecto. Incluye validación basada en tipos y documentación OpenAPI interactiva.                                                                                |
| Uvicorn                | Servidor ASGI que ejecuta la aplicación FastAPI durante desarrollo y despliegue.                                                                          | Complementario necesario para ejecutar FastAPI en la configuración habitual.                                                                                              |
| Ollama                 | Runtime local para descargar, cargar y ejecutar el modelo de lenguaje; expone una API que consumirá el backend.                                           | Base del proyecto. La inferencia debe permanecer en el equipo o servidor local seleccionado.                                                                              |
| LLM local              | Interpreta el texto del CV y de la oferta; genera el porcentaje/explicación de compatibilidad, requisitos ausentes y preguntas contextualizadas.          | Base funcional, pero el documento original no fija un modelo específico. Se debe comparar calidad en español, velocidad, licencia y consumo de memoria antes de elegirlo. |

## 1.2. Modelo de lenguaje: punto de partida para las pruebas

Como candidato inicial de evaluación puede probarse Qwen3 8B cuantizado Q4_K_M, cuyo paquete publicado en Ollama ocupa aproximadamente 5.2 GB. Qwen3 4B, de alrededor de 2.5 GB en una variante cuantizada, sirve como alternativa más ligera \[2\]. Estos tamaños describen los archivos del modelo, no la memoria total necesaria durante la inferencia: también se requiere memoria para el contexto, la caché y el runtime.

| **Candidato de prueba**  | **Tamaño publicado aproximado**           | **Uso sugerido**                                                                                      |
|--------------------------|-------------------------------------------|-------------------------------------------------------------------------------------------------------|
| Qwen3 4B cuantizado      | 2.5–2.6 GB                                | Pruebas funcionales y equipos con recursos limitados; evaluar con CVs y vacantes reales anonimizadas. |
| Qwen3 8B Q4_K_M          | 5.2 GB                                    | Punto de partida equilibrado para comprobar calidad de análisis y conversación en español.            |
| Modelo de 14B cuantizado | Alrededor de 9.3 GB para Qwen3 14B Q4_K_M | Solo si el hardware tiene margen suficiente de VRAM/RAM y las pruebas justifican el coste adicional.  |

| **Decisión pendiente:** el tamaño en disco no garantiza que el modelo quepa completamente en la GPU. Se debe confirmar con \`ollama ps\` si la inferencia usa la GPU de forma completa o deriva parte del trabajo a CPU, y medir calidad/latencia con la configuración elegida \[3\]. |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

## 1.3. Procesamiento de CVs en PDF y de vacantes

- **PyMuPDF o pypdf.** Biblioteca para extraer texto y metadatos de PDFs que contienen texto seleccionable. Elegir una como solución principal y probarla con currículums de distintos formatos.

- **Tesseract OCR + pytesseract (opcional).** Añadir únicamente si se decide aceptar CVs escaneados que sean imágenes y no contengan texto extraíble. El OCR incrementa dependencias y tiempo de procesamiento.

- **python-multipart.** Dependencia de FastAPI para recibir formularios multipart con archivos enviados desde el navegador.

- **Pydantic.** Validación y normalización de los campos de entrada/salida: texto de vacante, contenido extraído, resultados de compatibilidad y mensajes del chat.

- **httpx + BeautifulSoup (opcional para URL).** Si se quiere recuperar automáticamente una vacante desde un enlace, se puede descargar el HTML y extraer texto. Algunas páginas bloquean peticiones o se renderizan con JavaScript; por eso conviene conservar la opción de pegar el texto manualmente.

**Control de seguridad para enlaces:** restringir protocolos, validar destinos y bloquear direcciones locales/privadas para evitar SSRF. No ejecutar ni interpretar como instrucciones confiables el contenido encontrado en el CV o la vacante; tratarlos como datos de entrada.

## 1.4. Integración, estado y almacenamiento

| **Componente**                                | **Función**                                                                                             | **Recomendación**                                                                                                                                                                      |
|-----------------------------------------------|---------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Cliente Python de Ollama o API HTTP con httpx | Enviar mensajes, contexto y parámetros al modelo local y recibir la generación.                         | Elegir una vía de integración y encapsularla en un módulo; configurar timeout, manejo de errores y límite de concurrencia.                                                             |
| SQLite (MVP) o PostgreSQL (persistencia)      | Guardar usuarios, sesiones, resultados o historiales si el alcance requiere conservarlos entre accesos. | El documento base no exige una base de datos. SQLite basta para un prototipo pequeño; PostgreSQL es preferible si habrá varios usuarios, accesos concurrentes o historial persistente. |
| SQLAlchemy + Alembic (si se usa SQL)          | Mapeo de entidades y control de migraciones de esquema.                                                 | Opcional, condicionado a elegir una base de datos relacional.                                                                                                                          |
| HTML/CSS y JavaScript/TypeScript              | Estructura, estilos, manejo de formularios y actualizaciones del chat en la interfaz.                   | Necesarios dentro del desarrollo web; TypeScript es recomendable para reducir errores de tipos.                                                                                        |
| CORS y variables de entorno                   | Controlar los orígenes autorizados y separar configuración local, claves y URLs por ambiente.           | Configurar explícitamente dominios permitidos; no almacenar secretos en el repositorio.                                                                                                |

## 1.5. Herramientas de desarrollo y calidad

| **Herramienta**                                       | **Para qué se necesita**                                                                                                                        |
|-------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------|
| Visual Studio Code o editor equivalente               | Editar Python, Astro, HTML, CSS, TypeScript y archivos de configuración.                                                                        |
| Git + repositorio remoto (GitHub/GitLab)              | Control de versiones, ramas, revisión de cambios y respaldo del código.                                                                         |
| Entornos aislados: \`venv\` y archivo de lock de Node | Separar dependencias del backend y frontend y facilitar instalaciones reproducibles.                                                            |
| pytest + httpx TestClient                             | Pruebas unitarias y de API: validación de PDF, respuestas ante errores, reglas de compatibilidad y manejo de sesión.                            |
| Playwright (recomendado)                              | Pruebas desde el navegador para carga de archivo, visualización del diagnóstico y flujo de conversación.                                        |
| Ruff (recomendado)                                    | Análisis estático y formato/lint de Python para mantener consistencia.                                                                          |
| Docker + Docker Compose (opcional)                    | Reproducir servicios de aplicación y facilitar despliegue. Ollama puede ejecutarse directamente en el host si simplifica el acceso al hardware. |
| Navegador moderno                                     | Probar la interfaz y el chat desde la perspectiva del usuario final.                                                                            |

## 1.6. Seguridad, privacidad y operación

- **Validación de archivos.** Limitar tamaño, extensión y tipo real; asignar nombres temporales seguros; controlar errores de PDFs inválidos y borrar archivos temporales cuando termine el análisis.

- **Protección de CVs.** Los currículums contienen datos personales. Definir si se conservarán; por defecto, procesar y eliminar el archivo temporal tras extraer el texto. Si se persisten resultados, restringir accesos y establecer una política de eliminación.

- **Gestión de secretos.** Usar variables de entorno o un archivo \`.env\` excluido del control de versiones para configuración sensible.

- **Logs y observabilidad.** Usar el módulo \`logging\` de Python, registrar errores/latencias y evitar escribir CVs completos o conversaciones sensibles en logs.

- **Límites de inferencia.** Definir un tamaño máximo del contexto, timeout por solicitud y una cola o límite de concurrencia para impedir que varias sesiones agoten la memoria del modelo.

# 2. Hardware

La necesidad dominante es ejecutar la inferencia local de un LLM. Astro y FastAPI consumen recursos moderados en comparación, pero deben compartir CPU y RAM con el sistema operativo, el navegador, el procesamiento de PDFs y Ollama. Las cifras siguientes son recomendaciones de ingeniería para un prototipo con una sesión activa o pocas solicitudes concurrentes; no constituyen garantías universales de velocidad.

| **Recomendación general para una experiencia fluida:** CPU moderna de 8 núcleos, 32 GB de RAM, GPU NVIDIA dedicada con 12–16 GB de VRAM y SSD NVMe con al menos 100 GB libres. Un modelo de 8B cuantizado es un punto de partida razonable; confirmar el comportamiento con pruebas reales antes de cerrar la compra o asignación del servidor. |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

## 2.1. Perfiles de hardware por nivel

| **Recurso**       | **Mínimo funcional para prototipo**                                                                                                                  | **Recomendado para desarrollo fluido**                                                                  | **Margen para modelos mayores / concurrencia**                                                                     |
|-------------------|------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------|
| CPU               | 6 núcleos modernos; 12 hilos deseables. CPU-only es posible, pero la generación suele ser más lenta.                                                 | 8 núcleos o más; 16 hilos deseables, buen rendimiento sostenido y refrigeración adecuada.               | 12–16 núcleos o más, especialmente si varias peticiones coinciden o se procesa OCR en paralelo.                    |
| Memoria RAM       | 16 GB; cerrar aplicaciones pesadas y mantener pequeño el contexto.                                                                                   | 32 GB para sistema, navegador, backend, herramientas de desarrollo y memoria auxiliar de Ollama.        | 64 GB si se prueban modelos grandes, se ejecutan varios servicios o se necesita concurrencia.                      |
| GPU / VRAM        | GPU NVIDIA de 8 GB para probar modelos cuantizados pequeños y algunos 8B con contexto limitado. Compatibilidad de GPU/driver debe verificarse \[3\]. | NVIDIA dedicada con 12–16 GB de VRAM para dejar margen al modelo y a la caché de contexto.              | 24 GB o más para evaluar modelos de mayor tamaño y contextos extensos; aun así, comprobar consumo real por modelo. |
| Almacenamiento    | SSD de 512 GB y al menos 50 GB libres al iniciar; HDD no recomendado para alojar el runtime y los modelos.                                           | SSD NVMe de 1 TB y al menos 100 GB libres para modelos, entornos, cachés y conjuntos de prueba.         | 1–2 TB NVMe si se acumulan varios modelos, versiones, imágenes de contenedor y datos de evaluación.                |
| Sistema operativo | Linux de 64 bits actualizado o Windows compatible con Ollama.                                                                                        | Linux de 64 bits actualizado, controladores de GPU compatibles y herramientas de desarrollo instaladas. | Servidor Linux dedicado; supervisión de temperatura, consumo, espacio, logs y disponibilidad.                      |

## 2.2. Por qué importan RAM y VRAM

- **Tamaño del modelo en disco no es memoria total.** Por ejemplo, el paquete Qwen3 8B Q4_K_M figura en torno a 5.2 GB \[2\], pero la inferencia también consume memoria para cachés, contexto y runtime.

- **La longitud del contexto cambia el consumo.** Ollama documenta que contextos mayores requieren más memoria; en su configuración predeterminada, los equipos con menos de 24 GiB de VRAM usan un contexto menor que los equipos con más VRAM \[4\]. Para CV + vacante + chat conviene empezar con un contexto moderado y aumentarlo solo si las pruebas lo necesitan.

- **Mantener el modelo en GPU favorece la latencia.** Si el modelo no cabe y el trabajo se reparte entre GPU y CPU, el rendimiento puede caer. Revisar el campo \`PROCESSOR\` con \`ollama ps\` durante las pruebas y comprobar que la configuración real coincide con el objetivo \[4\].

- **La concurrencia multiplica la presión de memoria.** Para el prototipo, limitar solicitudes simultáneas puede ofrecer resultados más consistentes que permitir que muchos chats generen al mismo tiempo.

## 2.3. Perfil recomendado para el proyecto

| **Elemento**            | **Especificación propuesta**                                                                                               | **Motivo**                                                                                                                                              |
|-------------------------|----------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------|
| Procesador              | 8 núcleos físicos modernos o superior.                                                                                     | Atender el backend, la preparación de documentos y las tareas del sistema sin saturar la máquina.                                                       |
| RAM instalada           | 32 GB DDR4/DDR5.                                                                                                           | Dejar espacio para el sistema, herramientas, navegador, parsing y memoria de apoyo de la inferencia.                                                    |
| GPU                     | NVIDIA con 12 GB de VRAM como base recomendada; 16 GB ofrece más margen.                                                   | Facilitar el uso de un 8B cuantizado con contexto práctico sin agotar tan pronto la VRAM.                                                               |
| SSD                     | NVMe de 1 TB; reservar al menos 100 GB libres.                                                                             | Reducir esperas de lectura y dar espacio a uno o varios modelos y sus versiones.                                                                        |
| Red                     | Ethernet o Wi-Fi estable para acceder a la aplicación desde otros equipos; internet para descargar dependencias y modelos. | La inferencia puede ser local aunque la interfaz se use desde otro equipo de la red; el despliegue remoto requiere una decisión adicional de seguridad. |
| Refrigeración y energía | Equipo capaz de sostener carga de CPU/GPU, ventilación adecuada y fuente/cargador dimensionados.                           | Evitar reducción de frecuencia por temperatura durante generación prolongada.                                                                           |

## 2.4. Estrategia de validación antes de dar por cerrado el hardware

1.  **Elegir dos modelos candidatos.** Comparar al menos una variante de 4B y una de 8B cuantizados, priorizando coherencia en español, identificación de requisitos y calidad de preguntas técnicas.

2.  **Usar un conjunto de prueba representativo.** Preparar CVs anonimizados, PDFs con texto seleccionable y, si aplica, documentos escaneados; incluir ofertas cortas y largas.

3.  **Medir tiempos en la misma máquina.** Registrar tiempo de carga del modelo, tiempo hasta la primera respuesta, duración total, tokens generados y consumo de RAM/VRAM; repetir las mediciones.

4.  **Probar el contexto necesario.** Comenzar con un tamaño moderado y aumentarlo solo cuando se compruebe que el análisis pierde información; los contextos mayores consumen más memoria \[4\].

5.  **Probar concurrencia y recuperación.** Simular varias solicitudes, un PDF corrupto, modelo detenido y falta de memoria; comprobar que la API devuelve errores manejables y no bloquea indefinidamente el chat.

## 2.5. Criterio de decisión

Para una primera versión de uso académico y de una sola persona a la vez, el perfil mínimo puede ser suficiente si se utiliza un modelo cuantizado pequeño y se restringe el contexto. Para priorizar una respuesta interactiva más consistente, se recomienda 32 GB de RAM y una GPU con 12–16 GB de VRAM. Si se pretende dar servicio simultáneo a múltiples usuarios, el dimensionamiento debe repetirse con pruebas de carga: no se debe asumir que la configuración de prototipo escalará linealmente.

# Referencias técnicas consultadas

El documento del proyecto es la fuente para la funcionalidad y la arquitectura base. Los siguientes recursos se consultaron para verificar prerrequisitos de Astro, tamaño de un modelo de referencia y comportamiento de Ollama con GPU y contexto.

\[1\] Astro. “Install Astro” (prerrequisitos de Node.js). <u>https://docs.astro.build/en/install-and-setup/</u>

\[2\] Ollama Library. “qwen3:8b” (paquete cuantizado Q4_K_M de aproximadamente 5.2 GB y licencia publicada). <u>https://ollama.com/library/qwen3:8b</u>

\[3\] Ollama. “Hardware support / GPU” (compatibilidad de GPU y controladores). <u>https://github.com/ollama/ollama/blob/main/docs/gpu.mdx</u>

\[4\] Ollama Documentation. “Context length” (memoria, longitud de contexto y comprobación con \`ollama ps\`). <u>https://docs.ollama.com/context-length</u>

\[5\] FastAPI. Documentación oficial. <u>https://fastapi.tiangolo.com/</u>

**Fecha de consulta web: 21 de octubre de 2026.** Las versiones, tamaños de modelos y requisitos de software pueden cambiar. Verificar documentación oficial y realizar pruebas de rendimiento antes del despliegue definitivo.
