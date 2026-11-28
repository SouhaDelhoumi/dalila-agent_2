"""Index sémantique des connaissances, sources et fiches de services (BF17)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..config import get_settings
from .embed import STEmbedder, TfidfEmbedder, conceptualize, cosine


@dataclass
class Hit:
    id: str
    kind: str            # 'connaissance' | 'source'
    score: float
    texte: str
    meta: dict


def chunk(text: str, size: int = 700) -> list[str]:
    """Découpe un texte long en morceaux par phrases (les extraits de sources sont longs)."""
    sents = re.split(r"(?<=[.!?؟])\s+|\n+", text or "")
    out, cur = [], ""
    for s in sents:
        if len(cur) + len(s) > size and cur:
            out.append(cur.strip()); cur = ""
        cur += s + " "
    if cur.strip():
        out.append(cur.strip())
    return out


class SemanticIndex:
    def __init__(self, ontology, db=None):
        self.onto, self.db = ontology, db
        self.items: list[dict] = []
        self.vecs: list = []
        self.backend = get_settings().embedding_backend
        self.emb = None

    # ------------------------------------------------------------ construction
    def load_from_db(self) -> "SemanticIndex":
        items = []
        for r in self.db.query("SELECT id, question, reponse, mots_cles, lang, reponse_directe FROM chatbot_connaissances "
                               "WHERE actif = 1"):
            items.append({"id": f"k{r['id']}", "kind": "connaissance", "texte": r["reponse"],
                          "cle": f"{r['question']} {r['mots_cles'] or ''}",
                          "meta": {"kid": r["id"], "question": r["question"], "lang": r["lang"],
                                   "directe": bool(r["reponse_directe"])}})
        for r in self.db.query("SELECT id, source, url, titre, contenu FROM chatbot_sources"):
            for n, c in enumerate(chunk(r["contenu"] or "")):
                items.append({"id": f"s{r['id']}.{n}", "kind": "source", "texte": c,
                              "cle": f"{r['titre'] or ''} {c}", "meta": {"source": r["source"], "url": r["url"],
                                                                           "titre": r["titre"]}})
        return self.build(items)

    def build(self, items: list[dict]) -> "SemanticIndex":
        self.items = items
        docs = [conceptualize(i["cle"], self.onto) for i in items]
        if self.backend == "st":
            try:
                self.emb = STEmbedder()
                self.vecs = self.emb.encode([i["cle"] for i in items])
                return self
            except Exception:                  # BNF4 : une panne de modèle ne bloque rien
                self.backend = "tfidf"
        self.emb = TfidfEmbedder()
        self.emb.fit(docs)
        self.vecs = [self.emb.transform(d) for d in docs]
        return self

    # ------------------------------------------------------------ recherche
    def search(self, query: str, k: int = 3, kind: str | None = None, min_score: float | None = None) -> list[Hit]:
        if not self.items:
            return []
        thr = get_settings().semantic_threshold if min_score is None else min_score
        if self.backend == "st" and hasattr(self.emb, "encode"):
            qv = self.emb.encode([query])[0]
        else:
            qv = self.emb.transform(conceptualize(query, self.onto))
        scored = []
        for it, v in zip(self.items, self.vecs):
            if kind and it["kind"] != kind:
                continue
            s = cosine(qv, v)
            if s >= thr:
                scored.append(Hit(it["id"], it["kind"], s, it["texte"], it["meta"]))
        return sorted(scored, key=lambda h: -h.score)[:k]
