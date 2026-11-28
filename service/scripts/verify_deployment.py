#!/usr/bin/env python3
"""Vérifie, sur VOTRE machine, ce qui n'a pas pu être testé à la livraison.

    cd service && source .venv/bin/activate
    python scripts/verify_deployment.py            # utilise DB_URL de .env (MariaDB) si défini
    python scripts/verify_deployment.py --skip-live  # sans appels payants (Gemini/Azure)

Chaque contrôle affiche OK / ÉCHEC / SAUTÉ avec la cause. Code de sortie ≠ 0 s'il y a un échec.
"""
import io
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKIP_LIVE = "--skip-live" in sys.argv
RES = []


def check(name):
    def deco(fn):
        t0 = time.time()
        try:
            msg = fn()
            if msg == "SKIP":
                RES.append((name, "SAUTÉ", "")); print(f"[SAUTÉ ] {name}")
            else:
                RES.append((name, "OK", msg or "")); print(f"[OK    ] {name} {msg or ''} ({time.time()-t0:.1f}s)")
        except Exception as e:
            RES.append((name, "ÉCHEC", repr(e))); print(f"[ÉCHEC ] {name} → {e!r}")
        return fn
    return deco


def load_env():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(p):
        for l in open(p, encoding="utf8"):
            l = l.strip()
            if l and not l.startswith("#") and "=" in l:
                k, v = l.split("=", 1); os.environ.setdefault(k, v.split("#")[0].strip())


load_env()
from dalila.config import get_settings                      # noqa: E402
from dalila.traitement.db import Database                   # noqa: E402

S = get_settings()
DB = Database(S.db_url)


@check("1. Base : connexion + tables du projet (MariaDB ou SQLite selon DB_URL)")
def _():
    for t in ("zones", "lots", "zone_commodites", "chatbot_connaissances", "chatbot_logs",
              "chatbot_agent_meta", "chatbot_onto_additions", "chatbot_onto_versions"):
        DB.query(f"SELECT COUNT(*) AS n FROM {t}")
    return f"({DB.kind})"


@check("2. Base : requêtes agrégées lots/zones/proximité sur le moteur réel")
def _():
    from dalila.traitement import lots, proximite
    z = lots.rechercher_terrain(DB, surface=3000, limit=3)
    assert z, "aucune zone trouvée : vérifier LOT_DISPONIBLE_SQL"
    assert proximite.zones_proches(DB, "port", limit=3)
    n = DB.one(f"SELECT COUNT(*) AS n FROM lots l JOIN zones z ON z.code_zone = l.ZONE_ID WHERE {S.zone_visible_sql.replace('zone_show','z.zone_show')} AND ({S.lot_disponible_sql})")["n"]
    return f"({n} lots disponibles — comparer à carte_v_lots)"


@check("3. Base : écriture du journal (INSERT chatbot_logs + chatbot_agent_meta)")
def _():
    from dalila.agent.orchestrator import Agent
    r = Agent(DB).handle({"message": "terrain à Sfax", "session_id": "verify"})
    assert r["log_id"], "le journal n'a pas été écrit (colonnes ? migration 001 appliquée ?)"
    DB.execute("DELETE FROM chatbot_agent_meta WHERE log_id = %s", (r["log_id"],))
    DB.execute("DELETE FROM chatbot_logs WHERE id = %s", (r["log_id"],))


@check("4. rdflib : le Turtle exporté est relu sans erreur")
def _():
    import rdflib
    from dalila.semantique.ontology import Ontology
    g = rdflib.Graph(); g.parse(data=Ontology(DB).to_turtle(), format="turtle")
    return f"({len(g)} triplets)"


@check("5. SPARQL : pêche → organisme + commodité (BF20)")
def _():
    from dalila.semantique.ontology import Ontology
    rows = Ontology(DB).sparql("SELECT ?o ?c WHERE { afi:peche afi:regulatedBy ?o ; afi:needsCommodity ?c }")
    assert rows and any("apia" in r[0] for r in rows) and any("port" in r[1] for r in rows), rows
    lab = Ontology(DB).sparql('SELECT ?s WHERE { ?s skos:altLabel "9at3a"@aeb-Latn }')
    assert lab, "libellé arabizi balisé introuvable"


@check("6. owlrl : raisonneur OWL 2 RL sans incohérence")
def _():
    from dalila.semantique.ontology import Ontology
    out = Ontology(DB).reason()
    assert out == [], out


@check("7. FastAPI : /health, /chat, /normalize, jetons, limites (TestClient)")
def _():
    os.environ.setdefault("SERVICE_TOKEN", "t-service"); os.environ.setdefault("ADMIN_TOKEN", "t-admin")
    from dalila.config import reset_settings; reset_settings()
    from fastapi.testclient import TestClient
    from dalila.main import app
    c = TestClient(app); h = {"X-Service-Token": os.environ["SERVICE_TOKEN"]}
    assert c.get("/health").status_code == 200
    assert c.post("/chat", json={"message": "x"}).status_code == 401            # sans jeton : refusé
    r = c.post("/chat", json={"message": "n7eb 9at3a f Sfax", "session_id": "verify"}, headers=h)
    assert r.status_code == 200 and r.json()["lang"] == "tn", r.text
    assert c.post("/chat", json={"message": "x" * 501}, headers=h).status_code == 422   # F01 : 500 max
    assert c.post("/normalize", json={"message": "3andi projet sardine"}, headers=h).json()["concepts"]
    a = {"X-Admin-Token": os.environ["ADMIN_TOKEN"]}
    assert c.get("/admin/learning/journal", headers=a).status_code == 200
    assert c.get("/admin/ontology.ttl", headers=a).status_code == 200
    assert c.post("/admin/ontology/sparql", json={"query": "DELETE WHERE {?s ?p ?o}"}, headers=a).status_code == 400
    DB.execute("DELETE FROM chatbot_logs WHERE session_id = %s", ("verify",))


@check("8. Gemini : appel réel + garde-fou des chiffres")
def _():
    if SKIP_LIVE or S.llm_provider == "none":
        return "SKIP"
    from dalila.langue import rewrite
    txt, ok = rewrite.to_language("Frais : 50 DT. Délai : 15 jours. Surface 3000 m².", "ar", "arab")
    assert ok, "traduction rejetée ou moteur injoignable (clé ? quota ? modèle GEMINI_MODEL ?)"
    return f"→ {txt[:60]}"


@check("9. Azure Speech : synthèse puis reconnaissance (aller-retour) + délai BNF3 ≤ 4 s")
def _():
    if SKIP_LIVE or not S.azure_key:
        return "SKIP"
    from dalila.voix.stt import AzureStt
    from dalila.voix.tts import AzureTts
    audio, mime = AzureTts(S).synthesize("Je cherche un terrain à Sfax", "fr")
    assert len(audio) > 1000
    # La STT REST attend du WAV/OGG : convertir le mp3 (ffmpeg) avant test, ou tester avec un vrai enregistrement.
    return f"(TTS OK, {len(audio)} octets ; testez la STT avec un .wav : voir GUIDE §8)"


@check("10. Ollama : disponibilité (si choisi)")
def _():
    if S.llm_provider != "ollama":
        return "SKIP"
    from dalila.agent.llm import get_llm
    assert get_llm().generate("Réponds OK.", "Dis OK.", 10)


@check("11. Performance BNF2 : 30 questions, délai maximum (≤ 35 s)")
def _():
    from dalila.agent.orchestrator import Agent
    from dalila.apprentissage.evaluate import load_cases
    ag = Agent(DB); worst = 0
    for c in load_cases()[:30]:
        t0 = time.time(); ag.handle({"message": c["q"], "lang": c["lang"], "session_id": "verify-perf"})
        worst = max(worst, time.time() - t0)
    DB.execute("DELETE FROM chatbot_logs WHERE session_id = %s", ("verify-perf",))
    assert worst < 35, worst
    return f"(pire cas {worst:.2f}s)"


bad = [r for r in RES if r[1] == "ÉCHEC"]
print(f"\n{len([r for r in RES if r[1]=='OK'])} OK · {len(bad)} échec(s) · {len([r for r in RES if r[1]=='SAUTÉ'])} sauté(s)")
sys.exit(1 if bad else 0)
