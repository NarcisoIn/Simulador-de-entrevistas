// Paso 1 · Analizar (/): CV, vacante, criterios y diagnóstico.
import {
  api, asegurarSesion, ErrorApi, guardarSesion, olvidarSesion,
  type CandidatoResumen, type EstadoSesion, type VacanteResumen,
} from "../lib/api";
import { $, chip, h, ico, vaciar } from "../lib/dom";
import { plural } from "../lib/formato";
import { actualizarStepper } from "./base";

const LIMITE_MB = 5;
const MIN_VACANTE = 50;
const MIN_SUFICIENTE = 300;
const ESPERA_MS = 1200;

const el = {
  puesto: $("#puesto-valor"),
  mercado: $("#mercado-valor"),
  cvError: $("#cv-error"),
  cvErrorTexto: $("#cv-error-texto"),
  cvVacio: $("#cv-vacio"),
  cvCargando: $("#cv-cargando"),
  cvCargandoTexto: $("#cv-cargando-texto"),
  cvArchivo: $("#cv-archivo"),
  cvResumen: $("#cv-resumen"),
  cvNueva: $("#cv-nueva"),
  cvInput: $<HTMLInputElement>("#cv-input"),
  usarEjemplo: $<HTMLButtonElement>("#usar-ejemplo"),
  texto: $<HTMLTextAreaElement>("#vacante-texto"),
  contador: $("#vacante-contador"),
  indicador: $("#vacante-indicador"),
  limpiar: $<HTMLButtonElement>("#limpiar-texto"),
  criteriosEstado: $("#criterios-estado"),
  criteriosLista: $("#criterios-lista"),
  analizar: $<HTMLButtonElement>("#analizar"),
  analizarTexto: $("#analizar-texto"),
  restablecer: $<HTMLButtonElement>("#restablecer"),
  accionesError: $("#acciones-error"),
  accionesErrorTexto: $("#acciones-error-texto"),
};

let sesion = "";
let cv: CandidatoResumen | null = null;
let vacante: VacanteResumen | null = null;
let textoDetectado: string | null = null;
let errorVacante: string | null = null;
let detectando = false;
let subiendo = false;
let analizando = false;
let turnoVacante = 0;
let temporizador = 0;

// ---------- Utilidades ----------
function mensajeDe(e: unknown): string {
  return e instanceof ErrorApi ? e.message : "Ocurrió un error inesperado. Inténtalo de nuevo.";
}

function mostrarErrorCv(msg: string | null): void {
  el.cvError.hidden = msg === null;
  el.cvErrorTexto.textContent = msg ?? "";
}

function mostrarErrorAcciones(msg: string | null): void {
  el.accionesError.hidden = msg === null;
  el.accionesErrorTexto.textContent = msg ?? "";
}

function ponerValor(nodo: HTMLElement, valor: string | null): void {
  nodo.textContent = valor || "Por detectar";
  nodo.toggleAttribute("data-vacio", !valor);
}

// ---------- CV ----------
function formacionTexto(c: CandidatoResumen): string {
  const f = c.formacion;
  const estatus = f.estatus ? f.estatus.charAt(0).toUpperCase() + f.estatus.slice(1) : null;
  const detalle = [[estatus, f.anio_egreso].filter(Boolean).join(" "), f.institucion].filter(Boolean).join(" · ");
  if (f.carrera) return detalle ? `${f.carrera} (${detalle})` : f.carrera;
  return detalle || "Formación no detectada";
}

function pintarCv(): void {
  const hay = cv !== null;
  el.cvVacio.hidden = hay || subiendo;
  el.cvCargando.hidden = !subiendo;
  el.cvArchivo.hidden = !hay || subiendo;
  el.cvResumen.hidden = !hay || subiendo;
  el.cvNueva.hidden = !hay || subiendo;
  if (!cv) return;

  const a = cv.archivo;
  $("#cv-nombre").textContent = a.nombre;
  $("#cv-nombre").title = a.nombre;
  $("#cv-meta").textContent = `${a.tamano_kb} KB · ${plural(a.paginas, "página", "páginas")}`;
  $("#cv-paginas").textContent = `Texto en ${a.paginas_con_texto} de ${plural(a.paginas, "página", "páginas")}`;

  $("#cv-institucion").textContent = cv.formacion.institucion ?? "";
  $("#cv-candidato").textContent = cv.nombre ?? "Nombre no detectado";
  $("#cv-formacion").textContent = formacionTexto(cv);

  const habilidades = $("#cv-habilidades");
  vaciar(habilidades);
  if (cv.habilidades.length === 0) {
    habilidades.append(h("p", { class: "cuerpo-sm tinta-2" }, "No se detectaron habilidades técnicas en el documento."));
  } else {
    for (const hab of cv.habilidades) {
      const c = chip(hab.termino);
      c.title = hab.evidencia;
      habilidades.append(c);
    }
  }
  pintarAvisos();
}

function pintarAvisos(): void {
  const caja = $("#cv-avisos");
  const avisos = [...(cv?.avisos ?? []), ...(vacante?.avisos ?? [])];
  vaciar(caja);
  caja.hidden = avisos.length === 0;
  for (const aviso of avisos) caja.append(h("p", { class: "aviso-info" }, ico("info", 18), h("span", null, aviso)));
}

function validarArchivo(f: File): string | null {
  const nombre = f.name.toLowerCase();
  if (!nombre.endsWith(".pdf") && !nombre.endsWith(".txt")) return "Solo se aceptan archivos PDF o TXT.";
  if (f.size > LIMITE_MB * 1024 * 1024) return `El archivo supera el límite de ${LIMITE_MB} MB.`;
  if (f.size === 0) return "El archivo está vacío.";
  return null;
}

async function subirArchivo(f: File): Promise<void> {
  if (subiendo) return;
  const invalido = validarArchivo(f);
  if (invalido) {
    mostrarErrorCv(invalido);
    return;
  }
  mostrarErrorCv(null);
  subiendo = true;
  el.cvCargandoTexto.textContent = "Leyendo tu CV…";
  pintarCv();
  pintarBoton();
  try {
    const r = await api.subirCv(sesion, f);
    cv = r;
    if (r.vacante) vacante = r.vacante;
  } catch (e) {
    await manejarSesionPerdida(e);
    mostrarErrorCv(mensajeDe(e));
  } finally {
    subiendo = false;
    el.cvInput.value = "";
    pintarTodo();
  }
}

async function usarEjemplo(): Promise<void> {
  if (subiendo) return;
  mostrarErrorCv(null);
  subiendo = true;
  el.cvCargandoTexto.textContent = "Cargando el ejemplo…";
  pintarCv();
  try {
    const r = await api.ejemplo(sesion);
    cv = r.cv;
    vacante = r.vacante;
    el.texto.value = r.texto_vacante;
    textoDetectado = r.texto_vacante;
    errorVacante = null;
  } catch (e) {
    await manejarSesionPerdida(e);
    mostrarErrorCv(mensajeDe(e));
  } finally {
    subiendo = false;
    pintarTodo();
  }
}

// ---------- Vacante ----------
function pintarVacante(): void {
  const valor = el.texto.value;
  const n = valor.length;
  el.contador.textContent = plural(n, "carácter", "caracteres");
  vaciar(el.indicador);
  const sep = () => h("span", { class: "vacante__separador", "aria-hidden": "true" }, " • ");
  const vigente = vacante !== null && textoDetectado === valor;

  if (detectando) {
    el.indicador.append(sep(), h("span", { class: "indicador-ok" }, h("span", { class: "spinner" }), "Detectando requisitos…"));
  } else if (errorVacante) {
    el.indicador.append(sep(), h("span", { class: "indicador-error" }, errorVacante));
  } else if (n > 0 && (n < MIN_SUFICIENTE || (vigente && vacante && !vacante.suficiente))) {
    el.indicador.append(sep(), h("span", { class: "indicador-aviso" }, "Agrega más detalle para un análisis confiable"));
  } else if (vigente && vacante?.suficiente) {
    el.indicador.append(
      sep(),
      h("span", { class: "indicador-ok" }, h("span", { class: "punto", "aria-hidden": "true" }), "Información suficiente para un análisis confiable"),
    );
  }

  ponerValor(el.puesto, vacante?.puesto ?? null);
  const mercado = [vacante?.ubicacion, vacante?.modalidad].filter(Boolean).join(" / ");
  ponerValor(el.mercado, mercado || null);

  // Criterios
  vaciar(el.criteriosLista);
  if (!vacante || vacante.requisitos.length === 0) {
    el.criteriosLista.hidden = true;
    el.criteriosEstado.hidden = false;
    el.criteriosEstado.textContent = detectando
      ? "Detectando requisitos…"
      : vacante
        ? "No se identificaron requisitos técnicos. Agrega más detalle a la vacante."
        : "Pega la vacante para identificar los criterios técnicos.";
    return;
  }
  el.criteriosEstado.hidden = true;
  el.criteriosLista.hidden = false;
  for (const r of vacante.requisitos) {
    const nombreIcono = r.vista_previa === "cumple" ? "circle-check" : r.vista_previa === "sin_cv" ? "minus" : "triangle";
    const estadoTexto = {
      cumple: "cumple",
      parcial: "cumple parcialmente",
      falta: "no aparece en tu CV",
      sin_cv: "sin CV para comparar",
    }[r.vista_previa];
    el.criteriosLista.append(
      h(
        "li",
        { class: "criterio", "data-vista": r.vista_previa, title: r.texto_original },
        ico(nombreIcono, 16),
        h("span", null, r.tipo === "deseable" ? `${r.termino} (Deseable)` : r.termino),
        h("span", { class: "sr-only" }, `: ${estadoTexto}`),
      ),
    );
  }
}

async function detectar(): Promise<void> {
  clearTimeout(temporizador);
  const valor = el.texto.value;
  if (valor === textoDetectado) return;
  if (valor.trim().length < MIN_VACANTE) {
    errorVacante = null;
    pintarTodo();
    return;
  }
  const turno = ++turnoVacante;
  detectando = true;
  errorVacante = null;
  pintarTodo();
  try {
    const r = await api.vacante(sesion, valor);
    if (turno !== turnoVacante) return;
    vacante = r;
    textoDetectado = valor;
  } catch (e) {
    if (turno !== turnoVacante) return;
    await manejarSesionPerdida(e);
    errorVacante = mensajeDe(e);
  } finally {
    if (turno === turnoVacante) {
      detectando = false;
      pintarTodo();
    }
  }
}

// ---------- Botón principal ----------
function listo(): boolean {
  return (
    cv !== null &&
    vacante !== null &&
    vacante.suficiente &&
    textoDetectado === el.texto.value &&
    !detectando &&
    !subiendo &&
    !analizando
  );
}

function pintarBoton(): void {
  el.analizar.disabled = !listo();
  el.analizarTexto.textContent = analizando ? "Analizando…" : "Analizar compatibilidad";
  el.analizar.setAttribute("aria-busy", String(analizando));
}

function pintarTodo(): void {
  pintarCv();
  pintarVacante();
  pintarAvisos();
  pintarBoton();
}

async function analizar(): Promise<void> {
  if (!listo()) return;
  analizando = true;
  mostrarErrorAcciones(null);
  pintarBoton();
  try {
    await api.diagnosticar(sesion);
    location.assign("/diagnostico/");
  } catch (e) {
    await manejarSesionPerdida(e);
    mostrarErrorAcciones(mensajeDe(e));
    analizando = false;
    pintarBoton();
  }
}

async function restablecer(): Promise<void> {
  el.restablecer.disabled = true;
  await api.borrar(sesion);
  olvidarSesion();
  cv = null;
  vacante = null;
  textoDetectado = null;
  errorVacante = null;
  turnoVacante++;
  detectando = false;
  el.texto.value = "";
  mostrarErrorCv(null);
  mostrarErrorAcciones(null);
  try {
    const nueva = await api.crearSesion();
    sesion = nueva.session_id;
    guardarSesion(sesion);
    actualizarStepper(null);
  } catch (e) {
    mostrarErrorAcciones(mensajeDe(e));
  }
  el.restablecer.disabled = false;
  pintarTodo();
}

/** Si la sesión caducó, crea otra y conserva lo que haya en pantalla para reintentar. */
async function manejarSesionPerdida(e: unknown): Promise<void> {
  if (e instanceof ErrorApi && e.codigo === "sesion_no_encontrada") {
    const nueva = await api.crearSesion();
    sesion = nueva.session_id;
    guardarSesion(sesion);
    cv = null;
    vacante = null;
    textoDetectado = null;
  }
}

// ---------- Eventos ----------
document.querySelectorAll<HTMLElement>("[data-elegir-archivo]").forEach((b) => b.addEventListener("click", () => el.cvInput.click()));
el.cvInput.addEventListener("change", () => {
  const f = el.cvInput.files?.[0];
  if (f) void subirArchivo(f);
});

document.querySelectorAll<HTMLElement>("[data-soltar]").forEach((zona) => {
  zona.addEventListener("dragover", (e) => {
    e.preventDefault();
    zona.setAttribute("data-arrastrando", "");
  });
  zona.addEventListener("dragleave", () => zona.removeAttribute("data-arrastrando"));
  zona.addEventListener("drop", (e) => {
    e.preventDefault();
    zona.removeAttribute("data-arrastrando");
    const f = e.dataTransfer?.files[0];
    if (f) void subirArchivo(f);
  });
});
// Evita que soltar un archivo fuera de la zona lo abra en la pestaña.
window.addEventListener("dragover", (e) => e.preventDefault());
window.addEventListener("drop", (e) => e.preventDefault());

el.usarEjemplo.addEventListener("click", () => void usarEjemplo());

el.texto.addEventListener("input", () => {
  errorVacante = null;
  clearTimeout(temporizador);
  temporizador = window.setTimeout(() => void detectar(), ESPERA_MS);
  pintarVacante();
  pintarBoton();
});
el.texto.addEventListener("paste", () => {
  clearTimeout(temporizador);
  window.setTimeout(() => void detectar(), 0);
});
el.texto.addEventListener("blur", () => void detectar());

el.limpiar.addEventListener("click", () => {
  el.texto.value = "";
  errorVacante = null;
  clearTimeout(temporizador);
  pintarTodo();
  el.texto.focus();
});

el.analizar.addEventListener("click", () => void analizar());
el.restablecer.addEventListener("click", () => void restablecer());

// ---------- Inicio ----------
function restaurar(estado: EstadoSesion | null): void {
  if (!estado) return;
  cv = estado.candidato;
  vacante = estado.vacante;
  if (estado.texto_vacante) {
    el.texto.value = estado.texto_vacante;
    textoDetectado = estado.texto_vacante;
  }
}

async function iniciar(): Promise<void> {
  pintarTodo();
  try {
    const r = await asegurarSesion();
    sesion = r.id;
    restaurar(r.estado);
    actualizarStepper(r.estado);
  } catch (e) {
    mostrarErrorCv(mensajeDe(e));
  }
  pintarTodo();
}

void iniciar();
