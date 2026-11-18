import { expect, test, type Page, type TestInfo } from "@playwright/test";
import {
  capturar, COMPUERTA_WS, esMovil, pausarAntesDe, sinScrollHorizontal, soltar, vigilarConsola,
} from "./utilidades";

const chip = (page: Page) => page.locator("#estado-texto");
const turnosCandidato = (page: Page) => page.locator('.turno[data-quien="candidato"]');

/** Graba con el micrófono falso: mantener (ratón) o tocar dos veces (modo táctil). */
async function responderPorVoz(page: Page, info: TestInfo, alGrabar?: () => Promise<void>): Promise<void> {
  const mic = page.locator("#mic");
  await expect(mic).toBeEnabled();
  if (esMovil(info)) {
    await mic.tap();
    await expect(mic).toHaveAttribute("aria-pressed", "true");
    await page.waitForTimeout(1800);
    await alGrabar?.();
    await mic.tap();
  } else {
    await mic.hover();
    await page.mouse.down();
    await expect(mic).toHaveAttribute("aria-pressed", "true");
    await page.waitForTimeout(1800);
    await alGrabar?.();
    await page.mouse.up();
  }
}

test("flujo completo: ejemplo, diagnóstico, entrevista por voz y texto, resultados", async ({ page }, info) => {
  const errores = vigilarConsola(page);
  await page.addInitScript(COMPUERTA_WS);
  const movil = esMovil(info);

  // ---------- Analizar ----------
  await page.goto("/");
  await expect(page.locator("#usar-ejemplo")).toBeEnabled();
  await capturar(page, info, "01-analizar-vacio");
  await sinScrollHorizontal(page);

  await page.locator("#usar-ejemplo").click();
  await expect(page.locator("#cv-resumen")).toBeVisible();
  await expect(page.locator("#cv-candidato")).not.toBeEmpty();
  await expect(page.locator("#criterios-lista")).toBeVisible();
  await expect(page.locator("#analizar")).toBeEnabled();
  await capturar(page, info, "02-analizar-con-ejemplo");
  await sinScrollHorizontal(page);

  await page.locator("#analizar").click();

  // ---------- Diagnóstico ----------
  await page.waitForURL(/\/diagnostico\/?(\?.*)?$/);
  await expect(page.locator("#diag-pct")).toHaveText(/^\d{1,3} %$/);
  await expect(page.locator("#diag-contenido")).toBeVisible();
  await capturar(page, info, "03-diagnostico");
  await sinScrollHorizontal(page);

  const traza = page.getByRole("button", { name: /Cómo se calculó/ });
  await traza.click();
  await expect(traza).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator(".traza__paso").first()).toBeVisible();
  await expect(page.locator(".traza__formula")).toBeVisible();
  await capturar(page, info, "04-diagnostico-traza");
  await sinScrollHorizontal(page);

  await page.locator("#iniciar").click();

  // ---------- Entrevista ----------
  await page.waitForURL(/\/entrevista\/?(\?.*)?$/);
  await expect(page.locator("#comenzar")).toBeVisible();
  await capturar(page, info, "05-entrevista-preparar");
  await sinScrollHorizontal(page);

  // Detiene la entrega justo antes de fin_turno para fotografiar "Reclutador hablando".
  await pausarAntesDe(page, { type: "fin_turno" });
  await page.locator("#comenzar").click();
  await expect(page.locator("#sala")).toBeVisible();
  await expect(chip(page)).toHaveText("Reclutador hablando");
  await expect(page.locator("#pregunta-texto")).not.toHaveText("Preparando la primera pregunta…");
  await capturar(page, info, "06-entrevista-reclutador", false);
  await soltar(page);
  await expect(chip(page)).toHaveText("Esperando tu respuesta");
  await expect(page.locator("[data-pregunta-n]").first()).toHaveText(/Pregunta 1 de \d+/);
  await sinScrollHorizontal(page);

  // Respuesta 1 por voz: captura grabando, transcribiendo y pensando.
  await pausarAntesDe(page, { type: "transcripcion" });
  await responderPorVoz(page, info, () => capturar(page, info, "07-entrevista-grabando", false));
  await expect(chip(page)).toHaveText("Procesando audio");
  await expect(page.locator("#mic-linea1-texto")).toHaveText("Transcribiendo tu respuesta…");
  await capturar(page, info, "08-entrevista-transcribiendo", false);
  await soltar(page, { type: "estado", valor: "reclutador_hablando" });
  await expect(turnosCandidato(page)).toHaveCount(1);
  await expect(chip(page)).toHaveText("Pensando…");
  await expect(page.locator("#mic")).toBeDisabled();
  await capturar(page, info, "09-entrevista-pensando", false);
  await soltar(page);
  await expect(chip(page)).toHaveText("Esperando tu respuesta");
  await expect(page.locator("[data-pregunta-n]").first()).toHaveText(/Pregunta 2 de \d+/);
  await expect(turnosCandidato(page).first()).toContainText("Respuesta por voz");

  // Respuesta 2 por voz (en escritorio, con la barra espaciadora).
  if (movil) {
    await responderPorVoz(page, info);
  } else {
    await page.locator("body").click({ position: { x: 5, y: 5 } });
    await page.keyboard.down("Space");
    await expect(page.locator("#mic")).toHaveAttribute("aria-pressed", "true");
    await page.waitForTimeout(1800);
    await page.keyboard.up("Space");
  }
  await expect(turnosCandidato(page)).toHaveCount(2);
  await expect(chip(page)).toHaveText("Esperando tu respuesta");

  // Respuesta 3 por escrito.
  await page.locator("#escribir-toggle").click();
  await expect(page.locator("#respuesta-texto")).toBeFocused();
  await page.locator("#respuesta-texto").fill(
    "Usaría índices compuestos en las columnas del filtro y revisaría el plan con EXPLAIN antes de cambiar la consulta.",
  );
  await capturar(page, info, "10-entrevista-respuesta-escrita", false);
  await page.getByRole("button", { name: "Enviar respuesta" }).click();
  await expect(turnosCandidato(page)).toHaveCount(3);
  await expect(turnosCandidato(page).last()).toContainText("Respuesta por escrito");
  await expect(chip(page)).toHaveText("Esperando tu respuesta");

  // Transcripción: en móvil es una hoja inferior.
  if (movil) {
    await page.locator("#ver-transcripcion").click();
    await expect(page.locator("#sala")).toHaveAttribute("data-hoja-abierta", "");
    await capturar(page, info, "11-entrevista-transcripcion", false);
    await page.locator("#cerrar-hoja").click();
    await expect(page.locator("#sala")).not.toHaveAttribute("data-hoja-abierta", "");
  } else {
    await capturar(page, info, "11-entrevista-transcripcion", false);
  }
  await sinScrollHorizontal(page);

  // Terminar.
  if (movil) {
    await page.locator("[data-menu-boton]").click();
    await page.locator('.menu__lista [data-accion="terminar"]').click();
  } else {
    await page.locator('.subbarra [data-accion="terminar"], [data-accion="terminar"]:visible').first().click();
  }
  await expect(page.locator("#modal-terminar")).toBeVisible();
  await page.locator("#confirmar-terminar").click();
  await expect(page.locator("#terminada")).toBeVisible();
  await expect(page.locator("#terminada-texto")).toContainText("Respondiste 3 preguntas");

  // ---------- Resultados ----------
  await page.waitForURL(/\/resultados\/?(\?.*)?$/);
  await expect(page.locator("#res-contenido")).toBeVisible({ timeout: 60_000 });
  await expect(page.locator("#res-puntaje")).toHaveText(/^\d{1,3}$/);
  await expect(page.locator("#res-compat-pct")).not.toBeEmpty();
  await expect(page.locator("#res-competencias > *").first()).toBeVisible();
  await capturar(page, info, "12-resultados");
  await sinScrollHorizontal(page);

  expect(errores, errores.join("\n")).toEqual([]);
});
