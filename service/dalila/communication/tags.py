"""Balises de réponse de Dalila : [[ZONE:id:nom]], [[LOT:id:nom]], [[CHOIX:texte]], [[PDF:url:libellé]].

Le point délicat (BF5) : quand une réponse est reformulée par un moteur d'IA, les balises
et les chiffres ne doivent pas être altérés. On les remplace donc par des jetons opaques
avant la reformulation, puis on les remet à la place exacte (`protect` / `restore`).
"""
from __future__ import annotations

import re

TAG_RE = re.compile(r"\[\[(ZONE|LOT|CHOIX|PDF):([^\]]*)\]\]")


def zone(zone_id, nom: str) -> str:
    return f"[[ZONE:{zone_id}:{nom}]]"


def lot(lot_id, nom: str) -> str:
    return f"[[LOT:{lot_id}:{nom}]]"


def choix(texte: str) -> str:
    return f"[[CHOIX:{texte}]]"


def pdf(url: str, libelle: str) -> str:
    return f"[[PDF:{url}:{libelle}]]"


def protect(text: str) -> tuple[str, dict[str, str]]:
    """Remplace chaque balise par un jeton ⟦T0⟧, ⟦T1⟧… ; renvoie (texte, table)."""
    table: dict[str, str] = {}

    def sub(m: re.Match) -> str:
        key = f"⟦T{len(table)}⟧"
        table[key] = m.group(0)
        return key

    return TAG_RE.sub(sub, text), table


def restore(text: str, table: dict[str, str]) -> str:
    for key, tag in table.items():
        text = text.replace(key, tag)
    return text


def tokens_intact(text: str, table: dict[str, str]) -> bool:
    """Vrai si tous les jetons sont présents exactement une fois (contrôle anti-altération)."""
    return all(text.count(k) == 1 for k in table)


def extract(text: str) -> list[dict]:
    return [{"type": m.group(1), "valeur": m.group(2)} for m in TAG_RE.finditer(text)]


def strip(text: str) -> str:
    """Texte sans balises (pour la voix, BNF7 : la lecture ne prononce pas les balises)."""
    def sub(m: re.Match) -> str:
        kind, body = m.groups()
        if kind in ("ZONE", "LOT", "PDF"):
            return body.split(":", 1)[-1]
        return ""   # CHOIX : bouton, pas de lecture
    return re.sub(r"\n{3,}", "\n\n", TAG_RE.sub(sub, text)).strip()
