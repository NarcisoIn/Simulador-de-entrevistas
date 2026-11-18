// Cliente REST del contrato (docs/CONTRATO_API.md). Tipos generados en api-types.ts.
import type { components } from "./api-types";

type S = components["schemas"];
export type Salud = S["Salud"];
export type SesionCreada = S["SesionCreada"];
export type EstadoSesion = S["EstadoSesion"];
export type CandidatoResumen = S["CandidatoResumen"];
export type VacanteResumen = S["VacanteResumen"];
export type RequisitoVacante = S["RequisitoVacante"];
export type Ejemplo = S["Ejemplo"];
export type Diagnostico = S["Diagnostico"];
export type Conclusion = S["Conclusion"];
export type PasoTraza = S["PasoTraza"];
export type Resultados = S["Resultados"];
export type PreguntaResultado = S["PreguntaResultado"];
export type AreaResultado = S["AreaResultado"];
export type Habla = S["Habla"];
export type BrechaPlan = S["BrechaPlan"];
export type EvaluacionLinea = S["EvaluacionProgreso"] | S["EvaluacionFin"] | S["EvaluacionError"];

export type WsServidor =
  | S["WsSesion"]
  | S["WsPregunta"]
  | S["WsEstado"]
  | S["WsTextoReclutador"]
  | S["WsTranscripcion"]
  | S["WsLatencias"]
  | S["WsFinTurno"]
  | S["WsFinEntrevista"]
  | S["WsError"];
export type WsCliente = S["WsStart"] | S["WsTextAnswer"] | S["WsEnd"];

const CLAVE_SESION = "simulador.sesion";

export class ErrorApi extends Error {
  constructor(
    readonly status: number,
    readonly codigo: string,
    mensaje: string,
  ) {
    super(mensaje);
    this.name = "ErrorApi";
  }
}

const MENSAJE_RED = "No hay conexión con el servidor local. Revisa que el backend esté en marcha e inténtalo de nuevo.";

async function leerError(r: Response): Promise<ErrorApi> {
  let codigo = `http_${r.status}`;
  let mensaje = "Ocurrió un error inesperado en el servidor local. Inténtalo de nuevo.";
  try {
    const cuerpo: unknown = await r.json();
    if (cuerpo && typeof cuerpo === "object" && "detail" in cuerpo) {
      const d = (cuerpo as { detail: unknown }).detail;
      if (d && typeof d === "object" && "codigo" in d && "mensaje" in d) {
        codigo = String((d as S["ErrorApi"]).codigo);
        mensaje = String((d as S["ErrorApi"]).mensaje);
      }
    }
  } catch {
    /* cuerpo no JSON */
  }
  // El backend siempre responde ErrorApi en JSON; un 5xx sin ese cuerpo viene del proxy de `astro dev`
  // con el backend apagado.
  if (r.status >= 500 && codigo.startsWith("http_")) {
    codigo = "sin_conexion";
    mensaje = MENSAJE_RED;
  }
  if (r.status === 413 && codigo.startsWith("http_")) {
    codigo = "archivo_grande";
    mensaje = "El archivo supera el límite de 5 MB.";
  }
  return new ErrorApi(r.status, codigo, mensaje);
}

async function pedir(ruta: string, init: RequestInit = {}): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(ruta, { ...init, headers: { Accept: "application/json", ...(init.headers ?? {}) } });
  } catch {
    throw new ErrorApi(0, "sin_conexion", MENSAJE_RED);
  }
  if (!r.ok) {
    const err = await leerError(r);
    if (err.status === 404 && err.codigo === "sesion_no_encontrada") olvidarSesion();
    throw err;
  }
  return r;
}

async function json<T>(ruta: string, init: RequestInit = {}): Promise<T> {
  const r = await pedir(ruta, init);
  return (await r.json()) as T;
}

function postJson<T>(ruta: string, cuerpo?: unknown): Promise<T> {
  return json<T>(ruta, {
    method: "POST",
    headers: cuerpo === undefined ? {} : { "Content-Type": "application/json" },
    body: cuerpo === undefined ? null : JSON.stringify(cuerpo),
  });
}

// ---------- Sesión en sessionStorage ----------
export function idSesion(): string | null {
  try {
    return sessionStorage.getItem(CLAVE_SESION);
  } catch {
    return null;
  }
}

export function guardarSesion(id: string): void {
  try {
    sessionStorage.setItem(CLAVE_SESION, id);
  } catch {
    /* almacenamiento no disponible */
  }
}

export function olvidarSesion(): void {
  try {
    sessionStorage.removeItem(CLAVE_SESION);
  } catch {
    /* almacenamiento no disponible */
  }
}

/** Devuelve la sesión guardada o redirige a "/" si no existe. */
export function sesionORedirigir(): string {
  const id = idSesion();
  if (!id) {
    location.replace("/");
    throw new ErrorApi(0, "sin_sesion", "Sin sesión");
  }
  return id;
}

const ruta = (id: string, resto = "") => `/api/sesiones/${encodeURIComponent(id)}${resto}`;

// ---------- Endpoints ----------
let saludCache: Promise<Salud> | null = null;
export function salud(): Promise<Salud> {
  saludCache ??= json<Salud>("/api/salud").catch((e: unknown) => {
    saludCache = null;
    throw e;
  });
  return saludCache;
}

export const api = {
  crearSesion: () => postJson<SesionCreada>("/api/sesiones"),
  estado: (id: string) => json<EstadoSesion>(ruta(id)),
  borrar: async (id: string) => {
    await pedir(ruta(id), { method: "DELETE" }).catch(() => undefined);
  },
  subirCv: (id: string, archivo: File) => {
    const datos = new FormData();
    datos.append("archivo", archivo, archivo.name);
    return json<CandidatoResumen>(ruta(id, "/cv"), { method: "POST", body: datos });
  },
  vacante: (id: string, texto: string) => postJson<VacanteResumen>(ruta(id, "/vacante"), { texto }),
  ejemplo: (id: string) => postJson<Ejemplo>(ruta(id, "/ejemplo")),
  diagnosticar: (id: string) => postJson<Diagnostico>(ruta(id, "/diagnostico")),
  diagnostico: (id: string) => json<Diagnostico>(ruta(id, "/diagnostico")),
  resultados: (id: string) => json<Resultados>(ruta(id, "/resultados")),

  /** POST de evaluación: lee el NDJSON línea por línea. */
  async evaluar(id: string, alLinea: (l: EvaluacionLinea) => void): Promise<void> {
    const r = await pedir(ruta(id, "/evaluacion"), {
      method: "POST",
      headers: { Accept: "application/x-ndjson" },
    });
    if (!r.body) throw new ErrorApi(0, "sin_cuerpo", MENSAJE_RED);
    const lector = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let resto = "";
    const procesar = (linea: string) => {
      const limpia = linea.trim();
      if (limpia) alLinea(JSON.parse(limpia) as EvaluacionLinea);
    };
    for (;;) {
      const { value, done } = await lector.read();
      if (done) break;
      resto += value;
      let corte = resto.indexOf("\n");
      while (corte >= 0) {
        procesar(resto.slice(0, corte));
        resto = resto.slice(corte + 1);
        corte = resto.indexOf("\n");
      }
    }
    procesar(resto);
  },
};

/** Garantiza una sesión válida en "/": reutiliza la guardada o crea una nueva. */
export async function asegurarSesion(): Promise<{ id: string; estado: EstadoSesion | null }> {
  const guardada = idSesion();
  if (guardada) {
    try {
      return { id: guardada, estado: await api.estado(guardada) };
    } catch (e) {
      if (!(e instanceof ErrorApi) || e.status !== 404) throw e;
    }
  }
  const nueva = await api.crearSesion();
  guardarSesion(nueva.session_id);
  return { id: nueva.session_id, estado: null };
}

export function urlWs(id: string): string {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${location.host}/ws/sesiones/${encodeURIComponent(id)}/entrevista`;
}
