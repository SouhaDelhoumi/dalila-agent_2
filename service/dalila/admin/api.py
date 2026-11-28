"""API d'administration (BF/Cas 16, 17) : tout se pilote sans toucher au code.

Les écrans du back-office Laravel appellent ces routes (jeton X-Admin-Token) :
  /admin/unanswered           questions non comprises ou mal notées (BF12)
  /admin/needs                besoins agrégés des visiteurs (table chatbot_besoins)
  /admin/learning/*           lancer l'apprentissage, journal, annuler un ajout
  /admin/sources/*            ajouter/supprimer une URL, relire, état de lecture
  /admin/ontology/*           export Turtle, contrôle de cohérence, requête SPARQL
  /admin/settings             moteurs d'IA/voix et langues actives
"""
from __future__ import annotations

import hmac
import json

from fastapi import APIRouter, Depends, Header, HTTPException

from ..apprentissage import candidates, evaluate, publisher
from ..config import LANGS, get_settings
from ..sources import fetcher

ALLOWED_SETTINGS = {
    "llm_provider": {"gemini", "ollama", "none"},
    "stt_provider": {"browser", "azure", "whisper_local"},
    "tts_provider": {"browser", "azure"},
}


def build_router(state) -> APIRouter:
    """`state` expose .db, .agent, .onto (voir main.py)."""

    def auth(x_admin_token: str = Header(default="")):
        tok = get_settings().admin_token
        if not tok or not hmac.compare_digest(tok, x_admin_token):    # sans jeton configuré : tout est refusé
            raise HTTPException(401, "jeton administrateur invalide")

    r = APIRouter(prefix="/admin", dependencies=[Depends(auth)])

    @r.get("/unanswered")
    def unanswered(limit: int = 200):
        return candidates.questions_non_comprises(state.db, min(limit, 1000))

    @r.get("/needs")
    def needs(limit: int = 100):
        return state.db.query("SELECT id, session_id, nb_questions, lieux, superficie, secteurs, budget, langue, "
                              "derniere_activite FROM chatbot_besoins ORDER BY derniere_activite DESC LIMIT %s", (limit,))

    # ---- apprentissage
    @r.post("/learning/run")
    def learning_run(auto_publish: bool | None = None):
        s = get_settings()
        out = publisher.run_learning(state.db, state.onto, s.learn_auto_publish if auto_publish is None else auto_publish)
        if out["publies"]:
            state.agent.index.build(state.agent.index.items)           # l'index voit les nouveaux synonymes
        return out

    @r.get("/learning/journal")
    def learning_journal(limit: int = 100):
        rows = publisher.journal(state.db, limit)
        for x in rows:
            try:
                x["controle"] = json.loads(x["controle"] or "{}")
            except ValueError:
                pass
        return rows

    @r.post("/learning/{addition_id}/rollback")
    def learning_rollback(addition_id: int):
        if not publisher.rollback(state.db, state.onto, addition_id):
            raise HTTPException(404, "ajout introuvable ou déjà annulé")
        state.agent.index.build(state.agent.index.items)
        return {"ok": True, "version": state.onto.version}

    @r.get("/evaluation")
    def evaluation():
        return {"score": evaluate.score(state.onto), "detail": evaluate.report(state.onto)}

    # ---- sources
    @r.get("/sources")
    def sources_list():
        return state.db.query("SELECT s.id, s.source, s.url, s.titre, LENGTH(s.contenu) AS nb, st.statut, st.derniere_lecture, "
                              "st.dernier_succes, st.erreur FROM chatbot_sources s LEFT JOIN chatbot_source_status st "
                              "ON st.source_id = CONCAT(s.source, '#', s.id) ORDER BY s.source, s.id"
                              if state.db.kind == "mysql" else
                              "SELECT s.id, s.source, s.url, s.titre, LENGTH(s.contenu) AS nb, st.statut, st.derniere_lecture, "
                              "st.dernier_succes, st.erreur FROM chatbot_sources s LEFT JOIN chatbot_source_status st "
                              "ON st.source_id = s.source || '#' || s.id ORDER BY s.source, s.id")

    @r.post("/sources")
    def sources_add(payload: dict):
        try:
            sid = fetcher.add_source(state.db, payload["source"], payload["url"], payload.get("titre"))
        except (KeyError, ValueError) as e:
            raise HTTPException(422, str(e))
        return {"id": sid}

    @r.delete("/sources/{source_id}")
    def sources_delete(source_id: int):
        fetcher.remove_source(state.db, source_id)
        return {"ok": True}

    @r.post("/sources/refresh")
    def sources_refresh(source: str | None = None):
        out = fetcher.refresh_all(state.db, source)
        state.agent.index.load_from_db()
        return {"lues": len(out), "echecs": [o for o in out if o["statut"] != "ok"]}

    # ---- ontologie
    @r.get("/ontology.ttl")
    def ontology_ttl():
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(state.onto.to_turtle(), media_type="text/turtle; charset=utf-8")

    @r.post("/ontology/check")
    def ontology_check():
        return {"problemes": state.onto.check_consistency(), "raisonneur": state.onto.reason(),
                "version": state.onto.version, "concepts": len(state.onto.concepts)}

    @r.post("/ontology/sparql")
    def ontology_sparql(payload: dict):
        q = payload.get("query", "")
        if any(w in q.upper() for w in ("INSERT", "DELETE", "DROP", "LOAD", "CLEAR")):
            raise HTTPException(400, "lecture seule")
        return {"lignes": state.onto.sparql(q)}

    # ---- réglages
    @r.get("/settings")
    def settings_get():
        s = get_settings()
        return {"llm_provider": s.llm_provider, "stt_provider": s.stt_provider, "tts_provider": s.tts_provider,
                "active_langs": list(s.active_langs), "langues_disponibles": list(LANGS)}

    @r.put("/settings")
    def settings_put(payload: dict):
        s = get_settings()
        for k, allowed in ALLOWED_SETTINGS.items():
            if k in payload:
                if payload[k] not in allowed:
                    raise HTTPException(422, f"{k} doit être dans {sorted(allowed)}")
                setattr(s, k, payload[k])
                _save(state.db, k, payload[k])
        if "active_langs" in payload:
            langs = tuple(l for l in payload["active_langs"] if l in LANGS)
            if "fr" not in langs:
                raise HTTPException(422, "le français ne peut pas être désactivé (langue de repli)")
            s.active_langs = langs
            _save(state.db, "active_langs", ",".join(langs))
        return settings_get()

    return r


def _save(db, key, value):
    db.execute("DELETE FROM chatbot_agent_settings WHERE cle = %s", (key,))
    db.execute(f"INSERT INTO chatbot_agent_settings (cle, valeur, updated_at) VALUES (%s,%s,{db.now()})", (key, value))


def load_saved_settings(db) -> None:
    """Au démarrage : réapplique les réglages enregistrés par l'administrateur."""
    s = get_settings()
    try:
        rows = db.query("SELECT cle, valeur FROM chatbot_agent_settings")
    except Exception:
        return
    for r in rows:
        if r["cle"] == "active_langs":
            s.active_langs = tuple(r["valeur"].split(","))
        elif r["cle"] in ALLOWED_SETTINGS and r["valeur"] in ALLOWED_SETTINGS[r["cle"]]:
            setattr(s, r["cle"], r["valeur"])
