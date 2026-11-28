"""Contrôles automatiques avant toute publication (BF19, BNF15, BNF17, BNF18).

Un ajout n'est publié que si TOUS les contrôles passent. Le résultat de chacun est
gardé (JSON) dans le journal pour être relu par l'administrateur.
"""
from __future__ import annotations

import json
import os
import re

from ..config import get_settings
from ..langue.normalize import normalize_text

# contenu qu'un visiteur ne peut JAMAIS enseigner (BNF18) : chiffres métier, états, prix, conditions
_FORBIDDEN = re.compile(r"\d|dt\b|dinar|prix|price|سعر|disponib|available|vendu|libre|frais|fees|condition|شروط", re.I)


def run_checks(cand, ontology, db, evaluate) -> dict:
    """Renvoie {nom: (ok, détail)} ; `evaluate(ontology) -> float` mesure le taux de réussite du jeu de test."""
    s = get_settings()
    res: dict[str, tuple[bool, str]] = {}
    res["sessions_distinctes"] = (cand.nb_sessions >= s.learn_min_sessions,
                                  f"{cand.nb_sessions} session(s), minimum {s.learn_min_sessions}")
    res["pas_de_donnee_metier"] = (not _FORBIDDEN.search(cand.label),
                                   "le libellé ne contient ni chiffre, ni prix, ni statut, ni condition")
    res["concept_existant"] = (cand.concept_id in ontology.concepts, f"cible : {cand.concept_id}")
    norm = normalize_text(cand.label)
    conflict = [c for c in ontology.index.get(norm, []) if c != cand.concept_id]
    res["pas_de_conflit"] = (not conflict, f"libellé déjà utilisé par : {conflict}" if conflict else "libellé libre")
    from ..agent.guard import anonymize
    res["pas_de_donnee_personnelle"] = (anonymize(cand.label) == cand.label, "aucun téléphone/e-mail/CIN/nom")
    res["libelle_raisonnable"] = (2 < len(norm) <= 40, f"longueur {len(norm)}")
    if all(ok for ok, _ in res.values()):
        # simulation : on applique à une COPIE, on contrôle la cohérence, puis la non-régression
        from ..semantique.ontology import Ontology
        trial = Ontology(db)
        trial.apply_addition("synonyme", cand.concept_id, cand.label, cand.lang)
        trial._reindex()
        problems = trial.check_consistency()
        res["ontologie_coherente"] = (not problems, "; ".join(problems[:3]) or "aucun conflit")
        before, after = evaluate(ontology), evaluate(trial)
        res["non_regression"] = (after + 1e-9 >= before, f"jeu de test : {before:.3f} → {after:.3f}")
    return res


def passed(res: dict) -> bool:
    return all(ok for ok, _ in res.values())


def as_json(res: dict) -> str:
    return json.dumps({k: {"ok": ok, "detail": d} for k, (ok, d) in res.items()}, ensure_ascii=False)
