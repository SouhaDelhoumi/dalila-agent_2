"""Services de l'AFI (BF22, BF23, BF24) : identification, fiche, guidage par questions à choix.

Les conditions, pièces, frais et liens viennent UNIQUEMENT des fiches validées de la
base de connaissances (chatbot_connaissances). Rien n'est estimé : si une rubrique est
absente de la fiche, on le dit et on renvoie vers l'AFI.
"""
from __future__ import annotations

import re

from ..langue.normalize import normalize_text
from ..langue.templates import SERVICES, VARIANTS

SERVICE_IDS = list(SERVICES)
# Acquisition : deux régimes. conditions / étapes / documents = numéros de fiches.
ACQ_VARIANTS = {"devreg": {"conds": 13, "steps": None, "docs": 14},
                "littoral": {"conds": 15, "steps": 16, "docs": 17}}
SINGLE = {"srv_situation_fonciere": 18, "srv_hypotheque": 19, "srv_acte_precision": 20,
          "srv_autorisation_vente": 21, "srv_copie_conforme": 22, "srv_mainlevee": 23}
ENCHERE = {"conds": 24, "docs": 25}
GENERIC_PAPER = ["srv_situation_fonciere", "srv_hypotheque", "srv_mainlevee", "srv_copie_conforme"]


def display_index() -> dict[str, str]:
    """texte normalisé d'un bouton → id de service ou de variante (pour résoudre un clic)."""
    idx = {}
    for sid, names in SERVICES.items():
        for n in names.values():
            idx[normalize_text(n)] = sid
    for vid, names in VARIANTS.items():
        for n in names.values():
            idx[normalize_text(n)] = "variant:" + vid
    return idx


_DISPLAY = display_index()


def resolve_button(text: str) -> str | None:
    return _DISPLAY.get(normalize_text(text))


def candidates(ontology, concepts: list[str]) -> list[str]:
    """Services possibles d'après les concepts reconnus (même sans connaître le nom du service)."""
    direct = [c for c in concepts if c in SERVICES]
    if direct:
        return direct
    if "enchere" in concepts:
        return ["srv_enchere"]
    if "acquisition" in concepts:
        return ["srv_acquisition"]
    out: list[str] = []
    for c in concepts:
        out += [x for x in ontology.related(c, "suggestsService") if x not in out]
    if out:
        return out
    if "documents" in concepts or "frais" in concepts:
        return list(GENERIC_PAPER)
    return []


def _kn(db, kid: int) -> str:
    r = db.one("SELECT reponse FROM chatbot_connaissances WHERE id = %s AND actif = 1", (kid,))
    return (r["reponse"] if r else "").replace("\r", "").strip()


def parse_fiche(txt: str) -> dict:
    """Découpe une fiche française en rubriques ; une rubrique absente reste None (jamais devinée)."""
    def grab(rx):
        m = re.search(rx, txt, re.S | re.I)
        return m.group(1).strip() if m else None
    first = txt.split("\n", 1)[0]
    fr = re.search(r"frais\s*:\s*(.+?)\.?\s*$", first, re.I)
    src = grab(r"\(Source\s*:\s*(.+?)\)\s*$")
    url = re.search(r"(https?://[^\s)]+|www\.[^\s)]+)", src or "")
    lieu = re.search(r"([^.\n]*(?:bureau d['’]ordre|bureau d['’]accueil|d[ée]pos[ée]e?s?\s+(?:au|aux|à))[^.\n]*\.?)", txt, re.I)
    return {"frais": fr.group(1).strip() if fr else None,
            "conds": grab(r"Conditions\s*:\s*(.+?)(?:\n[ÉE]tapes|\nD[ée]roulement|\nDocuments requis|\n\n|\Z)"),
            "steps": grab(r"(?:[ÉE]tapes|D[ée]roulement)\s*:\s*(.+?)(?:\nDocuments requis|\n\n|\Z)"),
            "docs": grab(r"Documents requis\s*:\s*(.+?)(?:\n\n|\n\(Source|\Z)"),
            "lieu": lieu.group(1).strip() if lieu else None,
            "source": src, "url": ("https://" + url.group(1)) if url and url.group(1).startswith("www") else (url.group(1) if url else None),
            "texte": txt}


def _cut(s: str | None, n: int = 900) -> str | None:
    return s if not s or len(s) <= n else s[:n].rsplit(" ", 1)[0] + " …"


def fiche(db, service_id: str, variant: str | None = None) -> dict:
    """Fiche prête à rendre : {service, variant, conds, steps, docs, frais, lieu, source, url, kids}."""
    if service_id == "srv_acquisition":
        cfg = ACQ_VARIANTS[variant or "littoral"]
        parts = {k: _kn(db, v) for k, v in cfg.items() if v}
        p = {"service": service_id, "variant": variant, "kids": [v for v in cfg.values() if v]}
        conds = parse_fiche(parts.get("conds", ""))
        docs = parse_fiche(parts.get("docs", ""))
        p.update(conds=_cut(parts.get("conds")), steps=_cut(parts.get("steps")), docs=_cut(parts.get("docs")),
                 frais=None, lieu=conds["lieu"], source=None, url="https://www.afi.nat.tn/", kids=p["kids"])
        return p
    if service_id == "srv_enchere":
        c, d = _kn(db, ENCHERE["conds"]), _kn(db, ENCHERE["docs"])
        pc = parse_fiche(c)
        return {"service": service_id, "variant": None, "conds": _cut(pc["conds"] or c), "steps": _cut(pc["steps"]),
                "docs": _cut(d), "frais": None, "lieu": pc["lieu"], "source": pc["source"], "url": pc["url"],
                "kids": [ENCHERE["conds"], ENCHERE["docs"]]}
    kid = SINGLE.get(service_id)
    if kid is None:
        return {}
    p = parse_fiche(_kn(db, kid))
    return {"service": service_id, "variant": None, "conds": _cut(p["conds"]), "steps": _cut(p["steps"]),
            "docs": _cut(p["docs"]), "frais": p["frais"], "lieu": p["lieu"], "source": p["source"],
            "url": p["url"], "kids": [kid]}
