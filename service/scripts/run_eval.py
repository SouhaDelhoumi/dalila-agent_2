#!/usr/bin/env python3
"""Évalue la compréhension sur data/test_set.jsonl : python scripts/run_eval.py dalila_dev.sqlite"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dalila.apprentissage import evaluate                     # noqa: E402
from dalila.semantique.ontology import Ontology               # noqa: E402
from dalila.traitement.db import Database                     # noqa: E402

onto = Ontology(Database(f"sqlite:///{sys.argv[1]}"))
for r in evaluate.report(onto):
    print(("OK  " if r["ok"] else "KO  ") + f"[{r['lang']}] {r['q']}" + ("" if r["ok"] else f"  manque: {r['manquants']}"))
print(f"\nscore = {evaluate.score(onto):.0%}")
