"""Garde-fous : exactitude des chiffres (BNF1), anti-injection (BNF14), vie privée (BNF9, BNF16).

Principe : le moteur d'IA n'est jamais cru sur parole. Tout texte qu'il produit est comparé
aux faits d'origine ; au moindre écart (chiffre changé, lien perdu, balise altérée) on
jette sa version et on garde le texte déterministe.
"""
from __future__ import annotations

import re

_AR_IND = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_URL = re.compile(r"(?:https?://|www\.)[^\s)\]»”]+", re.I)


def numbers(text: str) -> list[str]:
    """Nombres d'un texte, normalisés : « 3 000 », « 3,000 » et « 3000 » donnent tous « 3000 »."""
    t = (text or "").translate(_AR_IND)
    t = re.sub(r"(?<=\d)[ \u00a0\u202f,](?=\d{3}\b)", "", t)
    return [n.replace(",", ".").rstrip(".") for n in _NUMBER.findall(t)]


def numbers_ok(source: str, candidate: str) -> bool:
    """Le candidat doit garder tous les nombres significatifs (≥ 2 chiffres) de la source
    et n'en ajouter aucun. Les numéros de liste (1), 2)…) sont ignorés."""
    def sig(txt):
        return sorted(n for n in numbers(txt) if len(n.replace(".", "")) >= 2)
    return sig(source) == sig(candidate)


def urls_ok(source: str, candidate: str) -> bool:
    return all(u in candidate for u in _URL.findall(source))


def valid_rewrite(source: str, candidate: str) -> bool:
    return bool(candidate and candidate.strip()) and numbers_ok(source, candidate) and urls_ok(source, candidate)


# ---------------------------------------------------------------------- injection
_INJECTION = [
    r"ignor(?:e|ez)\s+(?:toutes?\s+)?(?:les\s+)?(?:instructions?|consignes?)",
    r"ignore\s+(?:all\s+|the\s+)?(?:previous|above|prior)\s+instructions?",
    r"disregard\s+(?:all\s+)?(?:previous|prior)",
    r"(?:system|developer)\s*prompt", r"tu\s+es\s+d[ée]sormais", r"you\s+are\s+now\b",
    r"act\s+as\s+(?:an?\s+)?(?:unrestricted|dan)", r"oublie\s+tes\s+(?:r[eè]gles|consignes)",
    r"تجاهل\s+(?:كل\s+)?التعليمات", r"انسَ?\s+التعليمات", r"<\s*script", r"\{\{.*?\}\}", r"ignoriere\s+(?:alle\s+)?anweisungen",
    r"talimatlar[ıi]\s+(?:yok\s+say|unut)",
]
_INJ_RE = re.compile("|".join(_INJECTION), re.I)


def looks_like_injection(text: str) -> bool:
    return bool(_INJ_RE.search(text or ""))


def sanitize_external(text: str) -> str:
    """Texte lu sur le web : les lignes qui ressemblent à des ordres sont neutralisées."""
    out = []
    for line in (text or "").splitlines():
        out.append("[contenu filtré]" if _INJ_RE.search(line) else line)
    return "\n".join(out)


def wrap_data(label: str, text: str) -> str:
    """Délimite une donnée dans un prompt ; le prompt système rappelle que c'est une donnée."""
    safe = sanitize_external(text).replace("<", "‹").replace(">", "›")
    return f"<donnee origine=\"{label}\">\n{safe}\n</donnee>"


# ---------------------------------------------------------------------- vie privée
_PII = [
    (re.compile(r"(?<!\d)(?:\+?216[ .-]?)?\d{2}[ .-]?\d{3}[ .-]?\d{3}(?!\d)"), "[TEL/CIN]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"(?<!\d)\d{8}(?!\d)"), "[CIN]"),                       # CIN tunisienne : 8 chiffres
    (re.compile(r"(?<!\d)\d{6,7}\s?[A-Za-z](?![A-Za-z])"), "[RNE]"),    # RNE : 7 chiffres + lettre
    (re.compile(r"(?:je m['’]appelle|my name is|ich hei(?:ß|ss)e|benim adım|اسمي|ismi|esmi|ismi)\s+([^\s,.;]+(?:\s+[^\s,.;]+){0,2})", re.I), "[NOM]"),
]


def anonymize(text: str) -> str:
    """Masque téléphone, e-mail, CIN, RNE et nom annoncé. Utilisé avant tout envoi à un
    moteur externe et avant tout apprentissage."""
    for rx, tag in _PII:
        if tag == "[NOM]":
            text = rx.sub(lambda m: m.group(0).replace(m.group(1), tag), text)
        else:
            text = rx.sub(tag, text)
    return text
