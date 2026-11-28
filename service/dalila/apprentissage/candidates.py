"""Détection des candidats à l'apprentissage (BF12, BF18).

On part du journal chatbot_logs + chatbot_agent_meta. Trois signaux :
  1. questions non comprises (comprise = 0) ;
  2. questions suivies d'un avis négatif ;
  3. mots inconnus qui reviennent (candidats SYNONYMES).

Un candidat synonyme « mot X → concept C » est proposé quand, dans une même session,
une question contenant X n'a pas été comprise PUIS le visiteur a reformulé en utilisant
un mot que l'ontologie rattache à C (ou a cliqué un bouton menant à C). On n'apprend
donc que ce que les visiteurs ont eux-mêmes relié, jamais une supposition du système.
Tout est calculé sur des questions anonymisées (BNF16).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from ..agent import guard
from ..config import get_settings
from ..langue.arabizi import is_arabizi_token
from ..langue.normalize import has_arabic, tokens

_STOP = set("le la les de des du un une et ou a au en dans pour par sur avec je tu il nous vous est the of and to in "
            "for on with is are an f fi men b3 3la w wa ya ma mta3 el l in am im barcha brcha yesser bzaf chwaya "
            "chwaya cv sidi lella".split())


@dataclass
class Candidate:
    kind: str                        # synonyme
    concept_id: str
    label: str
    lang: str                        # clé de langue de seed (tn_latn, tn, fr…)
    sessions: set = field(default_factory=set)
    exemples: list[str] = field(default_factory=list)

    @property
    def nb_sessions(self) -> int:
        return len(self.sessions)


def _lang_key(tok: str, log_lang: str) -> str:
    if has_arabic(tok):
        return log_lang if log_lang in ("tn", "dz", "ly") else "ar"
    return f"{log_lang}_latn" if log_lang in ("tn", "dz", "ly") else log_lang


def questions_non_comprises(db, limit: int = 200) -> list[dict]:
    """Pour le tableau de bord : ce que Dalila n'a pas compris ou mal répondu (BF12)."""
    neg = ",".join(str(x) for x in get_settings().avis_negatif)
    return db.query(
        "SELECT l.id, l.session_id, l.question, l.lang, l.avis, m.comprise, m.confidence "
        "FROM chatbot_logs l LEFT JOIN chatbot_agent_meta m ON m.log_id = l.id "
        f"WHERE (m.comprise = 0 OR l.avis IN ({neg}) OR l.flagged_as_incomplete = 1) "
        "ORDER BY l.id DESC LIMIT %s", (limit,))


def find_synonym_candidates(db, ontology, since_id: int = 0) -> list[Candidate]:
    rows = db.query("SELECT l.id, l.session_id, l.question, l.lang, COALESCE(m.comprise, 1) AS comprise, l.avis "
                    "FROM chatbot_logs l LEFT JOIN chatbot_agent_meta m ON m.log_id = l.id "
                    "WHERE l.id > %s AND l.session_id IS NOT NULL ORDER BY l.session_id, l.id", (since_id,))
    by_session: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_session[r["session_id"]].append(r)
    found: dict[tuple, Candidate] = {}
    for sid, msgs in by_session.items():
        for i, bad in enumerate(msgs):
            if bad["comprise"]:
                continue
            unknown = [t for t in tokens(bad["question"]) if len(t) >= 3 and t not in _STOP and not t.isdigit()
                       and not ontology.match(t, fuzzy=False)]
            if len(unknown) != 1:        # 0 : rien à apprendre ; ≥ 2 : on ne sait pas quel mot porte le sens
                continue
            for good in msgs[i + 1:i + 3]:                       # la reformulation suit de près
                if not good["comprise"] or good["avis"] in get_settings().avis_negatif:
                    continue
                cids = [c for c in ontology.concepts_of(good["question"])
                        if not c.startswith(("gov_", "zone_")) and ontology.concepts[c].famille != "Dialogue"]
                if len(cids) != 1:                               # ambigu : on n'apprend pas
                    continue
                for tok in unknown:
                    key = (cids[0], tok)
                    c = found.setdefault(key, Candidate("synonyme", cids[0], tok, _lang_key(tok, bad["lang"])))
                    c.sessions.add(sid)
                    if len(c.exemples) < 3:
                        c.exemples.append(guard.anonymize(bad["question"])[:120])
                break
    return sorted(found.values(), key=lambda c: -c.nb_sessions)
