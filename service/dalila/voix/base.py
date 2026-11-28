"""Voix : interfaces STT (parole → texte) et TTS (texte → parole), moteurs interchangeables (BNF10).

Règle d'or (BNF4) : si un moteur vocal est indisponible, on lève `VoiceUnavailable`.
L'API répond alors 503 + {"fallback": "browser"} et le navigateur prend le relais
avec la reconnaissance/synthèse intégrées ; le chat texte continue sans interruption.
Aucun audio n'est écrit sur disque ni journalisé (BNF8) : il traverse la mémoire.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..communication import tags
from ..config import LANGS
from ..langue.arabizi import text_to_arabic


class VoiceUnavailable(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    lang_hint: str


class SttEngine:
    name = "base"

    def transcribe(self, audio: bytes, mime: str, lang: str) -> Transcript:   # pragma: no cover
        raise NotImplementedError


class TtsEngine:
    name = "base"

    def synthesize(self, text: str, lang: str) -> tuple[bytes, str]:          # pragma: no cover
        raise NotImplementedError


# ------------------------------------------------------------------ préparation du texte lu
_SPOKEN_UNITS = {
    "fr": {"m²": " mètres carrés", "DT": " dinars", "km": " kilomètres"},
    "en": {"m²": " square meters", "DT": " dinars", "km": " kilometers"},
    "de": {"m²": " Quadratmeter", "DT": " Dinar", "km": " Kilometer"},
    "tr": {"m²": " metrekare", "DT": " dinar", "km": " kilometre"},
    "ar": {"m²": " متر مربع", "DT": " دينار", "km": " كيلومتر", "د.ت": " دينار", "م²": " متر مربع", "كم": " كيلومتر"},
}
_SPOKEN_UNITS["tn"] = _SPOKEN_UNITS["dz"] = _SPOKEN_UNITS["ly"] = _SPOKEN_UNITS["ar"]


def prepare_for_tts(text: str, lang: str, script: str) -> str:
    """Texte → texte prononçable : balises retirées (BNF7), unités épelées, arabizi → lettres arabes
    (annexe du cahier des charges), puces et symboles supprimés."""
    txt = tags.strip(text)
    for unit, spoken in _SPOKEN_UNITS.get(lang, {}).items():
        txt = txt.replace(unit, spoken)
    txt = re.sub(r"https?://\S+|www\.\S+", "", txt)              # on ne lit pas les URL
    txt = re.sub(r"[•→·\-–—]+\s*", ", ", txt)
    if lang in ("tn", "dz", "ly") and script == "latn":
        txt = text_to_arabic(txt)
    return re.sub(r"\s+", " ", txt).strip()


def voice_for(lang: str) -> tuple[str, bool]:
    """(code région, voix de repli ?). Un dialecte sans voix dédiée serait lu en arabe standard."""
    return LANGS[lang]["voice"], False
