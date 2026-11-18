import { expect, test } from "@playwright/test";
import { hastaDiagnostico, sinScrollHorizontal } from "./utilidades";

test.use({ viewport: { width: 390, height: 844 } });

test("sin scroll horizontal a 390 px en las cuatro pantallas", async ({ page }, info) => {
  test.skip(info.project.name !== "movil", "solo aplica al ancho móvil");
  await hastaDiagnostico(page);
  await sinScrollHorizontal(page);
  await page.goto("/");
  await expect(page.locator("#cv-resumen")).toBeVisible();
  await sinScrollHorizontal(page);
  await page.goto("/entrevista/");
  await expect(page.locator("#comenzar")).toBeVisible();
  await sinScrollHorizontal(page);
  // Resultados sin entrevista: muestra el aviso, que también debe caber.
  await page.goto("/resultados/");
  await expect(page.locator("#res-error, #res-contenido").first()).toBeVisible();
  await sinScrollHorizontal(page);
});
