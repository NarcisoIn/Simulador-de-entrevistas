// Comportamiento común: franja de modo simulado, stepper, menú móvil y modales.
import { api, idSesion, olvidarSesion, salud, type EstadoSesion } from "../lib/api";

function abrirModal(id: string): void {
  const d = document.getElementById(id);
  if (d instanceof HTMLDialogElement && !d.open) d.showModal();
}

document.addEventListener("click", (e) => {
  const objetivo = e.target instanceof Element ? e.target : null;
  if (!objetivo) return;
  const abrir = objetivo.closest<HTMLElement>("[data-abrir]");
  if (abrir?.dataset.abrir) {
    cerrarMenus();
    abrirModal(abrir.dataset.abrir);
    return;
  }
  const cerrar = objetivo.closest<HTMLElement>("[data-cerrar]");
  if (cerrar) {
    cerrar.closest("dialog")?.close();
    return;
  }
  // Clic en el velo del <dialog> cierra.
  if (objetivo instanceof HTMLDialogElement && objetivo.open) {
    const r = objetivo.getBoundingClientRect();
    const ev = e as MouseEvent;
    if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) objetivo.close();
  }
});

// ---------- Menú de tres puntos ----------
function cerrarMenus(): void {
  document.querySelectorAll<HTMLElement>("[data-menu]").forEach((m) => {
    m.querySelector("[data-menu-lista]")?.setAttribute("hidden", "");
    m.querySelector("[data-menu-boton]")?.setAttribute("aria-expanded", "false");
  });
}

document.querySelectorAll<HTMLElement>("[data-menu]").forEach((menu) => {
  const boton = menu.querySelector<HTMLButtonElement>("[data-menu-boton]");
  const lista = menu.querySelector<HTMLElement>("[data-menu-lista]");
  if (!boton || !lista) return;
  boton.addEventListener("click", (e) => {
    e.stopPropagation();
    const abrir = lista.hidden;
    cerrarMenus();
    lista.hidden = !abrir;
    boton.setAttribute("aria-expanded", String(abrir));
    if (abrir) lista.querySelector<HTMLElement>("button")?.focus();
  });
  lista.addEventListener("click", () => cerrarMenus());
});
document.addEventListener("click", (e) => {
  if (!(e.target instanceof Element) || !e.target.closest("[data-menu]")) cerrarMenus();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") cerrarMenus();
});

// ---------- Reiniciar y borrar ----------
async function borrarTodo(): Promise<void> {
  const id = idSesion();
  if (id) await api.borrar(id);
  olvidarSesion();
}

document.querySelectorAll<HTMLElement>("[data-reiniciar]").forEach((b) =>
  b.addEventListener("click", async () => {
    await borrarTodo();
    location.assign("/");
  }),
);

document.querySelectorAll<HTMLButtonElement>("[data-borrar-datos]").forEach((b) =>
  b.addEventListener("click", async () => {
    b.disabled = true;
    await borrarTodo();
    const estado = document.getElementById("privacidad-estado");
    if (estado) estado.textContent = "Listo: tus datos se borraron del servidor local.";
    setTimeout(() => location.assign("/"), 1200);
  }),
);

// ---------- Salud: franja mock y datos de los modales ----------
salud()
  .then((s) => {
    const franja = document.getElementById("franja-mock");
    if (franja) franja.hidden = s.ai_mode !== "mock";
    const poner = (clave: string, valor: string) =>
      document.querySelectorAll<HTMLElement>(`[data-salud="${clave}"]`).forEach((el) => (el.textContent = valor));
    poner("modo", s.ai_mode === "mock" ? "Simulado (sin modelo de IA)" : "Real");
    poner("modelo", s.modelo_en_gpu === true ? `${s.modelo} (GPU)` : s.modelo);
    poner("stt", s.stt);
    poner("tts", s.tts);
    const horas = s.ttl_min / 60;
    poner("ttl", Number.isInteger(horas) ? `${horas} ${horas === 1 ? "hora" : "horas"}` : `${s.ttl_min} minutos`);
  })
  .catch(() => {
    document.querySelectorAll<HTMLElement>('[data-salud="modo"]').forEach((el) => (el.textContent = "Sin conexión con el servidor"));
  });

// ---------- Stepper: solo son enlaces los pasos alcanzados ----------
const DESTINOS: Record<string, string> = { "1": "/", "2": "/entrevista/", "3": "/resultados/" };

export function actualizarStepper(estado: EstadoSesion | null): void {
  const alcanzados = new Set(["1"]);
  if (estado?.diagnostico_listo) alcanzados.add("2");
  if (estado && (estado.resultados_listos || estado.respondidas > 0)) alcanzados.add("3");
  document.querySelectorAll<HTMLAnchorElement>(".stepper__paso").forEach((a) => {
    const n = a.dataset.paso ?? "";
    const destino = DESTINOS[n];
    if (alcanzados.has(n) && destino) a.href = destino;
    else a.removeAttribute("href");
  });
}

const id = idSesion();
if (id) {
  api.estado(id).then(actualizarStepper, () => actualizarStepper(null));
} else {
  actualizarStepper(null);
}
