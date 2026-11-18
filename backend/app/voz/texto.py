"""Streaming por oraciones y limpieza para TTS (copiado de referencia/simulador-voz/app/prompts.py)."""
import re

# Fin de oración seguido de espacio: así no se corta "Node.js" ni "v2.5"
_BOUNDARY = re.compile(r"[.!?…]+[\"')»]*\s+")


def pop_sentences(buffer: str, min_chars: int = 25) -> tuple[list[str], str]:
    """Saca del buffer las oraciones completas; junta las muy cortas con la siguiente."""
    sentences: list[str] = []
    start = 0
    for match in _BOUNDARY.finditer(buffer):
        candidate = buffer[start:match.end()].strip()
        if len(candidate) >= min_chars:
            sentences.append(candidate)
            start = match.end()
    return sentences, buffer[start:]


_MARKDOWN = re.compile(r"[*_#`>|~]+")


def clean_for_tts(text: str) -> str:
    """Quita restos de markdown que el TTS leería en voz alta."""
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.M)
    text = _MARKDOWN.sub("", text)
    return re.sub(r"\s+", " ", text).strip()
