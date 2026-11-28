"""Arabizi (écriture latine du dialecte : 3 = ع, 7 = ح, 9 = ق, 5 = خ…).

Deux usages :
 1. détecter un mot arabizi (`is_arabizi_token`) ;
 2. le convertir en lettres arabes (`to_arabic`), obligatoire avant la synthèse vocale
    (cahier des charges, annexe) et utile pour comparer avec les libellés arabes.

La conversion est une HEURISTIQUE : les voyelles brèves ne sont pas écrites en arabe,
donc on les supprime ; un dictionnaire de mots fréquents corrige les cas courants.
"""
from __future__ import annotations

import re

# mots fréquents (forme normalisée sans accents) → arabe
WORDS = {
    "n7eb": "نحب", "nheb": "نحب", "nhib": "نحب", "n7ib": "نحب", "n7ebou": "نحبو",
    "3andi": "عندي", "3andek": "عندك", "3andna": "عندنا", "3and": "عند",
    "9at3a": "قطعة", "9it3a": "قطعة", "9ata3": "قطعة", "9ta3": "قطعة", "9ta3a": "قطعة", "9at3it": "قطعة",
    "barcha": "برشا", "brcha": "برشا", "yesser": "ياسر", "behi": "باهي", "mouch": "موش",
    "chnowa": "شنوة", "chneya": "شنية", "chnoua": "شنوة", "fama": "فما", "famma": "فما",
    "tawa": "توا", "taw": "توا", "kifech": "كيفاش", "9addech": "قداش", "9adech": "قداش",
    "w9teh": "وقتاش", "3lech": "علاش", "aalech": "علاش", "bech": "باش", "mta3": "متاع",
    "ard": "أرض", "mchrou3": "مشروع", "sna3a": "صناعة",
    "sna3i": "صناعي", "sna3iya": "صناعية", "man6a9a": "منطقة", "ma9sam": "مقسم",
    "s3ar": "سعر", "5edma": "خدمة", "7out": "حوت",
    "zitoun": "زيتون", "kahraba": "كهرباء", "mina": "ميناء",
    "matar": "مطار", "wra9": "ورق", "wra9et": "ورقات", "flous": "فلوس",
    "wesh": "واش", "wach": "واش", "rani": "راني", "bghit": "بغيت", "bghina": "بغينا",
    "kayen": "كاين", "kayna": "كاينة", "chhal": "شحال", "bzaf": "بزاف", "khoya": "خويا",
    "nabi": "نبي", "nabbi": "نبي", "shn": "شن", "shnu": "شنو", "mazal": "مازال",
}

_DIGITS = {"2": "ء", "3": "ع", "5": "خ", "6": "ط", "7": "ح", "8": "غ", "9": "ق"}
_DIGRAPHS = [("sh", "ش"), ("ch", "ش"), ("kh", "خ"), ("gh", "غ"), ("th", "ث"), ("dh", "ذ"),
             ("ou", "و"), ("aa", "ا"), ("ee", "ي")]
_SINGLES = {"b": "ب", "t": "ت", "j": "ج", "d": "د", "r": "ر", "z": "ز", "s": "س", "f": "ف",
            "k": "ك", "l": "ل", "m": "م", "n": "ن", "h": "ه", "w": "و", "y": "ي", "g": "ڨ",
            "q": "ق", "p": "ب", "v": "ف", "x": "كس", "c": "ك"}
_VOWELS = set("aeiou")
# jetons qui ressemblent à de l'arabizi sans en être (unités, sigles, noms de routes)
_FALSE_POSITIVES = {"m2", "m3", "km2", "h24", "24h", "3g", "4g", "5g", "b2b", "b2c", "2eme",
                    "3eme", "1er", "2d", "3d", "f1", "f2", "f3", "s1", "s2", "s3", "a1", "a3",
                    "a4", "gp1", "gp2", "gp3", "gp4", "gp5", "gp6", "gp7", "rn1", "covid19"}
_ARABIZI_SHAPE = re.compile(r"^(?=.*[a-z])(?=.*[235679])[a-z0-9]{2,}$")
_UNIT = re.compile(r"^\d+(m2|m|dt|km|ha|h|eme|er|e)?$")


def is_arabizi_token(tok: str) -> bool:
    if tok in WORDS:
        return True
    if tok in _FALSE_POSITIVES or _UNIT.match(tok):
        return False
    return bool(_ARABIZI_SHAPE.match(tok)) and len(re.findall(r"\d", tok)) <= 2


def to_arabic(tok: str) -> str:
    """Convertit un mot arabizi en lettres arabes (dictionnaire, puis règles)."""
    if tok in WORDS:
        return WORDS[tok]
    out, i, n = [], 0, len(tok)
    while i < n:
        two = tok[i:i + 2]
        hit = next((a for l, a in _DIGRAPHS if l == two), None)
        if hit:
            out.append(hit); i += 2; continue
        c = tok[i]
        if c in _DIGITS:
            out.append(_DIGITS[c])
        elif c in _SINGLES:
            out.append(_SINGLES[c])
        elif c in _VOWELS:
            if i == 0 or (i == n - 1 and c in "iya"):
                out.append("ا" if c in "aeou" and i == 0 else "ي" if c in "iy" else "ا")
        i += 1
    return "".join(out)


def text_to_arabic(text: str) -> str:
    """Convertit un texte arabizi entier ; les mots non arabizi (français…) restent tels quels."""
    out = []
    for tok in text.split():
        bare = re.sub(r"[^\w]", "", tok.lower())
        out.append(to_arabic(bare) if is_arabizi_token(bare) else tok)
    return " ".join(out)


def arabizi_ratio(tokens: list[str]) -> float:
    return sum(1 for t in tokens if is_arabizi_token(t)) / len(tokens) if tokens else 0.0
