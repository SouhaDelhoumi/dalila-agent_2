"""Détection de la langue parmi les 8 (BF1) : tn, fr, en, ar, dz, ly, de, tr.

Approche : lexique de marqueurs pondérés (rapide, explicable, sans modèle à héberger).
Les marqueurs « forts » sont propres à un dialecte ; les « faibles » sont partagés.
Limites assumées : un message très court (« terrain ») ou composé uniquement de mots
communs au Maghreb reste ambigu → `confidence` est basse et l'appelant peut retomber
sur la langue de l'interface. Les listes sont faites pour être enrichies par
l'apprentissage (voir apprentissage/) et relues par des locuteurs natifs.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .arabizi import is_arabizi_token
from .normalize import has_arabic, normalize_text, tokens

# --- marqueurs arabes (écrits naturellement, normalisés à l'import) -----------------
_AR = {
    "tn": {3: ["برشا", "شنية", "شنوة", "علاش", "نحب", "نحبو", "كيفاش", "فما", "ياسر", "موش",
               "متاع", "هكا", "وقتاش", "قداش", "نجم", "توا", "باش", "نحوس", "عسلامة", "بربي"],
           1: ["باهي", "عندي", "تو"]},
    "dz": {3: ["واش", "راني", "راه", "بغيت", "كاين", "كاينة", "علاه", "شحال", "دبا", "بزاف",
               "خويا", "ديالي", "مليح", "نتاع"],
           1: ["وين", "كيفاش"]},
    "ly": {3: ["نبي", "نبو", "ايش", "اشن", "توه", "شن", "زي", "مره", "هاذي", "نبغي", "قاعد"],
           1: ["باهي", "شنو"]},
    "ar": {3: ["اريد", "ارغب", "هل", "ماذا", "لدي", "التي", "الذي", "يرجي", "ما هي", "كيف يمكن",
               "من فضلك", "يمكنني", "الرجاء", "ما هو", "اين"],
           1: ["في", "من", "الي", "عن", "هي", "هو"]},
}
# --- marqueurs latins : arabizi par dialecte ----------------------------------------
_LATN_DIALECT = {
    "tn": {3: ["n7eb", "nheb", "nhib", "n7ib", "barcha", "brcha", "chnowa", "chneya", "chnoua",
               "fama", "famma", "tawa", "kifech", "9addech", "9adech", "w9teh", "3lech", "aalech",
               "bech", "mta3", "mouch", "yesser", "nlawej", "nest7a9"],
           1: ["behi", "taw", "3andi", "3andek", "3andna", "houni"]},
    "dz": {3: ["wesh", "wach", "rani", "bghit", "bghina", "kayen", "kayna", "chhal", "bzaf",
               "khoya", "mliha", "dork", "hna"],
           1: ["3lach", "kifach"]},
    "ly": {3: ["nabi", "nabbi", "nbi", "shn", "shnu", "mazal", "ish", "twa"],
           1: ["behi", "zay"]},
}
# --- stop-words / marqueurs des langues européennes (normalisés : sans accents) -----
_EU = {
    "fr": "le la les de des du un une je veux voudrais pour dans avec quelle quelles quel quels est "
          "sont et ou pres terrain zone prix combien comment bonjour merci mon ma mes ce cette qui "
          "que quoi ou oui non pas plus moins cherche besoin projet lot disponible disponibles "
          "puis peut peux avez vous nous il elle sur au aux en par".split(),
    "en": "the a an i want need plot land price where how which what near in for with and is are "
          "can hello thanks please my me you your do does have has to of on at from looking "
          "available cheapest need".split(),
    "de": "ich mochte ein eine grundstuck und fur wo wie was preis gibt es ist nicht mit bei "
          "brauche suche hallo danke der die das den dem einen gewerbegebiet kann haben "
          "welche zu im".split(),
    "tr": "ben bir istiyorum arsa fiyat nerede nasil icin ve ile var mi mu merhaba tesekkurler "
          "sanayi bolge lazim arsalar hangi bana nedir kac metrekare yakin".split(),
}
_AR_N = {l: {w: {normalize_text(x): w_ for w_, xs in grp.items() for x in xs}
             for w in ["m"]}["m"] for l, grp in _AR.items()}
_LATN_N = {l: {x: w for w, xs in grp.items() for x in xs} for l, grp in _LATN_DIALECT.items()}
_EU_N = {l: set(ws) for l, ws in _EU.items()}
_TIE_ORDER = ["tn", "dz", "ly"]       # le tunisien est la langue prioritaire du projet


@dataclass
class LangResult:
    lang: str
    script: str                       # 'arabic' | 'latin' | 'arabizi'
    confidence: float
    mixed: bool = False               # dialecte mêlé de français
    scores: dict = field(default_factory=dict)


def detect(text: str, hint: str | None = None) -> LangResult:
    norm = normalize_text(text)
    toks = norm.split()
    letters = [c for c in text if c.isalpha()]
    ar_letters = [c for c in letters if has_arabic(c)]
    arabic_script = bool(letters) and len(ar_letters) / len(letters) >= 0.4

    if arabic_script:
        sc = {l: float(sum(w for t in toks for w in [m.get(t, 0)])) for l, m in _AR_N.items()}
        # expressions de deux mots (« ما هي »)
        for l, m in _AR_N.items():
            for k, w in m.items():
                if " " in k and k in norm:
                    sc[l] += w
        dialect_best = max(_TIE_ORDER, key=lambda l: (sc[l], -_TIE_ORDER.index(l)))
        if sc[dialect_best] == 0 or sc["ar"] > sc[dialect_best] * 1.5:
            lang = "ar"
        else:
            lang = dialect_best
        top = max(sc.values()) if sc else 0
        conf = min(1.0, 0.35 + 0.2 * top) if top else 0.4
        latin_toks = [t for t in toks if not has_arabic(t) and t.isalpha()]
        return LangResult(lang, "arabic", conf, mixed=bool(latin_toks), scores=sc)

    # ---- écriture latine ----
    sc = {l: 0.0 for l in ["fr", "en", "de", "tr", "tn", "dz", "ly"]}
    arabizi_hits = 0
    for t in toks:
        hit = False
        for l, m in _LATN_N.items():
            if t in m:
                sc[l] += m[t]; hit = True
        if not hit and is_arabizi_token(t):
            for l in _TIE_ORDER:          # arabizi générique : maghrébin, départagé par priorité
                sc[l] += 1.0
            hit = True
        arabizi_hits += hit
        for l, words in _EU_N.items():
            if t in words:
                sc[l] += 1.0
    low = text.lower()
    if any(c in low for c in "ğışİ"):
        sc["tr"] += 3
    if any(c in low for c in "äöüß"):
        sc["de"] += 2
    if any(c in low for c in "éèêàùâîôû"):
        sc["fr"] += 1.5
    dialect_total = max(sc["tn"], sc["dz"], sc["ly"])
    euro_best = max(("fr", "en", "de", "tr"), key=lambda l: sc[l])
    if arabizi_hits and dialect_total >= sc[euro_best]:
        best = max(_TIE_ORDER, key=lambda l: (sc[l], -_TIE_ORDER.index(l)))
        mixed = sc["fr"] > 0 or sc["en"] > 0
        return LangResult(best, "arabizi", min(1.0, 0.3 + 0.2 * dialect_total), mixed, sc)
    best_score = sc[euro_best]
    if best_score == 0:                   # rien de reconnu : on se rabat sur l'indice d'interface
        lang = hint if hint in {"fr", "en", "de", "tr"} else "fr"
        return LangResult(lang, "latin", 0.1, False, sc)
    second = sorted((sc[l] for l in ("fr", "en", "de", "tr")), reverse=True)[1]
    conf = min(1.0, 0.4 + 0.15 * (best_score - second) + 0.05 * best_score)
    return LangResult(euro_best, "latin", conf, False, sc)


def reply_script(res: LangResult) -> str:
    """Écriture de la réponse (BF3) : arabizi → arabizi ; arabe → arabe ; latin → latin."""
    return {"arabizi": "latn", "arabic": "arab", "latin": "latn"}[res.script]
