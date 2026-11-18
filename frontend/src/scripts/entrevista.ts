// Entrevista por voz (/entrevista). Protocolo: docs/CONTRATO_API.md §2.
import {
  api, ErrorApi, olvidarSesion, salud, sesionORedirigir, urlWs,
  type EstadoSesion, type WsCliente, type WsServidor,
} from "../lib/api";
import { $, activarAcordeones, h } from "../lib/dom";
import { mmss, numeroDecimal, plural } from "../lib/formato";

type Vista = "conectando" | "reclutador" | "esperando" | "grabando" | "transcribiendo" | "pensando" | "terminada";
type EstadoServidor = "conectando" | "reclutador_hablando" | "esperando" | "transcribiendo" | "pensando";
type ModoInicio = "nueva" | "reanudar";

const MIN_GRABACION_MS = 500;
const ESPERA_RESULTADOS_MS = 2000;

const el = {
  preparar: $("#preparar"),
  prepCargando: $("#preparar-cargando"),
  prepContenido: $("#preparar-contenido"),
  prepTitulo: $("#preparar-titulo"),
  prepTexto: $("#preparar-texto"),
  comenzar: $<HTMLButtonElement>("#comenzar"),
  comenzarTexto: $("#comenzar-texto"),
  desdeCero: $<HTMLButtonElement>("#desde-cero"),
  irResultados: $<HTMLAnchorElement>("#ir-resultados"),
  probarMic: $<HTMLButtonElement>("#probar-mic"),
  pruebaEstado: $("#prueba-mic-estado"),
  medidorPrueba: $("#medidor-prueba"),
  alertaMic: $("#alerta-mic"),
  reintentarMic: $<HTMLButtonElement>("#reintentar-mic"),
  alertaConexion: $("#alerta-conexion"),
  alertaConexionTexto: $("#alerta-conexion-texto"),
  reconectar: $<HTMLButtonElement>("#reconectar"),
  sala: $("#sala"),
  estadoChip: $("#estado-chip"),
  estadoTexto: $("#estado-texto"),
  preguntaId: $("#pregunta-id"),
  preguntaRepregunta: $("#pregunta-repregunta"),
  preguntaTexto: $("#pregunta-texto"),
  zonaMic: $("#zona-mic"),
  medidor: $("#medidor"),
  mic: $<HTMLButtonElement>("#mic"),
  micTiempo: $("#mic-tiempo"),
  micTiempoTexto: $("#mic-tiempo-texto"),
  micSpinner: $("#mic-spinner"),
  micLinea1: $("#mic-linea1-texto"),
  micLinea2: $("#mic-linea2"),
  micMensaje: $("#mic-mensaje"),
  tactil: $("#tactil-acciones"),
  reiniciarGrab: $<HTMLButtonElement>("#reiniciar-grabacion"),
  descartarGrab: $<HTMLButtonElement>("#descartar-grabacion"),
  atajos: $("#atajos"),
  escrito: $("#escrito"),
  escribirToggle: $<HTMLButtonElement>("#escribir-toggle"),
  formTexto: $<HTMLFormElement>("#form-texto"),
  respuestaTexto: $<HTMLTextAreaElement>("#respuesta-texto"),
  respuestaContador: $("#respuesta-contador"),
  cancelarTexto: $<HTMLButtonElement>("#cancelar-texto"),
  terminada: $("#terminada"),
  terminadaTexto: $("#terminada-texto"),
  verResultados: $<HTMLAnchorElement>("#ver-resultados"),
  volverEmpezar: $<HTMLButtonElement>("#volver-empezar"),
  turnos: $("#turnos"),
  turnosN: $("#turnos-n"),
  verTranscripcion: $<HTMLButtonElement>("#ver-transcripcion"),
  verTranscripcionTexto: $("#ver-transcripcion-texto"),
  colapsar: $<HTMLButtonElement>("#colapsar"),
  cerrarHoja: $<HTMLButtonElement>("#cerrar-hoja"),
  veloHoja: $("#velo-hoja"),
  latencia: $("#latencia"),
  modelo: $("#modelo"),
  subPuesto: $("#sub-puesto"),
  segmentos: $("#segmentos"),
  modalTerminar: $<HTMLDialogElement>("#modal-terminar"),
  confirmarTerminar: $<HTMLButtonElement>("#confirmar-terminar"),
};

const tactil = window.matchMedia("(pointer: coarse)").matches;
const menosMovimiento = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const esMovil = () => window.matchMedia("(max-width: 767.98px)").matches;

// ---------- Estado ----------
let sesion = "";
let ws: WebSocket | null = null;
let modoInicio: ModoInicio = "nueva";
let servidor: EstadoServidor = "conectando";
let enSala = false;
let terminadaVista = false;
let finRecibido: { respondidas: number; motivo: string } | null = null;
let cerrandoPorUsuario = false;
let respondidas = 0;
let maxAudioS = 120;
let candidato: string | null = null;
let total = 0;
let indice = 0;
let t0: number | null = null;
let relojId = 0;
let transcripcionVisible = true;

// Audio de salida
let ctx: AudioContext | null = null;
const cola: AudioBuffer[] = [];
let fuente: AudioBufferSourceNode | null = null;
let generacion = 0;
let cadenaDecodificacion: Promise<void> = Promise.resolve();
let audioPendiente: number | null = null; // seq del texto_reclutador que espera su WAV
let turnoBuffers: AudioBuffer[] = [];
let ultimoTurno: AudioBuffer[] = [];
let alTerminarAudio: (() => void) | null = null;

// Micrófono
let stream: MediaStream | null = null;
let analizador: AnalyserNode | null = null;
let sinMicrofono = false;
let grabador: MediaRecorder | null = null;
let trozos: Blob[] = [];
let inicioGrabacion = 0;
let descartar = false;
let reiniciarTras = false;
let grabacionId = 0;
let medidorId = 0;

// Transcripción
let turnoReclutador: HTMLElement | null = null;
let oracionesTurno: string[] = [];
let nTurnos = 0;

// ---------- Utilidades ----------
const reproduciendo = () => fuente !== null || cola.length > 0;
const conectado = () => ws !== null && ws.readyState === WebSocket.OPEN;

function enviar(m: WsCliente | ArrayBuffer): void {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  ws.send(m instanceof ArrayBuffer ? m : JSON.stringify(m));
}

function aviso(msg: string): void {
  el.micMensaje.textContent = msg;
}

function segundos(): number {
  return t0 === null ? 0 : (performance.now() - t0) / 1000;
}

function ajustarReloj(t: number): void {
  t0 = performance.now() - t * 1000;
}

function vista(): Vista {
  if (terminadaVista) return "terminada";
  if (grabador?.state === "recording") return "grabando";
  if (servidor === "transcribiendo") return "transcribiendo";
  if (reproduciendo() || servidor === "reclutador_hablando") return "reclutador";
  if (servidor === "pensando") return "pensando";
  if (servidor === "conectando") return "conectando";
  return "esperando";
}

function puedeResponder(v = vista()): boolean {
  return conectado() && !finRecibido && (v === "reclutador" || v === "esperando");
}

function puedeRepetir(v = vista()): boolean {
  return ultimoTurno.length > 0 && (v === "reclutador" || v === "esperando" || v === "pensando" || v === "terminada");
}

// ---------- Pintado ----------
const CHIP: Record<Vista, string> = {
  conectando: "Conectando…",
  reclutador: "Reclutador hablando",
  esperando: "Esperando tu respuesta",
  grabando: "Esperando tu respuesta",
  transcribiendo: "Procesando audio",
  pensando: "Pensando…",
  terminada: "Entrevista terminada",
};

let ultimaVista: Vista | null = null;

function pintar(): void {
  const v = vista();
  if (v !== ultimaVista) {
    el.estadoChip.dataset.estado = v;
    el.estadoTexto.textContent = CHIP[v];
    ultimaVista = v;
  }
  el.zonaMic.dataset.vista = v;
  el.zonaMic.toggleAttribute("data-sin-mic", sinMicrofono);
  el.alertaMic.hidden = !sinMicrofono || !enSala || terminadaVista;

  // Micrófono
  const grabando = v === "grabando";
  el.mic.disabled = !(grabando || puedeResponder(v));
  // Sin permiso el botón conserva su aspecto (captura 05) pero se anuncia como no disponible;
  // al activarlo se explica qué hacer en lugar de grabar.
  if (sinMicrofono && !el.mic.disabled) el.mic.setAttribute("aria-disabled", "true");
  else el.mic.removeAttribute("aria-disabled");
  el.mic.setAttribute("aria-pressed", String(grabando));
  el.micTiempo.hidden = !grabando;
  el.micSpinner.hidden = v !== "transcribiendo";
  el.tactil.hidden = !(tactil && grabando);

  let l1 = tactil ? "Toca para responder" : "Mantén presionado para responder";
  let l2 = "o mantén presionada la barra espaciadora (Espacio)";
  let etiquetaMic = l1;
  if (grabando) {
    l1 = tactil ? `Grabando · ${el.micTiempoTexto.textContent ?? ""}` : "Escuchando… suelta para enviar tu respuesta";
    l2 = tactil ? "Toca para enviar" : "o suelta la barra espaciadora (Espacio)";
    etiquetaMic = tactil ? "Toca para enviar tu respuesta" : "Suelta para enviar tu respuesta";
  } else if (v === "transcribiendo") {
    l1 = "Transcribiendo tu respuesta…";
    l2 = "El procesamiento local tomará unos instantes";
    etiquetaMic = "Micrófono deshabilitado: transcribiendo";
  } else if (v === "pensando") {
    l1 = "Espera tu turno";
    l2 = "El reclutador está preparando la siguiente pregunta";
    etiquetaMic = "Micrófono deshabilitado: espera tu turno";
  } else if (v === "conectando") {
    l1 = "Conectando con el reclutador…";
    l2 = "Esto tarda unos segundos";
    etiquetaMic = "Micrófono deshabilitado: conectando";
  } else if (sinMicrofono) {
    l1 = "Micrófono no disponible";
    l2 = "Responde por escrito o reintenta el permiso";
    etiquetaMic = "Micrófono no disponible";
  }
  el.micLinea1.textContent = l1;
  el.micLinea2.textContent = l2;
  el.mic.setAttribute("aria-label", etiquetaMic);

  // Atajos: Espacio, R, T según §6.2
  const atajo = (n: string) => el.atajos.querySelector<HTMLElement>(`[data-atajo="${n}"]`);
  const esp = atajo("espacio");
  const r = atajo("r");
  if (esp) {
    esp.toggleAttribute("data-grabando", grabando);
    esp.toggleAttribute("data-inactivo", !grabando && (sinMicrofono || !puedeResponder(v)));
    const etq = esp.querySelector("[data-etiqueta]");
    if (etq) etq.textContent = grabando ? "Grabando…" : "Hablar";
  }
  r?.toggleAttribute("data-inactivo", !puedeRepetir(v));

  document.querySelectorAll<HTMLButtonElement>('[data-accion="repetir"]').forEach((b) => (b.disabled = !puedeRepetir(v)));
  document.querySelectorAll<HTMLButtonElement>('[data-accion="terminar"]').forEach((b) => (b.disabled = !enSala || !!finRecibido));

  // Respuesta por escrito y fin
  const escritoDisponible = puedeResponder(v);
  el.escrito.hidden = !escritoDisponible && el.formTexto.hidden;
  el.escribirToggle.hidden = !escritoDisponible;
  if (!escritoDisponible && !el.formTexto.hidden && v !== "grabando") cerrarFormulario();
  el.zonaMic.hidden = terminadaVista;
  el.terminada.hidden = !terminadaVista;
}

function pintarProgreso(): void {
  const texto = total ? `Pregunta ${indice} de ${total}` : "Pregunta – de –";
  document.querySelectorAll<HTMLElement>("[data-pregunta-n]").forEach((n) => (n.textContent = texto));
  const segs: HTMLElement[] = [];
  for (let i = 1; i <= total; i++) {
    segs.push(h("span", { "data-estado": i < indice ? "hecho" : i === indice ? "actual" : "pendiente" }));
  }
  el.segmentos.replaceChildren(...segs);
}

function pintarReloj(): void {
  const txt = mmss(segundos());
  document.querySelectorAll<HTMLElement>("[data-tiempo]").forEach((n) => (n.textContent = txt));
  if (grabador?.state === "recording") {
    el.micTiempoTexto.textContent = mmss((performance.now() - inicioGrabacion) / 1000);
    if (tactil) el.micLinea1.textContent = `Grabando · ${el.micTiempoTexto.textContent}`;
  }
}

// ---------- Transcripción ----------
function contarTurno(): void {
  nTurnos++;
  el.turnos.querySelector(".turnos__vacio")?.remove();
  el.turnosN.textContent = plural(nTurnos, "turno", "turnos");
  el.verTranscripcionTexto.textContent = `Ver transcripción (${nTurnos})`;
}

function nuevoTurno(quien: "reclutador" | "candidato", t: number, textoTurno: string, nota?: string): HTMLElement {
  el.turnos.querySelectorAll("[data-actual]").forEach((n) => n.removeAttribute("data-actual"));
  const nombre = quien === "reclutador" ? "Reclutador técnico" : candidato ? `${candidato} (Tú)` : "Tú";
  const articulo = h(
    "li",
    { class: "turno", "data-quien": quien, "data-actual": true },
    h(
      "div",
      { class: "turno__cabecera" },
      h("span", { class: "turno__nombre" }, nombre, h("span", { class: "punto", "aria-hidden": "true" })),
      h("time", null, mmss(t)),
    ),
    h("p", { class: "turno__texto" }, textoTurno),
    nota ? h("p", { class: "turno__nota" }, nota) : null,
  );
  el.turnos.append(articulo);
  contarTurno();
  el.turnos.scrollTop = el.turnos.scrollHeight;
  return articulo;
}

function agregarOracion(texto: string, t: number): void {
  if (!turnoReclutador) {
    turnoReclutador = nuevoTurno("reclutador", t, texto);
    oracionesTurno = [texto];
    turnoBuffers = [];
    ultimoTurno = turnoBuffers;
  } else {
    oracionesTurno.push(texto);
    const p = turnoReclutador.querySelector(".turno__texto");
    if (p) p.textContent = oracionesTurno.join(" ");
    el.turnos.scrollTop = el.turnos.scrollHeight;
  }
  // Texto de la tarjeta: desde la primera oración con "¿" hasta el final del turno (§6.2).
  const desde = oracionesTurno.findIndex((o) => o.includes("¿"));
  if (desde >= 0) el.preguntaTexto.textContent = oracionesTurno.slice(desde).join(" ");
}

function cerrarTurnoReclutador(): void {
  turnoReclutador = null;
  oracionesTurno = [];
}

function alternarTranscripcion(forzar?: boolean): void {
  if (esMovil()) {
    const abrir = forzar ?? !el.sala.hasAttribute("data-hoja-abierta");
    el.sala.toggleAttribute("data-hoja-abierta", abrir);
    el.veloHoja.hidden = !abrir;
    el.verTranscripcion.setAttribute("aria-expanded", String(abrir));
    if (abrir) el.cerrarHoja.focus();
    else el.verTranscripcion.focus();
    return;
  }
  transcripcionVisible = forzar ?? !transcripcionVisible;
  el.sala.toggleAttribute("data-colapsada", !transcripcionVisible);
  el.colapsar.setAttribute("aria-expanded", String(transcripcionVisible));
  el.colapsar.setAttribute("aria-label", transcripcionVisible ? "Ocultar transcripción" : "Mostrar transcripción");
  document.querySelectorAll<HTMLElement>("[data-texto-transcripcion]").forEach((n) => {
    n.textContent = transcripcionVisible ? "Ocultar transcripción" : "Mostrar transcripción";
  });
}

// ---------- Reproducción (cola emparejada por seq/con_audio) ----------
function detenerAudio(): void {
  generacion++;
  cola.length = 0;
  if (fuente) {
    fuente.onended = null;
    try {
      fuente.stop();
    } catch {
      /* ya detenido */
    }
    fuente = null;
  }
  pintar();
  revisarFinAudio();
}

function siguienteAudio(): void {
  if (fuente || !ctx) return;
  const buf = cola.shift();
  if (!buf) {
    pintar();
    revisarFinAudio();
    return;
  }
  const src = ctx.createBufferSource();
  src.buffer = buf;
  src.connect(ctx.destination);
  src.onended = () => {
    if (fuente === src) fuente = null;
    siguienteAudio();
  };
  fuente = src;
  src.start();
  pintar();
}

function encolar(buf: AudioBuffer): void {
  cola.push(buf);
  siguienteAudio();
}

function recibirAudio(datos: ArrayBuffer): void {
  if (audioPendiente === null || !ctx) return; // frame sin texto que lo anuncie: se ignora
  audioPendiente = null;
  const gen = generacion;
  const destino = turnoBuffers;
  const contexto = ctx;
  cadenaDecodificacion = cadenaDecodificacion.then(async () => {
    try {
      const buf = await contexto.decodeAudioData(datos);
      destino.push(buf);
      if (gen === generacion) encolar(buf);
    } catch {
      aviso("No se pudo reproducir un fragmento del audio. El texto está en la transcripción.");
    }
  });
}

function repetirAudio(): void {
  if (!puedeRepetir()) return;
  const buffers = [...ultimoTurno];
  detenerAudio();
  void ctx?.resume();
  for (const b of buffers) encolar(b);
}

function revisarFinAudio(): void {
  if (!reproduciendo() && alTerminarAudio) {
    const f = alTerminarAudio;
    alTerminarAudio = null;
    f();
  }
}

// ---------- Micrófono ----------
async function pedirMicrofono(): Promise<boolean> {
  if (stream) return true;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    sinMicrofono = false;
    ctx ??= new AudioContext();
    analizador = ctx.createAnalyser();
    analizador.fftSize = 256;
    analizador.smoothingTimeConstant = 0.6;
    ctx.createMediaStreamSource(stream).connect(analizador);
    return true;
  } catch {
    sinMicrofono = true;
    return false;
  } finally {
    pintar();
  }
}

/** Nivel real del micrófono repartido en las barras del medidor. */
function animarMedidor(medidor: HTMLElement, alto: number, minimo: number): void {
  cancelAnimationFrame(medidorId);
  if (!analizador) return;
  const barras = [...medidor.children] as HTMLElement[];
  const datos = new Uint8Array(analizador.frequencyBinCount);
  const paso = () => {
    if (!analizador) return;
    analizador.getByteFrequencyData(datos);
    // Onda simétrica como en la captura 06: el centro muestra las frecuencias graves (voz) y los
    // extremos las agudas. Cada mitad reparte las mismas bandas reales del analizador.
    const util = Math.floor(datos.length * 0.6);
    const mitad = Math.ceil(barras.length / 2);
    const porBarra = Math.max(1, Math.floor(util / mitad));
    const centro = (barras.length - 1) / 2;
    barras.forEach((b, i) => {
      const banda = Math.min(mitad - 1, Math.floor(Math.abs(i - centro)));
      let suma = 0;
      for (let j = 0; j < porBarra; j++) suma += datos[banda * porBarra + j] ?? 0;
      const nivel = suma / porBarra / 255;
      b.style.height = `${Math.round(minimo + nivel * (alto - minimo))}px`;
    });
    medidorId = requestAnimationFrame(paso);
  };
  if (menosMovimiento) {
    barras.forEach((b) => (b.style.height = `${Math.round(alto / 2)}px`));
    return;
  }
  paso();
}

function detenerMedidor(medidor: HTMLElement): void {
  cancelAnimationFrame(medidorId);
  [...medidor.children].forEach((b) => (b as HTMLElement).style.removeProperty("height"));
  medidor.removeAttribute("data-vivo");
}

function tipoGrabacion(): string | undefined {
  return ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/webm"].find((t) => MediaRecorder.isTypeSupported(t));
}

function empezarGrabacion(): void {
  if (!stream || grabador?.state === "recording" || !puedeResponder()) return;
  detenerAudio(); // el candidato toma el turno
  cerrarFormulario();
  aviso("");
  const tipo = tipoGrabacion();
  const rec = new MediaRecorder(stream, tipo ? { mimeType: tipo } : undefined);
  const id = ++grabacionId;
  trozos = [];
  descartar = false;
  rec.ondataavailable = (e) => {
    if (e.data.size) trozos.push(e.data);
  };
  rec.onstop = () => void alDetenerGrabacion(rec, id);
  grabador = rec;
  inicioGrabacion = performance.now();
  rec.start();
  el.micTiempoTexto.textContent = "00:00";
  animarMedidor(el.medidor, 44, 6);
  pintar();
}

function terminarGrabacion(opciones: { descartar?: boolean; reiniciar?: boolean } = {}): void {
  if (grabador?.state !== "recording") return;
  descartar = !!opciones.descartar;
  reiniciarTras = !!opciones.reiniciar;
  grabador.stop();
}

async function alDetenerGrabacion(rec: MediaRecorder, id: number): Promise<void> {
  detenerMedidor(el.medidor);
  const duracion = performance.now() - inicioGrabacion;
  const partes = trozos;
  trozos = [];
  if (id !== grabacionId) return;
  grabador = null;
  if (descartar) {
    descartar = false;
    if (reiniciarTras) {
      reiniciarTras = false;
      empezarGrabacion();
      return;
    }
    aviso("Grabación descartada.");
    pintar();
    return;
  }
  if (duracion < MIN_GRABACION_MS) {
    aviso(tactil ? "La grabación fue muy corta. Toca, responde y vuelve a tocar para enviar." : "La grabación fue muy corta. Mantén presionado mientras hablas.");
    pintar();
    return;
  }
  if (!conectado()) {
    aviso("Se perdió la conexión; tu respuesta no se envió.");
    pintar();
    return;
  }
  const blob = new Blob(partes, { type: rec.mimeType || "audio/webm" });
  servidor = "transcribiendo";
  pintar();
  enviar(await blob.arrayBuffer());
}

// Duración máxima de una respuesta (MAX_AUDIO_S del servidor).
window.setInterval(() => {
  if (grabador?.state === "recording" && performance.now() - inicioGrabacion >= maxAudioS * 1000) {
    terminarGrabacion();
    aviso(`Se alcanzó el máximo de ${maxAudioS} s por respuesta; se envió lo grabado.`);
  }
}, 250);

// ---------- Respuesta por escrito ----------
function abrirFormulario(): void {
  el.formTexto.hidden = false;
  el.escribirToggle.setAttribute("aria-expanded", "true");
  el.escrito.hidden = false;
  el.respuestaTexto.focus();
}

function cerrarFormulario(): void {
  el.formTexto.hidden = true;
  el.escribirToggle.setAttribute("aria-expanded", "false");
}

function enviarTexto(): void {
  const texto = el.respuestaTexto.value.trim();
  if (!texto) {
    el.respuestaTexto.focus();
    return;
  }
  if (!puedeResponder()) {
    aviso("Espera tu turno para enviar la respuesta.");
    return;
  }
  detenerAudio();
  enviar({ type: "text_answer", text: texto });
  servidor = "pensando";
  el.respuestaTexto.value = "";
  actualizarContador();
  cerrarFormulario();
  aviso("");
  pintar();
}

function actualizarContador(): void {
  el.respuestaContador.textContent = `${el.respuestaTexto.value.length} / ${el.respuestaTexto.maxLength}`;
}

// ---------- WebSocket ----------
function conectar(modo: ModoInicio): void {
  ws?.close();
  servidor = "conectando";
  audioPendiente = null;
  cerrarTurnoReclutador();
  el.alertaConexion.hidden = true;
  const sock = new WebSocket(urlWs(sesion));
  sock.binaryType = "arraybuffer";
  ws = sock;
  sock.onopen = () => {
    enviar({ type: "start", modo });
    pintar();
  };
  sock.onmessage = (ev: MessageEvent<string | ArrayBuffer>) => {
    if (ws !== sock) return;
    if (typeof ev.data !== "string") {
      recibirAudio(ev.data);
      return;
    }
    let msg: WsServidor;
    try {
      msg = JSON.parse(ev.data) as WsServidor;
    } catch {
      return;
    }
    manejar(msg);
  };
  sock.onclose = (ev) => {
    if (ws !== sock) return;
    ws = null;
    if (grabador?.state === "recording") terminarGrabacion({ descartar: true });
    if (finRecibido) return;
    servidor = "esperando";
    let texto = "Se perdió la conexión con el servidor local. Tus respuestas se conservaron; puedes reconectar y continuar.";
    if (ev.code === 4404) {
      olvidarSesion();
      location.replace("/");
      return;
    }
    if (ev.code === 4409) {
      location.replace("/diagnostico/");
      return;
    }
    if (ev.code === 4429) texto = "La entrevista ya está abierta en otra pestaña. Ciérrala y vuelve a intentarlo.";
    if (ev.code === 1008) texto = "El servidor rechazó la conexión desde este origen. Abre el simulador desde http://localhost.";
    el.alertaConexionTexto.textContent = texto;
    el.alertaConexion.hidden = false;
    pintar();
  };
}

function manejar(m: WsServidor): void {
  switch (m.type) {
    case "sesion":
      total = m.total;
      indice = Math.max(1, m.indice_inicial);
      candidato = m.candidato;
      t0 ??= performance.now();
      el.modelo.textContent = `Modelo: ${m.modelo}`;
      el.subPuesto.textContent = `Puesto: ${[m.puesto, m.empresa].filter(Boolean).join(" · ") || "—"}`;
      pintarProgreso();
      break;
    case "pregunta":
      total = m.total;
      indice = m.indice;
      el.preguntaId.textContent = `ID: ${m.id}`;
      el.preguntaRepregunta.hidden = !m.es_repregunta;
      el.preguntaTexto.textContent = m.pregunta_semilla;
      document.querySelectorAll<HTMLElement>("[data-guia]").forEach((g) => (g.textContent = m.guia));
      pintarProgreso();
      break;
    case "estado":
      servidor = m.valor;
      if (m.valor !== "reclutador_hablando") detenerAudio();
      break;
    case "texto_reclutador":
      ajustarReloj(m.t);
      agregarOracion(m.texto, m.t);
      audioPendiente = m.con_audio ? m.seq : null;
      break;
    case "latencias":
      if (m.stt_s !== null) el.latencia.textContent = `Latencia STT: ${numeroDecimal(m.stt_s)} s`;
      break;
    case "fin_turno":
      servidor = "esperando";
      break;
    case "transcripcion":
      ajustarReloj(m.t);
      cerrarTurnoReclutador();
      respondidas++;
      nuevoTurno(
        "candidato",
        m.t,
        m.texto,
        m.origen === "texto" ? "Respuesta por escrito" : m.duracion_s !== null ? `Respuesta por voz · ${numeroDecimal(m.duracion_s)} s` : undefined,
      );
      break;
    case "error":
      // sigue_fin_turno=true: llega fin_turno después. false: el estado del servidor no cambió.
      if (m.codigo !== "ya_iniciada") aviso(m.mensaje);
      break;
    case "fin_entrevista":
      finRecibido = { respondidas: m.respondidas, motivo: m.motivo };
      if (grabador?.state === "recording") terminarGrabacion({ descartar: true });
      cerrarFormulario();
      alTerminarAudio = mostrarTerminada;
      revisarFinAudio();
      break;
  }
  pintar();
}

function mostrarTerminada(): void {
  if (!finRecibido) return;
  terminadaVista = true;
  servidor = "esperando";
  const n = finRecibido.respondidas;
  el.verResultados.hidden = n === 0;
  el.volverEmpezar.hidden = n > 0;
  if (n > 0) {
    el.terminadaTexto.textContent = `Respondiste ${plural(n, "pregunta", "preguntas")}. Te llevaremos a los resultados en unos segundos.`;
    window.setTimeout(() => location.assign("/resultados/"), ESPERA_RESULTADOS_MS);
  } else {
    el.terminadaTexto.textContent = "No respondiste ninguna pregunta, así que no hay nada que evaluar. Puedes volver a empezar cuando quieras.";
  }
  clearInterval(relojId);
  pintar();
  (n > 0 ? el.verResultados : el.volverEmpezar).focus();
}

function terminarEntrevista(): void {
  el.modalTerminar.close();
  if (!conectado()) {
    location.assign(respondidas > 0 ? "/resultados/" : "/diagnostico/");
    return;
  }
  cerrandoPorUsuario = true;
  if (grabador?.state === "recording") terminarGrabacion({ descartar: true });
  detenerAudio();
  enviar({ type: "end" });
}

// ---------- Inicio ----------
async function comenzar(modo: ModoInicio): Promise<void> {
  el.comenzar.disabled = true;
  el.desdeCero.disabled = true;
  ctx ??= new AudioContext();
  await ctx.resume().catch(() => undefined); // gesto del usuario: habilita la reproducción
  await pedirMicrofono();
  detenerMedidor(el.medidorPrueba);
  modoInicio = modo;
  enSala = true;
  el.preparar.hidden = true;
  el.sala.hidden = false;
  t0 = null;
  relojId = window.setInterval(pintarReloj, 500);
  conectar(modo);
  pintar();
}

async function probarMicrofono(): Promise<void> {
  el.probarMic.disabled = true;
  const ok = await pedirMicrofono();
  if (ok) {
    el.pruebaEstado.textContent = "Micrófono listo. Habla y verás el medidor moverse.";
    el.medidorPrueba.setAttribute("data-vivo", "");
    animarMedidor(el.medidorPrueba, 24, 4);
    el.probarMic.hidden = true;
  } else {
    el.pruebaEstado.textContent = "No hay acceso al micrófono. Puedes comenzar de todos modos y responder por escrito.";
    el.probarMic.disabled = false;
  }
}

function prepararPantalla(estado: EstadoSesion, forzarNueva: boolean): void {
  el.prepCargando.hidden = true;
  el.prepContenido.hidden = false;
  const reanudable = (estado.entrevista === "interrumpida" || estado.entrevista === "activa") && !forzarNueva;
  const terminada = estado.entrevista === "terminada" && !forzarNueva;
  if (reanudable) {
    el.prepTitulo.textContent = "Tienes una entrevista en curso";
    el.prepTexto.textContent = `Llevas ${plural(estado.respondidas, "respuesta", "respuestas")}. Puedes continuar desde la siguiente pregunta o empezar de nuevo.`;
    el.comenzarTexto.textContent = "Continuar entrevista";
    el.desdeCero.hidden = false;
    modoInicio = "reanudar";
  } else if (terminada) {
    el.prepTitulo.textContent = "Ya terminaste esta entrevista";
    el.prepTexto.textContent = "Puedes ver tus resultados o repetir la entrevista con el mismo plan de preguntas.";
    el.comenzarTexto.textContent = "Repetir entrevista";
    el.irResultados.hidden = estado.respondidas === 0;
    modoInicio = "nueva";
  } else {
    el.prepTitulo.textContent = "Listo para comenzar";
    el.prepTexto.textContent =
      "El reclutador te hará preguntas técnicas basadas en tu diagnóstico. Al pulsar el botón, el navegador te pedirá permiso para usar el micrófono.";
    el.comenzarTexto.textContent = "Comenzar entrevista";
    modoInicio = "nueva";
  }
  el.comenzar.focus();
}

async function iniciar(): Promise<void> {
  sesion = sesionORedirigir();
  activarAcordeones();
  pintar();
  salud()
    .then((s) => {
      maxAudioS = s.max_audio_s;
      el.respuestaTexto.maxLength = s.max_texto;
      actualizarContador();
      if (el.modelo.textContent === "Modelo: —") el.modelo.textContent = `Modelo: ${s.modelo}`;
    })
    .catch(() => undefined);
  try {
    const estado = await api.estado(sesion);
    if (!estado.diagnostico_listo) {
      location.replace("/");
      return;
    }
    const forzarNueva = new URLSearchParams(location.search).get("modo") === "nueva";
    prepararPantalla(estado, forzarNueva);
    // Si el permiso ya estaba concedido, activa la prueba sin preguntar.
    navigator.permissions
      ?.query({ name: "microphone" as PermissionName })
      .then((p) => {
        if (p.state === "granted") void probarMicrofono();
      })
      .catch(() => undefined);
  } catch (e) {
    if (e instanceof ErrorApi && e.status === 404) {
      location.replace("/");
      return;
    }
    el.prepCargando.textContent = e instanceof ErrorApi ? e.message : "No se pudo cargar la entrevista.";
  }
}

// ---------- Eventos ----------
el.comenzar.addEventListener("click", () => void comenzar(modoInicio));
el.desdeCero.addEventListener("click", () => void comenzar("nueva"));
el.probarMic.addEventListener("click", () => void probarMicrofono());
el.reconectar.addEventListener("click", () => conectar("reanudar"));
el.reintentarMic.addEventListener("click", async () => {
  el.reintentarMic.disabled = true;
  const ok = await pedirMicrofono();
  el.reintentarMic.disabled = false;
  aviso(ok ? "Micrófono listo." : "El navegador sigue bloqueando el micrófono. Revisa el permiso en el icono junto a la dirección.");
});
el.volverEmpezar.addEventListener("click", () => location.assign("/entrevista/?modo=nueva"));

// Push-to-talk con puntero; modo táctil por toque.
function micBloqueado(): boolean {
  if (!sinMicrofono || grabador?.state === "recording") return false;
  aviso("El micrófono está bloqueado. Usa «Reintentar permiso» o responde por escrito.");
  el.reintentarMic.focus();
  return true;
}

el.mic.addEventListener("pointerdown", (e) => {
  if (el.mic.disabled || e.button !== 0) return;
  e.preventDefault();
  if (micBloqueado()) return;
  if (tactil || e.pointerType === "touch") {
    if (grabador?.state === "recording") terminarGrabacion();
    else empezarGrabacion();
    return;
  }
  el.mic.setPointerCapture(e.pointerId);
  empezarGrabacion();
});
const soltar = (e: PointerEvent) => {
  if (tactil || e.pointerType === "touch") return;
  terminarGrabacion();
};
el.mic.addEventListener("pointerup", soltar);
el.mic.addEventListener("pointercancel", soltar);
el.mic.addEventListener("contextmenu", (e) => e.preventDefault());
// Activación por teclado (Enter) en el botón: alterna.
el.mic.addEventListener("click", (e) => {
  if (e.detail !== 0 || el.mic.disabled || micBloqueado()) return;
  if (grabador?.state === "recording") terminarGrabacion();
  else empezarGrabacion();
});
el.reiniciarGrab.addEventListener("click", () => terminarGrabacion({ descartar: true, reiniciar: true }));
el.descartarGrab.addEventListener("click", () => terminarGrabacion({ descartar: true }));

document.querySelectorAll<HTMLElement>('[data-accion="repetir"]').forEach((b) => b.addEventListener("click", repetirAudio));
document.querySelectorAll<HTMLElement>('[data-accion="transcripcion"]').forEach((b) => b.addEventListener("click", () => alternarTranscripcion()));
document.querySelectorAll<HTMLElement>('[data-accion="terminar"]').forEach((b) =>
  b.addEventListener("click", () => {
    if (!enSala) return;
    el.modalTerminar.showModal();
  }),
);
el.confirmarTerminar.addEventListener("click", terminarEntrevista);
el.colapsar.addEventListener("click", () => alternarTranscripcion());
el.verTranscripcion.addEventListener("click", () => alternarTranscripcion(true));
el.cerrarHoja.addEventListener("click", () => alternarTranscripcion(false));
el.veloHoja.addEventListener("click", () => alternarTranscripcion(false));

el.escribirToggle.addEventListener("click", () => (el.formTexto.hidden ? abrirFormulario() : cerrarFormulario()));
el.cancelarTexto.addEventListener("click", () => {
  cerrarFormulario();
  el.escribirToggle.focus();
  pintar();
});
el.formTexto.addEventListener("submit", (e) => {
  e.preventDefault();
  enviarTexto();
});
el.respuestaTexto.addEventListener("input", actualizarContador);
el.respuestaTexto.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    enviarTexto();
  }
});

// Atajos: Espacio (mantener), R y T. No actúan con el foco en un campo de texto o con un modal abierto.
function escribiendo(): boolean {
  const a = document.activeElement;
  if (a instanceof HTMLTextAreaElement || a instanceof HTMLInputElement || a instanceof HTMLSelectElement) return true;
  if (a instanceof HTMLElement && a.isContentEditable) return true;
  // Con el foco en otro control, Espacio y las letras son de ese control (revisión M4).
  return a instanceof HTMLElement && a !== el.mic && a.closest("button, a[href], summary, [role=button]") !== null;
}

// WCAG 2.1.4: los atajos de una tecla se pueden desactivar; la preferencia es por navegador.
const CLAVE_ATAJOS = "simulador.atajos";
let atajosActivos = true;
try {
  atajosActivos = localStorage.getItem(CLAVE_ATAJOS) !== "0";
} catch {
  /* sin almacenamiento: quedan activos */
}
const botonAtajos = document.getElementById("alternar-atajos") as HTMLButtonElement;
function pintarAtajos(): void {
  botonAtajos.textContent = atajosActivos ? "Desactivar atajos" : "Activar atajos";
  botonAtajos.setAttribute("aria-pressed", String(!atajosActivos));
  document.querySelectorAll<HTMLElement>("#atajos .atajo").forEach((a) => a.toggleAttribute("data-apagado", !atajosActivos));
}
botonAtajos.addEventListener("click", () => {
  atajosActivos = !atajosActivos;
  try {
    localStorage.setItem(CLAVE_ATAJOS, atajosActivos ? "1" : "0");
  } catch {
    /* sin almacenamiento */
  }
  pintarAtajos();
});
pintarAtajos();
const modalAbierto = () => document.querySelector("dialog[open]") !== null;

document.addEventListener("keydown", (e) => {
  if (!enSala || !atajosActivos || escribiendo() || modalAbierto() || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.code === "Space") {
    e.preventDefault();
    if (!e.repeat && !tactil) empezarGrabacion();
    else if (!e.repeat && tactil) {
      if (grabador?.state === "recording") terminarGrabacion();
      else empezarGrabacion();
    }
  } else if (e.key === "r" || e.key === "R") {
    if (!e.repeat) repetirAudio();
  } else if (e.key === "t" || e.key === "T") {
    if (!e.repeat) alternarTranscripcion();
  } else if (e.key === "Escape" && el.sala.hasAttribute("data-hoja-abierta")) {
    alternarTranscripcion(false);
  }
});
document.addEventListener("keyup", (e) => {
  if (!enSala || !atajosActivos || e.code !== "Space" || escribiendo() || modalAbierto()) return;
  e.preventDefault();
  if (!tactil) terminarGrabacion();
});
window.addEventListener("blur", () => {
  if (!tactil && grabador?.state === "recording") terminarGrabacion();
});
window.addEventListener("pagehide", () => {
  if (!cerrandoPorUsuario) ws?.close();
});

// En móvil la bandeja del micrófono es fija y cambia de alto según el estado: la tarjeta reserva
// ese espacio abajo para que su final nunca quede tapado.
new ResizeObserver(([entrada]) => {
  const alto = entrada?.borderBoxSize?.[0]?.blockSize ?? el.zonaMic.offsetHeight;
  document.documentElement.style.setProperty("--bandeja-alto", `${Math.ceil(alto)}px`);
}).observe(el.zonaMic);

void iniciar();
