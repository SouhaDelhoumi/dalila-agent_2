#!/usr/bin/env python3
"""Exporte l'ontologie au format Turtle (OWL/RDF) : python scripts/build_ontology.py <base> data/afi.ttl"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dalila.semantique.ontology import Ontology          # noqa: E402
from dalila.traitement.db import Database                # noqa: E402

db = Database(sys.argv[1] if "://" in sys.argv[1] else f"sqlite:///{sys.argv[1]}")
o = Ontology(db)
problems = o.check_consistency()
if problems:
    sys.exit("Ontologie incohérente :\n- " + "\n- ".join(problems))
open(sys.argv[2], "w", encoding="utf8").write(o.to_turtle())
print(f"{len(o.concepts)} concepts exportés dans {sys.argv[2]}")
