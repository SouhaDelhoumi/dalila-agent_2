"""Publication, journal et retour arrière des ajouts appris (BF18, BF19, BNF15).

Cycle : candidat → contrôles automatiques → (si tout passe et LEARN_AUTO_PUBLISH) publication
immédiate, SANS validation humaine préalable, mais avec journal complet et annulation en un clic.
Annuler = status 'annule' + rechargement de l'ontologie : la version suivante n'a plus l'ajout.
"""
from __future__ import annotations

from . import checks
from .candidates import find_synonym_candidates
from .evaluate import score


def current_version(db) -> int:
    r = db.one("SELECT MAX(version) AS v FROM chatbot_onto_versions")
    return int(r["v"] or 1) if r else 1


def snapshot(db, ontology, motif: str) -> int:
    v = current_version(db) + 1
    ontology.version = v
    now = db.now()
    db.execute(f"INSERT INTO chatbot_onto_versions (version, turtle, motif, created_at) VALUES (%s,%s,%s,{now})",
               (v, ontology.to_turtle(), motif[:250]))
    return v


def run_learning(db, ontology, auto_publish: bool = True, since_id: int = 0) -> dict:
    """Une passe d'apprentissage (à lancer par cron, ex. toutes les nuits)."""
    from ..config import get_settings
    summary = {"publies": [], "rejetes": [], "en_attente": []}
    for cand in find_synonym_candidates(db, ontology, since_id):
        if cand.nb_sessions < get_settings().learn_min_sessions:
            summary["en_attente"].append({"label": cand.label, "concept": cand.concept_id, "sessions": cand.nb_sessions})
            continue
        if db.one("SELECT id FROM chatbot_onto_additions WHERE kind='synonyme' AND concept_id=%s AND label=%s "
                  "AND lang=%s AND status IN ('publie','rejete')", (cand.concept_id, cand.label, cand.lang)):
            continue                                              # déjà traité : pas de doublon
        res = checks.run_checks(cand, ontology, db, score)
        ok = checks.passed(res)
        status = "publie" if (ok and auto_publish) else "rejete"
        now = db.now()
        aid = db.execute(
            "INSERT INTO chatbot_onto_additions (kind, concept_id, label, lang, origine, nb_sessions, controle, status, "
            f"created_at, updated_at) VALUES ('synonyme',%s,%s,%s,%s,%s,%s,%s,{now},{now})",
            (cand.concept_id, cand.label, cand.lang, "sessions: " + ", ".join(sorted(cand.sessions))[:200],
             cand.nb_sessions, checks.as_json(res), status))
        if status == "publie":
            ontology.apply_addition("synonyme", cand.concept_id, cand.label, cand.lang, addition_id=aid)
            ontology._reindex()
            v = snapshot(db, ontology, f"synonyme « {cand.label} » → {cand.concept_id}")
            db.execute("UPDATE chatbot_onto_additions SET version_publiee=%s WHERE id=%s", (v, aid))
            summary["publies"].append({"id": aid, "label": cand.label, "concept": cand.concept_id, "version": v})
        else:
            summary["rejetes"].append({"id": aid, "label": cand.label, "controle": {k: d for k, (o, d) in res.items() if not o}})
    return summary


def rollback(db, ontology, addition_id: int, par: str = "admin") -> bool:
    row = db.one("SELECT id, status FROM chatbot_onto_additions WHERE id = %s", (addition_id,))
    if not row or row["status"] != "publie":
        return False
    now = db.now()
    db.execute(f"UPDATE chatbot_onto_additions SET status='annule', annule_par=%s, updated_at={now} WHERE id=%s",
               (par[:80], addition_id))
    ontology.reload()                                              # repart de la graine + ajouts encore publiés
    v = snapshot(db, ontology, f"annulation de l'ajout #{addition_id}")
    return bool(v)


def journal(db, limit: int = 100) -> list[dict]:
    return db.query("SELECT id, kind, concept_id, label, lang, origine, nb_sessions, controle, status, "
                    "version_publiee, annule_par, created_at FROM chatbot_onto_additions ORDER BY id DESC LIMIT %s", (limit,))
