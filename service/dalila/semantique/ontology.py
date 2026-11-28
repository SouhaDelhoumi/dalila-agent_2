"""Ontologie AFI : concepts, synonymes multilingues, relations (BF16, BF17, BF20, BNF19).

Source de vérité = graphe OWL/RDF (export Turtle). En mémoire, on garde en plus un index
« libellé normalisé → concept » pour comprendre une phrase en quelques millisecondes.

Trois sources alimentent l'ontologie vivante :
  1. la graine (seed.py) ;
  2. les lieux lus en base (24 gouvernorats + zones visibles) – c'est le lien avec les
     données de l'AFI : prix, statuts et disponibilités restent dans la base, le graphe
     ne garde que `afi:zoneId` ;
  3. les ajouts appris et publiés (table chatbot_onto_additions), versionnés et annulables.

rdflib est utilisé pour SPARQL et la cohérence ; s'il est absent, la compréhension de
phrases fonctionne quand même (mode dégradé signalé par `has_rdflib`).
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from ..config import GOUVERNORATS, get_settings
from ..langue.arabizi import is_arabizi_token, to_arabic
from ..langue.normalize import has_arabic, normalize_text, tokens
from . import seed as S

NS = "https://afi.e-industrie.gov.tn/ontologie#"
try:                                    # dépendance optionnelle
    import rdflib                       # type: ignore
    has_rdflib = True
except Exception:                       # pragma: no cover
    rdflib = None
    has_rdflib = False


@dataclass
class Concept:
    id: str
    famille: str
    labels: dict[str, list[str]] = field(default_factory=dict)   # clé de langue → libellés
    relations: dict[str, list[str]] = field(default_factory=dict)
    dbref: str | None = None
    origine: str = "seed"               # seed | base | appris
    extra: dict = field(default_factory=dict)                    # ex. zoneId


@dataclass
class Match:
    concept: str
    famille: str
    texte: str
    debut: int
    fin: int
    fuzzy: bool = False


def _prefixes(tok: str):
    """Variantes d'un mot arabe sans article/préposition collés (« بالميناء » → « ميناء »)."""
    yield tok
    if not has_arabic(tok):
        return
    for p in ("وبال", "وال", "بال", "لل", "فال", "كال", "ال", "و", "ب", "ل", "ف"):
        if tok.startswith(p) and len(tok) - len(p) >= 2:
            yield tok[len(p):]


class Ontology:
    def __init__(self, db=None):
        self.db = db
        self.version = 1
        self.concepts: dict[str, Concept] = {}
        self.index: dict[str, list[str]] = {}
        self._ttl_cache: tuple[int, str] | None = None
        self._graph = None
        self.rejected_ids: set = set()
        self._load_seed()
        if db is not None:
            self._load_places()
            self._load_additions()
        self._reindex()

    # ------------------------------------------------------------------ chargement
    def _load_seed(self) -> None:
        for c in S.CONCEPTS:
            self.concepts[c["id"]] = Concept(c["id"], c["famille"], {k: list(v) for k, v in c["labels"].items()},
                                             {k: list(v) for k, v in c["relations"].items()}, c["dbref"])

    def _load_places(self) -> None:
        for gid, nom in GOUVERNORATS.items():
            ar, latn = S.GOUV_LABELS.get(gid, ([], []))
            self.concepts[f"gov_{gid}"] = Concept(
                f"gov_{gid}", "Lieu", {"fr": [nom], "ar": ar, "tn": ar, "tn_latn": latn},
                dbref=f"zones.gouv_id={gid}", origine="base", extra={"gouvId": gid, "type": "gouvernorat"})
        try:
            rows = self.db.query("SELECT code_zone, zone_libelle_francais AS fr, zone_libelle_arabe AS ar, gouv_id "
                                 f"FROM zones WHERE {get_settings().zone_visible_sql}")
        except Exception:               # base absente en test unitaire : on continue sans les zones
            rows = []
        for r in rows:
            labels = {}
            if r["fr"]:
                labels["fr"] = [r["fr"].strip()]
            if r["ar"]:
                labels["ar"] = [r["ar"].strip()]
            self.concepts[f"zone_{r['code_zone']}"] = Concept(
                f"zone_{r['code_zone']}", "Lieu", labels, {"inGouvernorat": [f"gov_{r['gouv_id']}"]},
                dbref=f"zones.code_zone={r['code_zone']}", origine="base",
                extra={"zoneId": r["code_zone"], "gouvId": r["gouv_id"], "type": "zone"})

    def _load_additions(self) -> None:
        try:
            rows = self.db.query("SELECT id, kind, concept_id, label, lang, famille FROM chatbot_onto_additions "
                                 "WHERE status = 'publie' ORDER BY id")
        except Exception:               # table pas encore migrée
            return
        for r in rows:
            self.apply_addition(r["kind"], r["concept_id"], r["label"], r["lang"] or "tn_latn", r["famille"],
                                addition_id=r["id"])

    def apply_addition(self, kind: str, concept_id: str, label: str, lang: str = "tn_latn",
                       famille: str | None = None, addition_id=None) -> bool:
        """Ajoute un synonyme ('synonyme') ou un nouveau concept ('concept') ; renvoie False si inconnu."""
        if kind == "concept" and concept_id not in self.concepts:
            self.concepts[concept_id] = Concept(concept_id, famille or "Projet", {lang: [label]}, origine="appris")
        elif concept_id in self.concepts:
            labs = self.concepts[concept_id].labels.setdefault(lang, [])
            if label not in labs:
                labs.append(label)
            self.concepts[concept_id].extra.setdefault("appris", []).append(addition_id)
        else:
            return False
        return True

    def retirer_addition(self, concept_id: str, label: str, lang: str) -> None:
        c = self.concepts.get(concept_id)
        if c and label in c.labels.get(lang, []):
            c.labels[lang].remove(label)
            if c.origine == "appris" and not any(c.labels.values()):
                del self.concepts[concept_id]

    def reload(self) -> None:
        """Recharge depuis zéro (après annulation d'un ajout) et incrémente la version."""
        v = self.version + 1
        self.__init__(self.db)
        self.version = v

    # ------------------------------------------------------------------ index
    def _reindex(self) -> None:
        self.index.clear()
        for c in self.concepts.values():
            for labs in c.labels.values():
                for lab in labs:
                    n = normalize_text(lab)
                    if n and c.id not in self.index.setdefault(n, []):
                        self.index[n].append(c.id)
                    if lab and not has_arabic(lab) and is_arabizi_token(n):   # forme arabe de l'arabizi
                        a = normalize_text(to_arabic(n))
                        if a:
                            self.index.setdefault(a, [])
                            if c.id not in self.index[a]:
                                self.index[a].append(c.id)
        self._single = [k for k in self.index if " " not in k and len(k) >= 5]

    def _pick(self, cands: list[str]) -> str:
        """Si un libellé désigne plusieurs concepts : la famille la plus spécifique gagne."""
        order = {f: i for i, f in enumerate(["ServiceAFI", "Lieu", "Secteur", "Commodite", "Organisme",
                                             "Incitation", "Demarche", "Projet", "Lot", S.FAMILLE_TECH])}
        return sorted(cands, key=lambda c: (order.get(self.concepts[c].famille, 99), c))[0]

    # ------------------------------------------------------------------ compréhension
    def match(self, text: str, fuzzy: bool = True) -> list[Match]:
        """Reconnaît les concepts d'une phrase : plus longue expression d'abord, sans chevauchement."""
        toks = tokens(text)
        used = [False] * len(toks)
        out: list[Match] = []
        for size in range(4, 0, -1):
            for i in range(0, len(toks) - size + 1):
                if any(used[i:i + size]):
                    continue
                span = toks[i:i + size]
                hit = None
                for variant in self._variants(span):
                    if variant in self.index:
                        hit = variant
                        break
                if hit:
                    cid = self._pick(self.index[hit])
                    out.append(Match(cid, self.concepts[cid].famille, " ".join(span), i, i + size))
                    for k in range(i, i + size):
                        used[k] = True
        if fuzzy:                                       # fautes de frappe sur les mots restants
            for i, t in enumerate(toks):
                if used[i] or len(t) < 6 or t.isdigit():
                    continue
                m = difflib.get_close_matches(t, self._single, n=1, cutoff=0.86)
                if m:
                    cid = self._pick(self.index[m[0]])
                    out.append(Match(cid, self.concepts[cid].famille, t, i, i + 1, fuzzy=True))
        return sorted(out, key=lambda m: m.debut)

    def _variants(self, span: list[str]):
        yield " ".join(span)
        if len(span) == 1:
            t = span[0]
            for v in _prefixes(t):
                yield v
            if is_arabizi_token(t):
                yield normalize_text(to_arabic(t))
            if t.endswith("s") and len(t) > 3:
                yield t[:-1]

    def concepts_of(self, text: str, famille: str | None = None) -> list[str]:
        ids = []
        for m in self.match(text):
            if famille is None or m.famille == famille:
                if m.concept not in ids:
                    ids.append(m.concept)
        return ids

    def pivot_fr(self, text: str) -> str:
        """Message ramené à un français simple (pivot) : chaque concept reconnu est remplacé par son
        libellé français. Permet aux modules Laravel existants (conçus en français) de comprendre
        une demande en tunisien ou en arabizi sans être réécrits (BF4)."""
        toks = tokens(text)
        spans = {m.debut: m for m in self.match(text)}
        out, i = [], 0
        while i < len(toks):
            if i in spans:
                m = spans[i]
                out.append(self.label(m.concept, "fr").lower() if self.concepts[m.concept].famille != "Dialogue"
                           else {"i_chercher": "je veux", "i_pres": "près de", "i_moins_cher": "le moins cher"}.get(m.concept, ""))
                i = m.fin
            else:
                out.append(toks[i]); i += 1
        return " ".join(x for x in out if x)

    # ------------------------------------------------------------------ raisonnement (BF20)
    def related(self, concept_id: str, rel: str) -> list[str]:
        c = self.concepts.get(concept_id)
        return list(c.relations.get(rel, [])) if c else []

    def advise(self, secteur_id: str) -> dict:
        """Parcours du graphe : secteur → organismes + commodités utiles, avec l'explication du lien.
        Exemple : pêche → APIA (regulatedBy) + port (needsCommodity)."""
        c = self.concepts.get(secteur_id)
        if not c:
            return {}
        orgs = self.related(secteur_id, "regulatedBy")
        coms = self.related(secteur_id, "needsCommodity")
        return {"secteur": secteur_id, "organismes": orgs, "commodites": coms,
                "explication": [f"{secteur_id} --regulatedBy--> {o}" for o in orgs]
                               + [f"{secteur_id} --needsCommodity--> {k}" for k in coms]}

    def label(self, concept_id: str, lang_key: str = "fr") -> str:
        c = self.concepts.get(concept_id)
        if not c:
            return concept_id
        for k in (lang_key, "fr", "en", "ar"):
            if c.labels.get(k):
                return c.labels[k][0]
        return concept_id

    # ------------------------------------------------------------------ cohérence (BF19, BNF19)
    def check_consistency(self) -> list[str]:
        """Problèmes bloquants. Vide = cohérent. Règles :
        - un même libellé ne doit pas désigner deux concepts de familles différentes
          (hors famille technique « Dialogue ») ;
        - une relation doit pointer vers un concept existant du bon type ;
        - les 9 familles du cahier des charges doivent toutes être représentées."""
        pb = []
        for lab, ids in self.index.items():
            fams = {self.concepts[i].famille for i in ids if self.concepts[i].famille != S.FAMILLE_TECH}
            if len(fams) > 1 and lab not in ("zone", "ins"):
                pb.append(f"libellé ambigu « {lab} » : {sorted(ids)}")
        want = {"regulatedBy": "Organisme", "needsCommodity": "Commodite", "suggestsService": "ServiceAFI",
                "inGouvernorat": "Lieu", "incentive": "Incitation"}
        for c in self.concepts.values():
            for rel, targets in c.relations.items():
                if rel == "fiches":          # numéros de fiches de la base de connaissances, pas des concepts
                    continue
                for t in targets:
                    if t not in self.concepts:
                        pb.append(f"{c.id} --{rel}--> {t} : cible inconnue")
                    elif rel in want and self.concepts[t].famille != want[rel]:
                        pb.append(f"{c.id} --{rel}--> {t} : type {self.concepts[t].famille}, attendu {want[rel]}")
        present = {c.famille for c in self.concepts.values()}
        pb += [f"famille absente : {f}" for f in S.FAMILLES if f not in present]
        return pb

    # ------------------------------------------------------------------ export OWL/RDF
    @staticmethod
    def _lit(s: str) -> str:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'

    def to_turtle(self) -> str:
        """Export Turtle (BNF19) : OWL 2 pour le schéma, SKOS pour les libellés balisés par langue."""
        L = [f"@prefix afi: <{NS}> .",
             "@prefix owl: <http://www.w3.org/2002/07/owl#> .",
             "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .",
             "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
             "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .",
             "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .", "",
             f"<{NS[:-1]}> a owl:Ontology ; owl:versionInfo {self._lit(str(self.version))} ;",
             '  rdfs:label "Ontologie de l\'Agence Foncière Industrielle"@fr .', ""]
        for f in S.FAMILLES + [S.FAMILLE_TECH]:
            L.append(f'afi:{f} a owl:Class ; rdfs:label {self._lit(f)}@fr .')
        members = " ".join(f"afi:{f}" for f in S.FAMILLES)
        L += ["[] a owl:AllDisjointClasses ; owl:members ( " + members + " ) .", ""]
        props = [("regulatedBy", "Secteur", "Organisme"), ("needsCommodity", "Secteur", "Commodite"),
                 ("suggestsService", "Demarche", "ServiceAFI"), ("inGouvernorat", "Lieu", "Lieu"),
                 ("incentive", "Incitation", "Incitation")]
        for p, d, r in props:
            L.append(f"afi:{p} a owl:ObjectProperty ; rdfs:domain afi:{d} ; rdfs:range afi:{r} .")
        L += ["afi:zoneId a owl:DatatypeProperty ; rdfs:range xsd:integer .",
              "afi:gouvId a owl:DatatypeProperty ; rdfs:range xsd:integer .",
              "afi:dbRef a owl:DatatypeProperty ; rdfs:comment \"Lien vers la donnée AFI (prix/statuts restent en base)\"@fr .",
              "afi:fiche a owl:DatatypeProperty ; rdfs:range xsd:integer .",
              "afi:provenance a owl:DatatypeProperty .", ""]
        for c in self.concepts.values():
            lines = [f"afi:{c.id} a afi:{c.famille}"]
            pref_done = False
            for key, labs in c.labels.items():
                tag = S.LANG_TAGS.get(key, key)
                for lab in labs:
                    pred = "skos:prefLabel" if (key == "fr" and not pref_done) else "skos:altLabel"
                    pref_done = pref_done or pred == "skos:prefLabel"
                    lines.append(f"  {pred} {self._lit(lab)}@{tag}")
            for rel, targets in c.relations.items():
                if rel == "fiches":
                    lines += [f"  afi:fiche {t}" for t in targets]
                else:
                    lines += [f"  afi:{rel} afi:{t}" for t in targets]
            if "zoneId" in c.extra:
                lines.append(f"  afi:zoneId {int(c.extra['zoneId'])}")
            if "gouvId" in c.extra:
                lines.append(f"  afi:gouvId {int(c.extra['gouvId'])}")
            if c.dbref:
                lines.append(f"  afi:dbRef {self._lit(c.dbref)}")
            lines.append(f"  afi:provenance {self._lit(c.origine)}")
            L.append(" ;\n".join(lines) + " .")
        return "\n".join(L) + "\n"

    # ------------------------------------------------------------------ SPARQL
    def graph(self):
        if not has_rdflib:
            raise RuntimeError("rdflib n'est pas installé : pip install rdflib")
        if self._graph is None or self._graph[0] != self.version:
            g = rdflib.Graph()
            g.parse(data=self.to_turtle(), format="turtle")
            self._graph = (self.version, g)
        return self._graph[1]

    def sparql(self, query: str):
        prefix = f"PREFIX afi: <{NS}> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
        return [tuple(str(x) for x in row) for row in self.graph().query(prefix + query)]

    def reason(self) -> list[str]:
        """Raisonneur OWL 2 RL (owlrl) : renvoie les incohérences détectées (vide = OK)."""
        if not has_rdflib:
            return ["rdflib absent : raisonneur non exécuté"]
        try:
            import owlrl                                   # type: ignore
        except Exception:
            return ["owlrl absent : raisonneur non exécuté"]
        g = rdflib.Graph()
        g.parse(data=self.to_turtle(), format="turtle")
        owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(g)
        bad = g.query("ASK { ?x a <http://www.w3.org/2002/07/owl#Nothing> }")
        return ["individu de type owl:Nothing (incohérence)"] if bool(bad.askAnswer) else []
