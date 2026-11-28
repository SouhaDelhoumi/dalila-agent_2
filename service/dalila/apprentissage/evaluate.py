"""Jeu de test (BNF17) : 25+ questions dans les 8 langues avec les concepts attendus.

Sert à (1) mesurer la compréhension, (2) bloquer toute publication d'apprentissage qui
ferait baisser le score (non-régression), (3) comparer deux versions de l'ontologie.
"""
from __future__ import annotations

import json
import os

from ..config import get_settings


def load_cases(path: str | None = None) -> list[dict]:
    path = path or os.path.join(get_settings().data_dir, "test_set.jsonl")
    with open(path, encoding="utf8") as f:
        return [json.loads(l) for l in f if l.strip()]


def score(ontology, cases: list[dict] | None = None) -> float:
    """Part des questions pour lesquelles TOUS les concepts attendus sont reconnus."""
    cases = cases or load_cases()
    ok = sum(1 for c in cases if set(c["concepts"]) <= set(ontology.concepts_of(c["q"])))
    return ok / len(cases) if cases else 1.0


def report(ontology, cases=None) -> list[dict]:
    cases = cases or load_cases()
    out = []
    for c in cases:
        got = ontology.concepts_of(c["q"])
        miss = sorted(set(c["concepts"]) - set(got))
        out.append({"q": c["q"], "lang": c["lang"], "ok": not miss, "manquants": miss, "reconnus": got})
    return out
