import { expect, test } from "@playwright/test";
import { capturar, hastaDiagnostico, sinScrollHorizontal, vigilarConsola } from "./utilidades";

// Navegador sin la bandera que acepta el permiso y contexto sin permiso de micrófono: getUserMedia falla.
test.use({ permissions: [], launchOptions: { args: ["--use-fake-device-for-media-stream"] } });

test("micrófono bloqueado: alerta, reintento y respuesta por escrito", async ({ page }, info) => {
  const errores = vigilarConsola(page);
  await hastaDiagnostico(page);
  await page.locator("#iniciar").click();
  await page.waitForURL(/\/entrevista\/?(\?.*)?$/);
  await page.locator("#comenzar").click();

  const alerta = page.locator("#alerta-mic");
  await expect(alerta).toBeVisible();
  await expect(page.getByRole("button", { name: "Reintentar permiso" })).toBeVisible();
  await expect(page.locator("#mic")).toHaveAttribute("aria-disabled", "true");
  await expect(page.locator("#mic-linea1-texto")).toHaveText("Micrófono no disponible");
  await expect(page.locator("#estado-texto")).toHaveText("Esperando tu respuesta");
  await capturar(page, info, "13-entrevista-sin-microfono", false);
  await sinScrollHorizontal(page);

  // El botón conserva su aspecto, pero al activarlo explica qué hacer en lugar de grabar.
  // (Playwright no hace clic en elementos con aria-disabled: se activa con el teclado.)
  await page.locator("#mic").focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#mic")).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator("#mic-mensaje")).toContainText("está bloqueado");

  await page.getByRole("button", { name: "Reintentar permiso" }).click();
  await expect(page.locator("#mic-mensaje")).toContainText("sigue bloqueando el micrófono");
  await expect(alerta).toBeVisible();

  // La respuesta por escrito sigue disponible.
  await page.locator("#escribir-toggle").click();
  await page.locator("#respuesta-texto").fill("Respondo por escrito porque el micrófono está bloqueado.");
  await page.getByRole("button", { name: "Enviar respuesta" }).click();
  await expect(page.locator('.turno[data-quien="candidato"]')).toHaveCount(1);

  expect(errores, errores.join("\n")).toEqual([]);
});
