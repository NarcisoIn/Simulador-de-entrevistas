"""Métricas de habla a partir de las palabras con marcas de tiempo de faster-whisper (§3.9).

- Ritmo: palabras / ((última.fin − primera.inicio) / 60), agregado como Σ palabras / Σ minutos
  hablados de todas las respuestas por voz (así una respuesta corta no pesa igual que una larga).
- Pausas largas: huecos de más de 4 s entre palabras, más el inicio si la primera palabra
  empieza después de 4 s ("antes de responder").
- Muletillas: "o sea", "eh", "em", "mmm", "este" (solo con coma, puntos suspensivos o sola),
  "bueno" y "pues" al inicio de oración, "como que" y "¿no?". Se cuentan en el texto transcrito.
  Limitación: Whisper puede omitir disfluencias aunque el `initial_prompt` las incluya, así que
  el conteo es un mínimo, no un valor exacto.
- Las respuestas por texto se excluyen; si no hay respuestas por voz, el resultado es None.
"""
from __future__ import annotations

import re
from collections import Counter

from app.modelos import Habla, MuletillaConteo, PausaLarga, PlanEntrevista, RespuestaRegistrada

from .normalizador import sin_acentos

PAUSA_LARGA_S = 4.0
RITMO_MIN, RITMO_MAX = 110, 160
RITMO_CERO_BAJO, RITMO_CERO_ALTO = 70, 220
MULETILLAS_OK, MULETILLAS_CERO = 1.0, 6.0

_INICIO = r"(?:^|(?<=[.!?¿¡…])\s*|\n)"
MULETILLAS: list[tuple[str, re.Pattern[str]]] = [
    ("o sea", re.compile(r"\bo sea\b")),
    ("eh", re.compile(r"\beh+\b")),
    ("em", re.compile(r"\be(?:h)?m+\b")),
    ("mmm", re.compile(r"\bm{2,}\b")),
    ("este", re.compile(r"\beste\s*(?:,|\.\.\.|…)|(?:^|[.!?¿¡]\s*)este\s*(?:[.!?]|$)")),
    ("bueno", re.compile(_INICIO + r"bueno\b")),
    ("pues", re.compile(_INICIO + r"pues\b")),
    ("como que", re.compile(r"\bcomo que\b")),
    ("¿no?", re.compile(r"¿\s*no\s*\?|,\s*no\s*\?")),
]


def contar_muletillas(texto: str) -> Counter:
    t = sin_acentos(texto).lower().strip()
    return Counter({nombre: n for nombre, p in MULETILLAS if (n := len(p.findall(t)))})


def f_ritmo(ppm: float) -> float:
    """1 entre 110 y 160 ppm; baja linealmente hasta 0 en 70 y en 220."""
    if RITMO_MIN <= ppm <= RITMO_MAX:
        return 1.0
    if ppm < RITMO_MIN:
        return max(0.0, (ppm - RITMO_CERO_BAJO) / (RITMO_MIN - RITMO_CERO_BAJO))
    return max(0.0, (RITMO_CERO_ALTO - ppm) / (RITMO_CERO_ALTO - RITMO_MAX))


def f_muletillas(por_minuto: float) -> float:
    """1 con ≤ 1 muletilla por minuto; baja linealmente hasta 0 con ≥ 6 por minuto."""
    if por_minuto <= MULETILLAS_OK:
        return 1.0
    return max(0.0, (MULETILLAS_CERO - por_minuto) / (MULETILLAS_CERO - MULETILLAS_OK))


def _nota_ritmo(ppm: int) -> str:
    if ppm < RITMO_MIN:
        return "Ritmo pausado: por debajo del rango ideal"
    if ppm > RITMO_MAX:
        return "Ritmo rápido: por encima del rango ideal"
    return "Ritmo dentro del rango ideal"


def _nivel_muletillas(por_min: float) -> str:
    if por_min <= MULETILLAS_OK:
        return "Frecuencia baja"
    if por_min <= 3:
        return "Frecuencia moderada"
    return "Frecuencia alta"


def _recomendacion(ppm: int, por_min: float, top: list[MuletillaConteo], pausas: int) -> str:
    partes = []
    if ppm > RITMO_MAX:
        partes.append("Baja un poco la velocidad: haz una pausa breve al terminar cada idea")
    elif ppm < RITMO_MIN:
        partes.append("Gana fluidez ensayando en voz alta la estructura de tus respuestas")
    if por_min > MULETILLAS_OK and top:
        partes.append(f"sustituye «{top[0].texto}» por un silencio corto mientras ordenas la idea")
    if pausas:
        partes.append("si necesitas pensar, dilo en voz alta («déjame pensarlo un momento») en lugar de quedarte en silencio")
    if not partes:
        return "Tu ritmo y fluidez son adecuados; mantén las respuestas con un ejemplo concreto."
    texto = "; ".join(partes)
    return texto[0].upper() + texto[1:] + "."


def metricas_habla(respuestas: list[RespuestaRegistrada], plan: PlanEntrevista) -> Habla | None:
    indices = {p.id: p.indice for p in plan.preguntas}
    voz = [r for r in respuestas if r.origen == "voz" and r.palabras]
    texto_n = sum(1 for r in respuestas if r.origen == "texto")
    if not voz:
        return None
    palabras_total, segundos, muletillas = 0, 0.0, Counter()
    pausas: list[PausaLarga] = []
    for r in voz:
        ps = sorted(r.palabras, key=lambda p: p.inicio)
        palabras_total += len(ps)
        segundos += max(0.0, ps[-1].fin - ps[0].inicio)
        muletillas += contar_muletillas(r.texto)
        idx = indices.get(r.pregunta_id, 0)
        if ps[0].inicio > PAUSA_LARGA_S:
            pausas.append(PausaLarga(pregunta_indice=idx, duracion_s=round(ps[0].inicio, 1),
                                     antes_de_responder=True))
        for a, b in zip(ps, ps[1:]):
            hueco = b.inicio - a.fin
            if hueco > PAUSA_LARGA_S:
                pausas.append(PausaLarga(pregunta_indice=idx, duracion_s=round(hueco, 1),
                                         antes_de_responder=False))
    minutos = segundos / 60
    ppm = int(round(palabras_total / minutos)) if minutos > 0 else 0
    total = sum(muletillas.values())
    por_min = round(total / minutos, 1) if minutos > 0 else 0.0
    top = [MuletillaConteo(texto=t, veces=v)
           for t, v in sorted(muletillas.items(), key=lambda kv: (-kv[1], kv[0]))[:3]]
    return Habla(ppm=ppm, ritmo_nota=_nota_ritmo(ppm), muletillas_total=total, muletillas_por_min=por_min,
                 muletillas_nivel=_nivel_muletillas(por_min), muletillas_top=top,
                 pausas_largas=len(pausas), pausas_en_preguntas=sorted({p.pregunta_indice for p in pausas}),
                 detalle_pausas=pausas, respuestas_voz_n=len(voz), respuestas_texto_n=texto_n,
                 recomendacion=_recomendacion(ppm, por_min, top, len(pausas)))
