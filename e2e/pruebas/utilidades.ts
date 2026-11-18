import { expect, type Page, type TestInfo } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const CAPTURAS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../capturas");

/**
 * Compuerta sobre los mensajes del WebSocket: permite detener la entrega al cliente justo antes de un
 * mensaje dado para fotografiar estados que en modo simulado duran milisegundos (transcribiendo,
 * pensando, reclutador hablando). No altera el protocolo: solo retrasa la entrega en el navegador.
 */
export const COMPUERTA_WS = `(() => {
  const Nativo = window.WebSocket;
  const w = window;
  w.__wsCola = [];
  w.__wsPausado = false;
  w.__wsPausarEn = null;
  const coincide = (ev) => {
    const m = w.__wsPausarEn;
    if (!m || typeof ev.data !== "string") return false;
    try {
      const d = JSON.parse(ev.data);
      return Object.keys(m).every((k) => d[k] === m[k]);
    } catch { return false; }
  };
  w.__wsSoltar = () => {
    w.__wsPausado = false;
    while (w.__wsCola.length) {
      const [fn, ev] = w.__wsCola[0];
      if (coincide(ev)) { w.__wsPausarEn = null; w.__wsPausado = true; return; }
      w.__wsCola.shift();
      fn(ev);
    }
  };
  class WsConCompuerta extends Nativo {
    set onmessage(fn) {
      super.onmessage = fn ? (ev) => {
        if (!w.__wsPausado && coincide(ev)) { w.__wsPausarEn = null; w.__wsPausado = true; }
        if (w.__wsPausado) w.__wsCola.push([fn.bind(this), ev]);
        else fn.call(this, ev);
      } : null;
    }
    get onmessage() { return super.onmessage; }
  }
  window.WebSocket = WsConCompuerta;
})();`;

export async function pausarAntesDe(page: Page, filtro: Record<string, string> | null): Promise<void> {
  await page.evaluate((f) => {
    (window as unknown as { __wsPausarEn: unknown }).__wsPausarEn = f;
  }, filtro);
}

export async function soltar(page: Page, siguiente: Record<string, string> | null = null): Promise<void> {
  await page.evaluate((f) => {
    const w = window as unknown as { __wsPausarEn: unknown; __wsSoltar: () => void };
    w.__wsPausarEn = f;
    w.__wsSoltar();
  }, siguiente);
}

/** Junta errores de consola y excepciones no atrapadas; la prueba falla si hay alguno. */
export function vigilarConsola(page: Page): string[] {
  const errores: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errores.push(`console: ${m.text()}`);
  });
  page.on("pageerror", (e) => errores.push(`pageerror: ${e.message}`));
  return errores;
}

export function ancho(info: TestInfo): number {
  return info.project.use.viewport?.width ?? 1440;
}

export const esMovil = (info: TestInfo) => ancho(info) < 768;

export async function capturar(page: Page, info: TestInfo, nombre: string, completa = true): Promise<void> {
  // Espera a que las fuentes estén listas para que la captura sea estable.
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  await page.screenshot({
    path: path.join(CAPTURAS, `${nombre}-${ancho(info)}.png`),
    fullPage: completa,
    animations: "disabled",
    caret: "hide",
  });
}

export async function sinScrollHorizontal(page: Page): Promise<void> {
  const medida = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    ventana: document.documentElement.clientWidth,
  }));
  expect(medida.scroll, `scroll horizontal en ${page.url()}`).toBeLessThanOrEqual(medida.ventana);
}

/** Usa el ejemplo, analiza y llega al diagnóstico. */
export async function hastaDiagnostico(page: Page): Promise<void> {
  await page.goto("/");
  await expect(page.locator("#usar-ejemplo")).toBeEnabled();
  await page.locator("#usar-ejemplo").click();
  await expect(page.locator("#cv-resumen")).toBeVisible();
  await expect(page.locator("#analizar")).toBeEnabled();
  await page.locator("#analizar").click();
  await page.waitForURL(/\/diagnostico\/?(\?.*)?$/);
  await expect(page.locator("#diag-pct")).toHaveText(/^\d{1,3} %$/);
}
