"""Normalisation de texte multi-écritures (latin, arabe, arabizi).

But : que « Terrain », « terrain », « أرض » et « أَرْض » (avec voyelles) arrivent
dans les modules suivants sous une forme comparable. On NE traduit pas ici.
"""
from __future__ import annotations

import re
import unicodedata

_AR_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u0640]")   # tashkeel + tatweel
_AR_MAP = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
    "ڨ": "ق", "گ": "ق", "پ": "ب", "ڤ": "ف", "چ": "ج",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7",
    "٨": "8", "٩": "9", "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4", "۵": "5",
    "۶": "6", "۷": "7", "۸": "8", "۹": "9", "،": " ", "؟": " ", "؛": " ",
})
_TR_DE = str.maketrans({"ı": "i", "İ": "i", "ğ": "g", "ş": "s", "ç": "c", "ö": "o",
                        "ü": "u", "ä": "a"})
_ARABIC_LETTER = re.compile(r"[\u0600-\u06FF]")


def has_arabic(s: str) -> bool:
    return bool(_ARABIC_LETTER.search(s))


def strip_accents(s: str) -> str:
    s = s.replace("ß", "ss").translate(_TR_DE)
    return "".join(c for c in unicodedata.normalize("NFKD", s) if unicodedata.category(c) != "Mn")


def normalize_text(s: str) -> str:
    """minuscule, sans accents latins ni voyelles arabes, chiffres arabes → 0-9, ponctuation → espace."""
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = _AR_DIACRITICS.sub("", s).translate(_AR_MAP)
    s = strip_accents(s)
    s = re.sub(r"[^\w\s]|_", " ", s)          # \w garde lettres arabes, latines et chiffres
    return re.sub(r"\s+", " ", s).strip()


def tokens(s: str) -> list[str]:
    return normalize_text(s).split()


def ngrams(toks: list[str], nmax: int = 4):
    """Itère (début, fin, expression) du plus long au plus court : sert à reconnaître
    les libellés de plusieurs mots (« zone industrielle », « vente aux enchères »)."""
    n = len(toks)
    for size in range(min(nmax, n), 0, -1):
        for i in range(0, n - size + 1):
            yield i, i + size, " ".join(toks[i:i + size])
