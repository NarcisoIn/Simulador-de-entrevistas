// Resultados (/resultados): evaluación por NDJSON y retroalimentación.
import {
  api, ErrorApi, olvidarSesion, sesionORedirigir,
  type AreaResultado, type BrechaPlan, type Habla, type PreguntaResultado, type Resultados,
} from "../lib/api";
import { $, acordeon, barra, chip, h, ico, type VarianteChip } from "../lib/dom";
import { fechaLarga, hoyLarga, numeroDecimal, plural } from "../lib/formato";

const NIVEL_AREA: Record<AreaResultado["nivel"], "exito" | "aviso" | "error"> = {
  "Sólido": "exito",
  "En desarrollo": "aviso",
  "Por reforzar": "error",
};
const NIVEL_PREGUNTA: Record<PreguntaResultado["nivel"], VarianteChip> = { "Sólida": "exito", Parcial: "aviso", Insuficiente: "error" };
const TIPO_BRECHA: Record<BrechaPlan["tipo"], [string, VarianteChip]> = {
  obligatorio: ["Obligatorio", "error"],
  deseable: ["Deseable", "aviso"],
  por_reforzar: ["Por reforzar", "error"],
};

let sesion = "";

function mostrarError(msg: string, accion: "entrevista" | "reintentar" | null): void {
  $("#evaluando").hidden = true;
  $("#res-error").hidden = false;
  $("#res-error-texto").textContent = msg;
  $("#res-error-accion").hidden = accion !== "entrevista";
  $("#res-reintentar").hidden = accion !== "reintentar";
}

function progreso(actual: number, total: number): void {
  $("#evaluando-texto").textContent = `Evaluando tu respuesta ${actual} de ${total}…`;
  const pct = total ? Math.round((actual / total) * 100) : 0;
  const b = $("#evaluando-barra");
  b.setAttribute("aria-valuenow", String(pct));
  const relleno = b.firstElementChild;
  if (relleno instanceof HTMLElement) relleno.style.width = `${pct}%`;
}

// ---------- Pintado ----------
function competencia(a: AreaResultado): HTMLLIElement {
  const nivel = NIVEL_AREA[a.nivel];
  return h(
    "li",
    { class: "competencia" },
    h("div", null, h("p", { class: "competencia__nombre" }, a.nombre), h("p", { class: "mono tinta-2 competencia__desc" }, a.descripcion)),
    h("div", { class: "competencia__barra" }, barra(a.puntaje, nivel)),
    h("span", { class: "competencia__pct" }, `${a.puntaje}%`),
    h("span", { class: "competencia__chip" }, chip(a.nivel, nivel)),
  );
}

function bloque(etiqueta: string, ...contenido: (Node | null)[]): HTMLElement {
  return h("div", { class: "bloque" }, h("p", { class: "eyebrow" }, etiqueta), ...contenido);
}

function pregunta(p: PreguntaResultado, abierta: boolean): HTMLElement {
  const n = String(p.indice).padStart(2, "0");
  const modelo = p.respuesta_modelo;
  const cuerpo: Node[] = [
    bloque("Pregunta del entrevistador", h("p", { class: "pregunta-r__texto" }, `“${p.pregunta}”`)),
  ];
  if (p.repregunta) cuerpo.push(bloque("Repregunta", h("p", { class: "pregunta-r__texto" }, `“${p.repregunta}”`)));
  cuerpo.push(
    bloque(
      "Extracto de tu respuesta (transcripción)",
      h("p", { class: "extracto" }, p.sin_respuesta ? "No respondiste esta pregunta." : `“${p.extracto_respuesta}”`),
    ),
    h(
      "div",
      { class: "bien-falto" },
      h(
        "div",
        { class: "caja-borde caja-borde--exito" },
        h("p", { class: "caja-borde__titulo" }, ico("circle-check", 18), "Qué estuvo bien"),
        h("p", { class: "tinta-2" }, p.que_estuvo_bien || "—"),
        p.conceptos_cubiertos.length ? h("div", { class: "conceptos" }, ...p.conceptos_cubiertos.map((c) => chip(c.texto, "exito"))) : null,
      ),
      h(
        "div",
        { class: "caja-borde caja-borde--error" },
        h("p", { class: "caja-borde__titulo" }, ico("info", 18), "Qué faltó"),
        h("p", { class: "tinta-2" }, p.que_falto || "—"),
        p.conceptos_faltantes.length ? h("div", { class: "conceptos" }, ...p.conceptos_faltantes.map((c) => chip(c.texto))) : null,
      ),
    ),
  );
  if (modelo) {
    const codigo = modelo.codigo
      ? h("pre", { class: "codigo" }, h("code", null, modelo.archivo ? `# ${modelo.archivo}\n${modelo.codigo}` : modelo.codigo))
      : null;
    cuerpo.push(
      h(
        "div",
        { class: "bloque" },
        h("p", { class: "pregunta-r__texto" }, "Respuesta modelo sugerida"),
        h("p", { class: "cuerpo-sm tinta-2" }, modelo.texto),
        codigo,
      ),
    );
  }
  if (p.evaluacion_origen === "simulada") {
    cuerpo.push(h("p", { class: "mono tinta-2" }, "Evaluación por reglas: el modelo de IA no estuvo disponible para esta pregunta."));
  }
  return acordeon(
    [
      h(
        "span",
        { class: "pregunta-r__cab" },
        h("span", { class: "pregunta-r__n" }, n),
        h("span", { class: "pregunta-r__tema" }, p.tema),
        p.sin_respuesta ? chip("Sin respuesta") : chip(p.nivel, NIVEL_PREGUNTA[p.nivel]),
      ),
    ],
    [h("div", { class: "pregunta-r__cuerpo" }, ...cuerpo)],
    abierta,
  );
}

function listaPreguntas(indices: number[]): string {
  if (indices.length === 0) return "";
  if (indices.length === 1) return `la pregunta ${indices[0]}`;
  return `las preguntas ${indices.slice(0, -1).join(", ")} y ${indices[indices.length - 1]}`;
}

function habla(x: Habla | null): HTMLElement {
  if (!x) {
    return h("p", { class: "alerta" }, ico("info", 18), h("span", null, "Respondiste por texto; no hay métricas de habla."));
  }
  const top = x.muletillas_top.slice(0, 3).map((m) => `“${m.texto}” (${plural(m.veces, "vez", "veces")})`);
  const tarjeta = (etiqueta: string, valor: string, pequeno: string, ...lineas: (string | null)[]) =>
    h(
      "div",
      { class: "tarjeta habla__tarjeta" },
      h("p", { class: "eyebrow" }, etiqueta),
      h("p", { class: "habla__valor" }, valor, h("small", null, pequeno)),
      ...lineas.filter((l): l is string => !!l).map((l, i) => h("p", { class: i === 0 ? "mono tinta-2" : "cuerpo-sm tinta-2 habla__detalle" }, l)),
    );
  const contenedor = h(
    "div",
    null,
    h(
      "div",
      { class: "habla" },
      tarjeta("Ritmo", `${x.ppm} ppm`, "(palabras por minuto)", `Rango ideal: ${x.rango_ideal}`, x.ritmo_nota),
      tarjeta(
        "Muletillas",
        String(x.muletillas_total),
        `(${numeroDecimal(x.muletillas_por_min)} por minuto)`,
        x.muletillas_nivel,
        top.length ? `Las más frecuentes: ${top.join(", ")}.` : "No se detectaron muletillas frecuentes.",
      ),
      tarjeta(
        "Pausas prolongadas",
        plural(x.pausas_largas, "pausa", "pausas"),
        "Superiores a 4 s",
        "Superiores a 4 s",
        x.pausas_en_preguntas.length ? `Ocurrieron en ${listaPreguntas(x.pausas_en_preguntas)}.` : "No hubo pausas largas.",
      ),
    ),
    h("p", { class: "recomendacion" }, ico("lightbulb", 20), h("span", null, h("strong", null, "Recomendación: "), x.recomendacion)),
  );
  if (x.respuestas_texto_n > 0) {
    contenedor.append(
      h(
        "p",
        { class: "cuerpo-sm tinta-2", style: null },
        `Calculado sobre ${plural(x.respuestas_voz_n, "respuesta", "respuestas")} por voz; ${plural(x.respuestas_texto_n, "respuesta", "respuestas")} por escrito no cuentan.`,
      ),
    );
  }
  return contenedor;
}

function brecha(b: BrechaPlan): HTMLElement {
  const [texto, variante] = TIPO_BRECHA[b.tipo];
  return h(
    "article",
    { class: "tarjeta brecha" },
    h(
      "div",
      { class: "brecha__cuerpo" },
      h("div", { class: "brecha__cabecera" }, h("p", { class: "brecha__titulo" }, b.competencia), chip(texto, variante)),
      h("p", { class: "eyebrow" }, "Acción técnica"),
      h("p", { class: "cuerpo-sm" }, b.accion),
    ),
    h("div", { class: "brecha__pie" }, h("p", { class: "eyebrow" }, "Mini-proyecto para CV"), h("p", { class: "cuerpo-sm" }, b.mini_proyecto)),
  );
}

function pintar(r: Resultados): void {
  const e = r.encabezado;
  $("#res-linea").textContent = [
    e.puesto,
    e.empresa,
    fechaLarga(e.fecha),
    `Duración: ${e.duracion_min} min`,
    e.candidato ? `Candidato: ${e.candidato}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  const c = r.compatibilidad;
  $("#res-compat-pct").textContent = `${c.porcentaje} %`;
  $("#res-compat-barra").replaceChildren(barra(c.porcentaje));
  const cumple = `Cumples ${c.cumplidos_n} de ${plural(c.total_n, "requisito", "requisitos")} de la vacante.`;
  $("#res-compat-nota").textContent = c.nota && !c.nota.startsWith("Cumples") ? `${cumple} ${c.nota}` : c.nota || cumple;

  const d = r.desempeno;
  $("#res-reactivos").textContent = plural(d.preguntas_n, "reactivo", "reactivos");
  $("#res-puntaje").textContent = String(d.puntaje);
  $("#res-desempeno-barra").replaceChildren(barra(d.puntaje, undefined, "barra--10"));
  $("#res-resumen").textContent = d.resumen;
  const aviso = $("#res-aviso-ia").querySelector("span");
  if (aviso) aviso.textContent = r.aviso_ia;

  $("#res-competencias").replaceChildren(...r.areas.map(competencia));

  $("#t-preguntas").textContent = `Revisión pregunta por pregunta (${plural(r.preguntas.length, "pregunta", "preguntas")})`;
  const primeraDebil = r.preguntas.findIndex((p) => !p.sin_respuesta && p.nivel !== "Sólida");
  $("#res-preguntas").replaceChildren(...r.preguntas.map((p, i) => pregunta(p, i === primeraDebil)));

  $("#res-habla").replaceChildren(habla(r.habla));

  $("#sec-plan").hidden = r.plan_brechas.length === 0;
  $("#res-plan").replaceChildren(...r.plan_brechas.slice(0, 3).map(brecha));

  $("#pie-impresion").textContent = `Reporte generado el ${hoyLarga()} con el Simulador de Entrevistas. Evaluación local; no es una calificación definitiva.`;

  $("#evaluando").hidden = true;
  $("#res-error").hidden = true;
  $("#res-contenido").hidden = false;
  document.title = "Resultados · Simulador de Entrevistas";
}

// ---------- Flujo ----------
async function esperarResultados(): Promise<void> {
  // Otra pestaña está evaluando: consulta la caché hasta que esté lista.
  for (let i = 0; i < 90; i++) {
    await new Promise((r) => setTimeout(r, 2000));
    try {
      pintar(await api.resultados(sesion));
      return;
    } catch (e) {
      if (!(e instanceof ErrorApi) || e.codigo !== "sin_resultados") throw e;
    }
  }
  throw new ErrorApi(0, "tiempo", "La evaluación está tardando más de lo esperado. Recarga la página en un momento.");
}

async function evaluar(): Promise<void> {
  $("#res-error").hidden = true;
  $("#evaluando").hidden = false;
  $("#evaluando-texto").textContent = "Preparando la evaluación…";
  let terminado = false;
  try {
    await api.evaluar(sesion, (linea) => {
      if (linea.tipo === "progreso") progreso(linea.actual, linea.total);
      else if (linea.tipo === "resultado") {
        terminado = true;
        pintar(linea.datos);
      } else {
        terminado = true;
        mostrarError(linea.mensaje, "reintentar");
      }
    });
    if (!terminado) mostrarError("La evaluación se interrumpió antes de terminar.", "reintentar");
  } catch (e) {
    if (e instanceof ErrorApi && e.codigo === "evaluacion_en_curso") {
      $("#evaluando-texto").textContent = "La evaluación ya está en curso…";
      try {
        await esperarResultados();
      } catch (e2) {
        mostrarError(e2 instanceof ErrorApi ? e2.message : "No se pudo obtener la evaluación.", "reintentar");
      }
      return;
    }
    if (e instanceof ErrorApi && (e.codigo === "sin_respuestas" || e.codigo === "entrevista_activa")) {
      mostrarError(e.message, "entrevista");
      return;
    }
    if (e instanceof ErrorApi && e.status === 404) {
      location.replace("/");
      return;
    }
    mostrarError(e instanceof ErrorApi ? e.message : "No se pudo completar la evaluación.", "reintentar");
  }
}

async function iniciar(): Promise<void> {
  sesion = sesionORedirigir();
  try {
    const estado = await api.estado(sesion);
    if (estado.resultados_listos) {
      pintar(await api.resultados(sesion));
      return;
    }
    if (estado.respondidas === 0) {
      mostrarError("Aún no hay respuestas para evaluar. Responde al menos una pregunta de la entrevista.", "entrevista");
      return;
    }
    await evaluar();
  } catch (e) {
    if (e instanceof ErrorApi && e.status === 404) {
      location.replace("/");
      return;
    }
    mostrarError(e instanceof ErrorApi ? e.message : "No se pudieron cargar los resultados.", "reintentar");
  }
}

$<HTMLButtonElement>("#res-reintentar").addEventListener("click", () => void evaluar());
$<HTMLButtonElement>("#descargar").addEventListener("click", () => window.print());
$<HTMLButtonElement>("#otra-vacante").addEventListener("click", async () => {
  await api.borrar(sesion);
  olvidarSesion();
  location.assign("/");
});

void iniciar();
