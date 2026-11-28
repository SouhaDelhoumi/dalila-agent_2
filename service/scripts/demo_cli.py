#!/usr/bin/env python3
"""Démo en terminal, sans Laravel ni serveur : python scripts/demo_cli.py [dalila_dev.sqlite]

Tapez une question dans n'importe laquelle des 8 langues ; « quit » pour sortir.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dalila.agent.orchestrator import Agent          # noqa: E402
from dalila.traitement.db import Database            # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else "dalila_dev.sqlite"
agent = Agent(Database(f"sqlite:///{path}"))
history = []
print("Dalila – démo (quit pour sortir)")
while True:
    try:
        q = input("\nVous > ").strip()
    except (EOFError, KeyboardInterrupt):
        break
    if q.lower() in ("quit", "exit", ""):
        break
    r = agent.handle({"message": q, "history": history, "session_id": "cli"})
    print(f"\nDalila [{r['lang']}/{r['script']} · {r['source']} · {r['ms']} ms] >\n{r['message']}")
    history += [{"role": "user", "content": q}, {"role": "assistant", "content": r["message"]}]
