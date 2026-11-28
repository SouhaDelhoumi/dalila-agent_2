"""Agent Dalila : orchestre les modules (Figure 5 du cahier des charges).

Pipeline d'une question :
  1 langue → 2 compréhension (ontologie) → 3 décision (outil) → 4 faits en base
  → 5 rédaction par gabarits (+ traduction contrôlée du contenu) → 6 réponse + balises.

Le « raisonnement à outils » (BF10) est volontairement DÉTERMINISTE : un plan est construit
à partir des critères extraits (lieu, surface, proximité, prix) puis exécuté outil par outil.
Avantages : reproductible, testable, aucune invention possible. Le moteur d'IA n'intervient
que pour traduire des contenus et reste soumis à guard.py.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from ..communication import tags
from ..config import LANGS, get_settings
from ..langue import rewrite
from ..langue.detect import LangResult, detect
from ..langue.normalize import normalize_text
from ..langue.templates import (COMMODITE_NOMS, ORGANISMES, SECTEURS, SERVICES, VARIANTS, fmt_num, gouv_name, pick,
                                t)
from ..semantique.ontology import Ontology
from ..semantique.search import SemanticIndex
from ..traitement import lots as L
from ..traitement import proximite as P
from ..traitement import services as SV
from . import guard
from .extract import Query, extract


@dataclass
class Answer:
    text: str
    source: str                      # origine : zone | proximite | service | connaissance | source | conseil | inconnu
    action: dict | None = None
    understood: bool = True
    choices: list[str] = field(default_factory=list)


class Agent:
    def __init__(self, db, ontology: Ontology | None = None, index: SemanticIndex | None = None):
        self.db = db
        self.onto = ontology or Ontology(db)
        self.index = index or SemanticIndex(self.onto, db).load_from_db()
        self.s = get_settings()

    # ============================================================== point d'entrée (POST /chat)
    def handle(self, req: dict) -> dict:
        t0 = time.time()
        msg = (req.get("message") or "").strip()[: self.s.max_message_chars]
        history = (req.get("history") or [])[-self.s.max_history:]
        ctx = req.get("contexte") or {}
        det = detect(msg, req.get("lang"))
        lang, script = self._language(det, req.get("lang"))
        flags = {"injection": guard.looks_like_injection(msg)}   # le message reste une donnée : jamais exécuté

        try:
            ans = self._route(msg, history, ctx, lang, script)
        except Exception:                                         # BNF4 : jamais de message d'erreur brut
            ans = Answer(t("no_result", lang, script) + "\n" + self._contact(lang, script), "erreur", understood=False)
        text = ans.text
        for c in ans.choices:
            text += "\n" + tags.choix(c)
        log_id = self._log(req, msg, text, lang, script, ans, det, flags)
        return {"message": text, "log_id": log_id, "source": ans.source, "action": ans.action,
                "lang": lang, "script": script, "rtl": LANGS[lang]["rtl"], "voice": LANGS[lang]["voice"],
                "choices": ans.choices, "ms": int((time.time() - t0) * 1000)}

    # ============================================================== langue
    def _language(self, det: LangResult, hint: str | None) -> tuple[str, str]:
        lang = det.lang
        if det.confidence < 0.35 and hint in LANGS:               # message trop court : on suit l'interface
            lang = hint
        if lang not in self.s.active_langs:
            lang = "fr"
        if lang in ("fr", "en", "de", "tr"):
            return lang, "latn"
        if lang == "ar":
            return lang, "arab"
        return lang, "latn" if det.script == "arabizi" else "arab"   # BF3 : arabizi → arabizi

    def _contact(self, lang, script) -> str:
        return t("contact", lang, script, phones=self.s.contact_phones, email=self.s.contact_email)

    # ============================================================== décision
    def _route(self, msg, history, ctx, lang, script) -> Answer:
        q = extract(msg, self.onto)
        btn = SV.resolve_button(msg)
        if btn:                                                    # clic sur un bouton de choix
            return self._service(btn, q, lang, script)
        has_search = bool(q.a_lieu or q.surface or q.commodites or q.proximite or q.moins_cher)
        if "acquisition" in q.concepts and ctx.get("lot_id") and not has_search:   # avant la mémoire du contexte
            return self._prefill(ctx, lang, script)
        q = self._with_memory(q, history, ctx)
        c = q.concepts
        has_search = bool(q.a_lieu or q.surface or q.commodites or q.proximite or q.moins_cher)
        service_words = {"documents", "frais", "delai", "acquisition", "enchere", "banque_pret"} & set(c)
        if "etude_projet" in c:                                    # fonctions existantes de Laravel (BF4)
            return Answer("", "delegue", {"type": "delegate", "module": "EtudeProjetGuidee"})
        if (set(c) & set(SERVICES)) or "banque_pret" in c or (service_words and not q.a_lieu and not q.surface):
            return self._service(None, q, lang, script)
        if "contact" in c and not has_search:
            return Answer(self._contact(lang, script), "contact")
        if q.secteurs and not q.surface and not q.moins_cher:
            return self._conseil(q, lang, script)
        if has_search or "lot" in c or "zone_industrielle" in c:
            return self._recherche(q, lang, script)
        return self._connaissance(msg, lang, script)

    def _with_memory(self, q: Query, history, ctx) -> Query:
        """Complète les critères manquants avec les derniers messages du visiteur et le contexte de la page (F03)."""
        if not q.a_lieu and ctx.get("zone_id"):
            q.zone_ids = [int(ctx["zone_id"])]
        if (q.a_lieu and q.surface) or not history:
            return q
        for h in reversed([h for h in history if h.get("role") == "user"][-3:]):
            p = extract(h.get("content", ""), self.onto)
            q.gouv_ids = q.gouv_ids or p.gouv_ids
            q.zone_ids = q.zone_ids or p.zone_ids
            q.surface = q.surface or p.surface
            q.budget = q.budget or p.budget
            q.commodites = q.commodites or p.commodites
            q.proximite = q.proximite or p.proximite
            q.secteurs = q.secteurs or p.secteurs
        return q

    # ============================================================== outils : recherche (BF10)
    def _recherche(self, q: Query, lang, script) -> Answer:
        plan = []                                                  # trace du plan, utile au debug et à la démo
        if q.commodites and q.proximite or (q.commodites and not q.a_lieu):
            cat = next((c for c in q.commodites if c in P.INVERSE.values()), q.commodites[0])
            zs = P.zones_proches(self.db, cat, gouv_ids=q.gouv_ids or None, surface=q.surface, limit=8)
            plan.append(f"proximite({cat})")
            if q.budget:
                zs = [z for z in zs if not z.prix_total or z.prix_total <= q.budget]
            if q.moins_cher:                                       # enchaînement : proximité puis tri par prix
                zs.sort(key=lambda z: (z.prix_m2 is None, z.prix_m2 or 0)); plan.append("tri_prix")
            zs = zs[:4]
            if not zs:
                return Answer(t("no_result", lang, script) + "\n" + self._contact(lang, script), "proximite", understood=True)
            return Answer(self._render_near(zs, cat, q, lang, script), "proximite", {"type": "open_zone", "zone_id": zs[0].zone_id})
        zs = L.rechercher_terrain(self.db, q.gouv_ids or None, q.zone_ids or None, q.surface, q.budget,
                                  q.dev_regional, q.moins_cher, limit=4)
        if not zs:
            return Answer(t("no_result", lang, script) + "\n" + self._contact(lang, script), "zone", understood=True)
        return Answer(self._render_zones(zs, q, lang, script), "zone", {"type": "open_zone", "zone_id": zs[0].zone_id})

    def _zname(self, z, script):
        return (z.nom_ar if script == "arab" and z.nom_ar else z.nom_fr)

    def _price(self, z, lang, script):
        return t("price", lang, script, p=fmt_num(z.prix_m2)) if z.prix_m2 else t("price_na", lang, script)

    def _render_zones(self, zs, q, lang, script) -> str:
        out = [t("zones_found", lang, script, n=len(zs))]
        for z in zs:
            name = self._zname(z, script)
            # t("zone_line") = « {zone} ({gouv}) — {prix}, {nb} lot(s)… » ; on remplace {zone} par la balise cliquable
            line = t("zone_line", lang, script, zone=tags.zone(z.zone_id, name),
                     gouv=gouv_name(z.gouv_id, lang, script), prix=self._price(z, lang, script), nb=z.nb_lots)
            out.append("• " + line)
            if z.lots:
                out.append("   " + t("lots_label", lang, script) + " " + ", ".join(
                    tags.lot(l["LOT_ID"], str(l["LOT_NUM"])) + f" ({fmt_num(l['surface'])} m²)" for l in z.lots[:3]))
            if z.regroupement:
                out.append("   " + t("regroup", lang, script, n=len(z.lots), total=sum(l["surface"] for l in z.lots)))
            if z.prix_total and q.surface:
                out.append("   " + t("total_price", lang, script, total=fmt_num(z.prix_total)))
            if z.dev_regional:
                out.append("   " + t("devreg", lang, script))
        if q.moins_cher or q.budget:
            out.append(t("cheapest_note", lang, script))
        return "\n".join(out)

    def _render_near(self, zs, cat, q, lang, script) -> str:
        catname = pick(COMMODITE_NOMS, cat, lang, script)
        out = [t("near_header", lang, script, cat=catname)]
        for z in zs:
            name = self._zname(z, script)
            zt = tags.zone(z.zone_id, name)
            if z.distance_km is not None:
                line = t("near_line", lang, script, zone=zt, km=fmt_num(z.distance_km), com=z.commodite or catname)
            else:
                line = t("net_line", lang, script, zone=zt, cat=catname, val=z.commodite or "")
            out.append(f"• {line} · {self._price(z, lang, script)} · {z.nb_lots} lot(s)")
            if z.lots and q.surface:
                l = z.lots[0]
                out.append("   " + tags.lot(l["LOT_ID"], str(l["LOT_NUM"])) + f" ({fmt_num(l['surface'])} m²)")
        if q.moins_cher:
            out.append(t("cheapest_note", lang, script))
        return "\n".join(out)

    # ============================================================== conseil par le graphe (BF20)
    def _conseil(self, q: Query, lang, script) -> Answer:
        sec = q.secteurs[0]
        adv = self.onto.advise(sec)
        orgs = ", ".join(ORGANISMES.get(o, o) for o in adv.get("organismes", [])) or "AFI"
        coms = ", ".join(pick(COMMODITE_NOMS, k, lang, script) for k in adv.get("commodites", [])) or "-"
        txt = [t("advice_intro", lang, script, secteur=pick(SECTEURS, sec, lang, script), orgs=orgs, coms=coms),
               t("advice_why", lang, script, why="; ".join(adv.get("explication", [])))]
        action = None
        near = next((k for k in adv.get("commodites", []) if k in ("port", "aeroport", "gare", "autoroute")), None)
        if near:
            zs = P.zones_proches(self.db, near, gouv_ids=q.gouv_ids or None, surface=q.surface, limit=3)
            if zs:
                txt.append(self._render_near(zs, near, q, lang, script))
                action = {"type": "open_zone", "zone_id": zs[0].zone_id}
        txt.append(t("ask_precision", lang, script))
        return Answer("\n".join(txt), "conseil", action)

    # ============================================================== services AFI (BF22-24)
    def _service(self, btn, q: Query, lang, script) -> Answer:
        sid, variant = None, None
        if btn and btn.startswith("variant:"):
            sid, variant = "srv_acquisition", btn.split(":", 1)[1]
        elif btn:
            sid = btn
        else:
            cands = SV.candidates(self.onto, q.concepts)
            if len(cands) > 1:
                names = [pick(SERVICES, c, lang, script) for c in cands[:4]]
                return Answer(t("ask_service", lang, script), "service", choices=names)
            if not cands:
                return Answer(t("service_unknown", lang, script) + "\n" + self._contact(lang, script), "service", understood=False)
            sid = cands[0]
        if sid == "srv_acquisition" and not variant:
            variant = "devreg" if q.dev_regional else None
            if not variant:
                return Answer(t("ask_zone_type", lang, script), "service",
                              choices=[pick(VARIANTS, v, lang, script) for v in ("devreg", "littoral")])
        f = SV.fiche(self.db, sid, variant)
        if not f:
            return Answer(t("service_unknown", lang, script) + "\n" + self._contact(lang, script), "service", understood=False)
        return Answer(self._render_service(f, lang, script), "service", {"type": "service", "id": sid})

    def _render_service(self, f, lang, script) -> str:
        name = pick(SERVICES, f["service"], lang, script)
        blocks = []
        for key, label in (("conds", "conds"), ("docs", "docs"), ("steps", "steps")):
            if f.get(key):
                blocks.append((label, f[key]))
        body = "\n".join(f"{t(l, lang, script)} {txt}" for l, txt in blocks)
        translated = True
        if lang != "fr" and body:
            body, translated = rewrite.to_language(guard.sanitize_external(body), lang, script)
        out = [t("service_title", lang, script, nom=name)]
        if body:
            out.append((t("fr_note", lang, script) + "\n" if not translated and lang != "fr" else "") + body)
        out.append(t("fees", lang, script, x=f["frais"]) if f.get("frais") else t("fees_na", lang, script))
        if f.get("lieu"):
            lieu = f["lieu"]
            if lang != "fr":
                lieu, ok = rewrite.to_language(lieu, lang, script)
            out.append(t("deposit", lang, script, x=lieu))
        else:
            out.append(t("deposit_na", lang, script))
        if f.get("url"):
            out.append(t("source", lang, script, src=f["url"]))
        return "\n".join(out)

    def _prefill(self, ctx, lang, script) -> Answer:
        champs = {"zone_id": ctx.get("zone_id"), "lot_id": ctx.get("lot_id")}
        return Answer(t("prefill", lang, script, zone=ctx.get("zone_id", ""), lot=ctx.get("lot_id", "")), "demande",
                      {"type": "prefill_demande", "champs": champs, "confirmation_requise": True})

    # ============================================================== connaissances + sources (BF14, BF17)
    def _connaissance(self, msg, lang, script) -> Answer:
        hits = self.index.search(msg, k=2)
        if not hits:
            return Answer(t("no_result", lang, script) + "\n" + t("help_menu", lang, script) + "\n" + self._contact(lang, script),
                          "inconnu", understood=False)
        h = hits[0]
        body = guard.sanitize_external(h.texte)[:1400]
        body, ok = rewrite.to_language(body, lang, script)
        note = (t("fr_note", lang, script) + "\n") if (not ok and lang != "fr") else ""
        if h.kind == "source":
            src = t("source", lang, script, src=h.meta.get("url", ""))
            return Answer(note + body + "\n" + src, "source")
        return Answer(note + body, "connaissance", {"type": "knowledge", "id": h.meta.get("kid")})

    # ============================================================== journal
    def _log(self, req, msg, text, lang, script, ans: Answer, det, flags) -> int | None:
        try:
            lid = self.db.execute(
                "INSERT INTO chatbot_logs (session_id, promoteur_id, question, answer, lang, provider, success, "
                "flagged_as_incomplete, traite, created_at, updated_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,0,"
                + self.db.now() + "," + self.db.now() + ")",
                (req.get("session_id"), req.get("promoteur_id"), guard.anonymize(msg)[:2000], text, lang,
                 ans.source[:20], 1, 0 if ans.understood else 1))
            self.db.execute("INSERT INTO chatbot_agent_meta (log_id, script, confidence, comprise, flags, created_at) "
                            "VALUES (%s,%s,%s,%s,%s," + self.db.now() + ")",
                            (lid, script, round(det.confidence, 2), 1 if ans.understood else 0, json.dumps(flags)))
            return lid
        except Exception:
            return None                                            # un échec de journal ne bloque jamais la réponse

    def feedback(self, log_id: int, utile: bool, commentaire: str | None = None) -> None:
        self.db.execute("UPDATE chatbot_logs SET avis = %s, avis_commentaire = %s, avis_le = " + self.db.now() +
                        " WHERE id = %s", (1 if utile else 0, (guard.anonymize(commentaire or "")[:500] or None), log_id))
