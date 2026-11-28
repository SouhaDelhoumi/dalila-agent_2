"""Service HTTP de Dalila (FastAPI) : lancé par `uvicorn dalila.main:app --port 8010`.

Il est appelé UNIQUEMENT par Laravel (jeton partagé X-Service-Token) : le navigateur ne parle
jamais directement à ce service, donc aucune clé n'est exposée côté client (BNF9).
"""
from __future__ import annotations

import hmac
import os
from types import SimpleNamespace

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .admin.api import build_router, load_saved_settings
from .agent.orchestrator import Agent
from .config import LANGS, get_settings
from .langue import rewrite
from .langue.detect import detect
from .semantique.ontology import Ontology
from .semantique.search import SemanticIndex
from .traitement.db import Database
from .voix.base import VoiceUnavailable, prepare_for_tts
from .voix.stt import get_stt
from .voix.tts import get_tts

s = get_settings()
db = Database(s.db_url)
load_saved_settings(db)
onto = Ontology(db)
agent = Agent(db, onto, SemanticIndex(onto, db).load_from_db())
state = SimpleNamespace(db=db, onto=onto, agent=agent)

app = FastAPI(title="Dalila – agent IA de l'AFI", version="1.0")


def service_auth(x_service_token: str = Header(default="")):
    tok = get_settings().service_token
    if not tok or not hmac.compare_digest(tok, x_service_token):
        raise HTTPException(401, "jeton de service invalide")


class ChatIn(BaseModel):
    message: str = Field(..., max_length=500)                     # F01 : 500 caractères max
    history: list[dict] = Field(default_factory=list, max_length=20)
    lang: str | None = None
    session_id: str | None = Field(default=None, max_length=64)
    promoteur_id: int | None = None
    contexte: dict = Field(default_factory=dict)                  # F03 : page, zone, lot, favoris


class FeedbackIn(BaseModel):
    log_id: int
    utile: bool
    commentaire: str | None = Field(default=None, max_length=500)


class TextIn(BaseModel):
    text: str = Field(..., max_length=4000)
    lang: str = "fr"
    script: str = "latn"


@app.get("/health")
def health():
    return {"ok": True, "llm": s.llm_provider, "stt": s.stt_provider, "tts": s.tts_provider,
            "ontologie": {"version": onto.version, "concepts": len(onto.concepts)}}


@app.post("/chat", dependencies=[Depends(service_auth)])
def chat(body: ChatIn):
    return agent.handle(body.model_dump())


@app.post("/normalize", dependencies=[Depends(service_auth)])
def normalize(body: ChatIn):
    """Pour les modules Laravel existants : langue détectée + message pivot en français."""
    d = detect(body.message, body.lang)
    return {"lang": d.lang, "script": d.script, "confidence": d.confidence,
            "pivot_fr": onto.pivot_fr(body.message), "concepts": onto.concepts_of(body.message)}


@app.post("/rewrite", dependencies=[Depends(service_auth)])
def rewrite_ep(body: TextIn):
    """Réponse française des modules existants → langue/écriture du visiteur, chiffres protégés."""
    txt, ok = rewrite.to_language(body.text, body.lang, body.script)
    return {"text": txt, "translated": ok}


@app.post("/feedback", dependencies=[Depends(service_auth)])
def feedback(body: FeedbackIn):
    agent.feedback(body.log_id, body.utile, body.commentaire)
    return {"ok": True}


@app.post("/stt", dependencies=[Depends(service_auth)])
async def stt(audio: UploadFile = File(...), lang: str = Form("fr")):
    if lang not in LANGS:
        raise HTTPException(422, "langue inconnue")
    data = await audio.read()
    if len(data) > 2_000_000:
        raise HTTPException(413, "audio trop long")
    try:
        tr = get_stt().transcribe(data, audio.content_type or "audio/wav", lang)
        return {"text": tr.text}
    except VoiceUnavailable as e:                                  # BNF4 : le navigateur prend le relais
        return JSONResponse({"fallback": "browser", "detail": str(e)}, status_code=503)


@app.post("/tts", dependencies=[Depends(service_auth)])
def tts(body: TextIn):
    if body.lang not in LANGS:
        raise HTTPException(422, "langue inconnue")
    speak = prepare_for_tts(body.text, body.lang, body.script)
    try:
        audio, mime = get_tts().synthesize(speak, body.lang)
        return Response(audio, media_type=mime, headers={"X-Voice-Lang": LANGS[body.lang]["voice"]})
    except VoiceUnavailable as e:
        return JSONResponse({"fallback": "browser", "text": speak, "voice": LANGS[body.lang]["voice"],
                             "detail": str(e)}, status_code=503)


app.include_router(build_router(state))
