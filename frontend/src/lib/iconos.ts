// Iconos Lucide (trazo 1.5 px) compartidos entre el servidor (Icono.astro) y el cliente.
import {
  AlignLeft, ArrowLeft, ArrowRight, Calendar, ChartColumn, Check, ChevronDown, CircleCheck, CircleX,
  Clock, Download, EllipsisVertical, FileText, FileUp, Info, Lightbulb, Lock, MessageSquare, Mic,
  MicOff, Minus, PanelRight, RefreshCw, RotateCcw, Send, Timer, TriangleAlert, Upload, Volume2, X,
  createElement, type IconNode,
} from "lucide";

export const ICONOS = {
  "align-left": AlignLeft,
  "arrow-left": ArrowLeft,
  "arrow-right": ArrowRight,
  calendar: Calendar,
  chart: ChartColumn,
  check: Check,
  "chevron-down": ChevronDown,
  "circle-check": CircleCheck,
  "circle-x": CircleX,
  clock: Clock,
  download: Download,
  dots: EllipsisVertical,
  "file-text": FileText,
  "file-up": FileUp,
  info: Info,
  lightbulb: Lightbulb,
  lock: Lock,
  message: MessageSquare,
  mic: Mic,
  "mic-off": MicOff,
  minus: Minus,
  panel: PanelRight,
  refresh: RefreshCw,
  replay: RotateCcw,
  send: Send,
  timer: Timer,
  triangle: TriangleAlert,
  upload: Upload,
  volume: Volume2,
  x: X,
} satisfies Record<string, IconNode>;

export type NombreIcono = keyof typeof ICONOS;

/** Crea un <svg> con createElementNS (sin innerHTML). Decorativo: aria-hidden. */
export function icono(nombre: NombreIcono, tam = 20, clase = ""): SVGElement {
  const svg = createElement(ICONOS[nombre], {
    width: tam,
    height: tam,
    "stroke-width": 1.5,
    "aria-hidden": "true",
    focusable: "false",
    class: `icono ${clase}`.trim(),
  });
  return svg;
}
