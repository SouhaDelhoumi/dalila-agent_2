"""Extraction des critères d'une demande : lieu, surface, budget, proximité, secteur, intention.

Fonctionne sur le texte normalisé, donc identique en fr, en, tn (lettres arabes ou arabizi)…
Les chiffres arabes-indiens sont déjà convertis par normalize_text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..langue.normalize import normalize_text

_NUM = r"(\d{1,3}(?:[ .]\d{3})+|\d+(?:[.,]\d+)?)"
_SURF = re.compile(_NUM + r"\s*(m2|mc|m|metres?|metre carre|metres carres|متر|م2|hectares?|ha|هكتار|hektar|metrekare)\b")
_BUDGET = re.compile(_NUM + r"\s*(k\s*)?(dt|dinars?|tnd|دينار|دت|د ت|dinar)\b")


def _to_number(raw: str) -> float:
    raw = raw.strip()
    if re.fullmatch(r"\d{1,3}(?:[ .]\d{3})+", raw):
        return float(re.sub(r"[ .]", "", raw))
    return float(raw.replace(",", "."))


@dataclass
class Query:
    texte_norm: str
    surface: int | None = None
    budget: float | None = None
    gouv_ids: list[int] = field(default_factory=list)
    zone_ids: list[int] = field(default_factory=list)
    commodites: list[str] = field(default_factory=list)
    proximite: bool = False
    moins_cher: bool = False
    dev_regional: bool | None = None
    secteurs: list[str] = field(default_factory=list)
    services: list[str] = field(default_factory=list)
    concepts: list[str] = field(default_factory=list)
    chercher: bool = False

    @property
    def a_lieu(self) -> bool:
        return bool(self.gouv_ids or self.zone_ids)


def extract(text: str, ontology) -> Query:
    norm = normalize_text(text)
    q = Query(texte_norm=norm)
    flat = re.sub(r"(\d) (\d{3})\b", r"\1\2", norm)          # « 3 000 » → « 3000 »
    m = _SURF.search(flat)
    if m:
        v = _to_number(m.group(1))
        q.surface = int(v * 10000) if m.group(2).startswith(("hect", "ha", "هكتار", "hektar")) else int(v)
    mb = _BUDGET.search(flat)
    if mb:
        v = _to_number(mb.group(1))
        q.budget = v * (1000 if mb.group(2) else 1)
    for mt in ontology.match(text):
        cid = mt.concept
        if cid not in q.concepts:
            q.concepts.append(cid)
        c = ontology.concepts[cid]
        if cid.startswith("gov_"):
            q.gouv_ids.append(c.extra["gouvId"])
        elif cid.startswith("zone_") and c.extra.get("zoneId"):
            q.zone_ids.append(c.extra["zoneId"])
        elif c.famille == "Commodite":
            q.commodites.append(cid)
        elif c.famille == "Secteur":
            q.secteurs.append(cid)
        elif c.famille == "ServiceAFI":
            q.services.append(cid)
    q.proximite = "i_pres" in q.concepts
    q.moins_cher = "i_moins_cher" in q.concepts
    q.chercher = "i_chercher" in q.concepts
    if "dev_regional" in q.concepts:
        q.dev_regional = True
    # une zone nommée l'emporte sur le gouvernorat qui la contient
    if q.zone_ids:
        q.gouv_ids = []
    return q
