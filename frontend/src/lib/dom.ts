// Construcción de nodos sin innerHTML: todo el texto entra por textContent.
import { icono, type NombreIcono } from "./iconos";

type Hijo = Node | string | number | null | undefined | false;
type Attrs = Record<string, string | number | boolean | null | undefined>;

export function h<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  attrs: Attrs | null = null,
  ...hijos: Hijo[]
): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") el.className = String(v);
      else el.setAttribute(k, v === true ? "" : String(v));
    }
  }
  agregar(el, ...hijos);
  return el;
}

export function agregar(el: Element, ...hijos: Hijo[]): void {
  for (const hijo of hijos) {
    if (hijo === null || hijo === undefined || hijo === false) continue;
    el.append(typeof hijo === "number" ? String(hijo) : hijo);
  }
}

export function vaciar(el: Element): void {
  el.replaceChildren();
}

export function ico(nombre: NombreIcono, tam = 20, clase = ""): SVGElement {
  return icono(nombre, tam, clase);
}

export function $<T extends HTMLElement = HTMLElement>(sel: string, raiz: ParentNode = document): T {
  const el = raiz.querySelector<T>(sel);
  if (!el) throw new Error(`Falta el elemento ${sel}`);
  return el;
}

export function texto(sel: string, valor: string, raiz: ParentNode = document): void {
  $(sel, raiz).textContent = valor;
}

export type VarianteChip = "neutro" | "exito" | "aviso" | "error";

export function chip(textoChip: string, variante: VarianteChip = "neutro"): HTMLSpanElement {
  return h("span", { class: variante === "neutro" ? "chip" : `chip chip--${variante}` }, textoChip);
}

export function barra(pct: number, nivel?: "exito" | "aviso" | "error", clase = ""): HTMLDivElement {
  const relleno = h("span", { "data-nivel": nivel ?? null });
  relleno.style.width = `${Math.max(0, Math.min(100, pct))}%`;
  return h(
    "div",
    {
      class: `barra ${clase}`.trim(),
      role: "progressbar",
      "aria-valuemin": 0,
      "aria-valuemax": 100,
      "aria-valuenow": Math.round(pct),
    },
    relleno,
  );
}

let contadorIds = 0;

/** Acordeón con button[aria-expanded] y región aria-controls. */
export function acordeon(cabecera: Node[], cuerpo: Node[], abierto = false, clase = ""): HTMLDivElement {
  const id = `acordeon-${++contadorIds}`;
  const boton = h(
    "button",
    { type: "button", class: "acordeon__boton", "aria-expanded": String(abierto), "aria-controls": id },
    ...cabecera,
    ico("chevron-down", 20, "chevron"),
  );
  const region = h("div", { class: "acordeon__cuerpo", id, role: "region", hidden: !abierto }, ...cuerpo);
  boton.addEventListener("click", () => {
    const abrir = boton.getAttribute("aria-expanded") !== "true";
    boton.setAttribute("aria-expanded", String(abrir));
    region.hidden = !abrir;
  });
  return h("div", { class: `acordeon ${clase}`.trim() }, boton, region);
}

/** Activa los acordeones renderizados por Astro (marcado estático). */
export function activarAcordeones(raiz: ParentNode = document): void {
  raiz.querySelectorAll<HTMLButtonElement>("button.acordeon__boton[data-estatico]").forEach((boton) => {
    if (boton.dataset.listo) return;
    boton.dataset.listo = "1";
    boton.addEventListener("click", () => {
      const region = document.getElementById(boton.getAttribute("aria-controls") ?? "");
      const abrir = boton.getAttribute("aria-expanded") !== "true";
      boton.setAttribute("aria-expanded", String(abrir));
      if (region) region.hidden = !abrir;
    });
  });
}
