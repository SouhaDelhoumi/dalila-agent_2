"""Représentation vectorielle pour la recherche par le sens (BF17).

Deux moteurs interchangeables (config EMBEDDING_BACKEND, BNF10) :
 - `tfidf`  (défaut) : TF-IDF écrit en Python pur, appliqué sur du texte « conceptualisé ».
              Idée clé : avant de vectoriser, chaque expression reconnue par l'ontologie est
              remplacée par son identifiant de concept (« terrain », « plot », « أرض »,
              « 9at3a » → c_lot). Une question en tunisien et une fiche en français partagent
              alors les mêmes « mots » : c'est la similarité sémantique, sans modèle à héberger.
 - `st`     : sentence-transformers multilingue (embeddings denses) ; à activer si le serveur
              le permet. Licence Apache-2.0 pour paraphrase-multilingual-MiniLM-L12-v2.
"""
from __future__ import annotations

import math
from collections import Counter

from ..langue.normalize import tokens

# mots vides très fréquents (fr/en/ar) : ils n'apportent pas de sens
_STOP = set("le la les de des du un une et ou a au aux en dans pour par sur avec que qui est sont ce "
            "cette the of and to in for on with is are an في من على الي عن او ان هو هي".split())


def conceptualize(text: str, ontology) -> list[str]:
    """Texte → liste de jetons où les concepts reconnus remplacent leurs mots."""
    toks = tokens(text)
    out: list[str] = []
    spans = {}
    for m in ontology.match(text, fuzzy=True):
        spans[m.debut] = m
    i = 0
    while i < len(toks):
        if i in spans:
            m = spans[i]
            out.append("c_" + m.concept)
            i = m.fin
        else:
            if toks[i] not in _STOP and len(toks[i]) > 1:
                out.append(toks[i])
            i += 1
    return out


class TfidfEmbedder:
    def __init__(self):
        self.idf: dict[str, float] = {}

    @staticmethod
    def _terms(toks: list[str]) -> Counter:
        c = Counter(toks)
        c.update(" ".join(p) for p in zip(toks, toks[1:]))       # bigrammes
        return c

    def fit(self, docs: list[list[str]]) -> None:
        df: Counter = Counter()
        for d in docs:
            df.update(set(self._terms(d)))
        n = len(docs)
        self.idf = {t: math.log((1 + n) / (1 + f)) + 1.0 for t, f in df.items()}

    def transform(self, toks: list[str]) -> dict[str, float]:
        tf = self._terms(toks)
        vec = {t: (1 + math.log(c)) * self.idf[t] for t, c in tf.items() if t in self.idf}
        # les concepts pèsent plus que les mots simples : c'est eux qui portent le sens
        for t in vec:
            if t.startswith("c_"):
                vec[t] *= 1.6
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}


class STEmbedder:                                                  # pragma: no cover (optionnel)
    def __init__(self, model="paraphrase-multilingual-MiniLM-L12-v2"):
        from sentence_transformers import SentenceTransformer       # import tardif
        self.model = SentenceTransformer(model)

    def encode(self, texts: list[str]):
        return self.model.encode(texts, normalize_embeddings=True).tolist()


def cosine(a, b) -> float:
    if isinstance(a, dict):
        if len(a) > len(b):
            a, b = b, a
        return sum(v * b.get(t, 0.0) for t, v in a.items())
    return float(sum(x * y for x, y in zip(a, b)))
