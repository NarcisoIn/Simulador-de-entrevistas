// Diagnóstico (/diagnostico): resultado del sistema experto y su traza.
import { api, ErrorApi, olvidarSesion, sesionORedirigir, type Conclusion, type Diagnostico } from "../lib/api";
import { $, acordeon, barra, chip, h, type VarianteChip } from "../lib/dom";
import { fechaLarga, plural } from "../lib/formato";

const VARIANTE_CHIP: Record<Conclusion["chip"], VarianteChip> = {
  Cubierto: "exito",
  Inferido: "exito",
  Parcial: "aviso",
  Obligatorio: "error",
  Deseable: "neutro",
};
const VARIANTE_ETIQUETA: Record<Diagnostico["etiqueta"], VarianteChip> = { Baja: "error", Moderada: "aviso", Alta: "exito" };
const VARIANTE_DICTAMEN: Record<Diagnostico["dictamen"], VarianteChip> = {
  Apta: "exito",
  "Apta con brechas": "aviso",
  "Con brechas críticas": "error",
};

const fc = (n: number) => n.toFixed(2);

function conclusionCumplida(c: Conclusion): HTMLLIElement {
  return h(
    "li",
    { class: "conclusion" },
    h("div", { class: "conclusion__cabecera" }, h("p", { class: "conclusion__titulo" }, c.titulo), chip(c.chip, VARIANTE_CHIP[c.chip])),
    c.evidencia ? h("p", { class: "mono tinta-2" }, "Evidencia textual en CV:") : null,
    c.evidencia ? h("blockquote", { class: "cita" }, `“${c.evidencia}”`) : null,
    c.estado === "inferido" || !c.evidencia ? h("p", { class: "cuerpo-sm tinta-2" }, c.explicacion) : null,
  );
}

function conclusionFaltante(c: Conclusion): HTMLLIElement {
  return h(
    "li",
    { class: "conclusion" },
    h("div", { class: "conclusion__cabecera" }, h("p", { class: "conclusion__titulo" }, c.titulo), chip(c.chip, VARIANTE_CHIP[c.chip])),
    h("p", { class: "cuerpo-sm tinta-2" }, c.explicacion),
    c.estado === "parcial" && c.evidencia ? h("blockquote", { class: "cita" }, `“${c.evidencia}”`) : null,
  );
}

function traza(d: Diagnostico): HTMLElement {
  const pasos = h(
    "ol",
    { class: "traza__lista" },
    ...d.traza.map((p) =>
      h(
        "li",
        { class: "traza__paso" },
        h("span", { class: "traza__regla" }, p.regla_id),
        h(
          "div",
          null,
          h("p", { class: "traza__nombre" }, p.regla_nombre),
          h("p", { class: "traza__si" }, h("b", null, "SI "), p.si.join(" y "), h("b", null, " ENTONCES "), p.entonces),
        ),
        h("span", { class: "traza__fc" }, p.fc === null || p.fc === undefined ? "—" : `FC ${fc(p.fc)}`),
      ),
    ),
  );
  const g = d.grados;
  const formula = h(
    "div",
    { class: "traza__formula" },
    h("p", { class: "mono tinta-2" }, "PORCENTAJE"),
    h("code", null, d.formula),
    h("p", { class: "mono tinta-2" }, `Grados difusos: baja ${fc(g.baja)} · moderada ${fc(g.moderada)} · alta ${fc(g.alta)} ⇒ ${d.etiqueta}`),
  );
  return acordeon(
    [
      h(
        "span",
        { class: "traza__cabecera" },
        h("span", { class: "traza__titulo" }, "Cómo se calculó"),
        h("span", { class: "cuerpo-sm tinta-2" }, `${plural(d.traza.length, "regla disparada", "reglas disparadas")} del sistema experto, con sus factores de certeza (FC)`),
      ),
    ],
    [d.traza.length ? pasos : h("p", { class: "vacio" }, "No se dispararon reglas."), formula],
    false,
    "traza",
  );
}

function pintar(d: Diagnostico): void {
  $("#diag-fecha").textContent = fechaLarga(d.fecha);
  $("#diag-archivo").textContent = d.archivo_cv;
  $("#diag-archivo").title = d.archivo_cv;

  const v = d.vacante;
  $("#diag-puesto").textContent = v.puesto ?? "Vacante sin título detectado";
  $("#diag-referencia").textContent = `Referencia: ${v.referencia}`;
  const lugar = [v.modalidad ? `Modalidad ${v.modalidad.toLowerCase()}` : null, v.ubicacion].filter(Boolean).join(" / ");
  $("#diag-empresa").textContent = [v.empresa, lugar].filter(Boolean).join(" · ") || "Empresa no detectada";

  $("#diag-pct").textContent = `${d.porcentaje} %`;
  $("#diag-barra").replaceChildren(barra(d.porcentaje));
  $("#diag-chips").replaceChildren(chip(d.etiqueta, VARIANTE_ETIQUETA[d.etiqueta]), chip(d.dictamen, VARIANTE_DICTAMEN[d.dictamen]));
  $("#diag-resumen").textContent = d.resumen;

  $("#diag-traza").replaceChildren(traza(d));

  $("#cumples-n").replaceChildren(chip(plural(d.cumplidos.length, "requisito", "requisitos"), "exito"));
  $("#cumples-lista").replaceChildren(
    ...(d.cumplidos.length ? d.cumplidos.map(conclusionCumplida) : [h("li", { class: "vacio" }, "Ningún requisito quedó cubierto con evidencia del CV.")]),
  );
  $("#faltan-n").replaceChildren(chip(plural(d.faltantes.length, "omisión", "omisiones"), d.faltantes.length ? "error" : "neutro"));
  $("#faltan-lista").replaceChildren(
    ...(d.faltantes.length ? d.faltantes.map(conclusionFaltante) : [h("li", { class: "vacio" }, "Tu CV cubre todos los requisitos detectados.")]),
  );

  $("#consejos-rejilla").replaceChildren(
    ...d.consejos.map((c, i) =>
      h("li", { class: "consejo" }, h("p", { class: "consejo__titulo" }, `${i + 1}. ${c.titulo}`), h("p", { class: "cuerpo-sm" }, c.texto)),
    ),
  );
  $("#consejos-acordeones").replaceChildren(
    ...d.consejos.map((c, i) =>
      acordeon(
        [h("span", { class: "numero" }, String(i + 1)), h("span", { class: "conclusion__titulo" }, c.titulo)],
        [h("p", { class: "cuerpo-sm" }, c.texto)],
        i === 0,
      ),
    ),
  );
  if (d.consejos.length === 0) $("#consejos-rejilla").closest("section")?.setAttribute("hidden", "");
}

async function iniciar(): Promise<void> {
  const id = sesionORedirigir();
  try {
    const d = await api.diagnostico(id);
    pintar(d);
    $("#diag-contenido").hidden = false;
  } catch (e) {
    if (e instanceof ErrorApi && (e.status === 404 || e.codigo === "sin_diagnostico")) {
      location.replace("/");
      return;
    }
    $("#diag-error").hidden = false;
    $("#diag-error-texto").textContent = e instanceof ErrorApi ? e.message : "No se pudo cargar el diagnóstico.";
  } finally {
    $("#diag-cargando").hidden = true;
    $("#diagnostico").setAttribute("aria-busy", "false");
  }

  $<HTMLButtonElement>("#otra-vacante").addEventListener("click", async () => {
    await api.borrar(id);
    olvidarSesion();
    location.assign("/");
  });
}

void iniciar();
