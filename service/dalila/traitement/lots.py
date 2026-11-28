"""Recherche de zones et de lots calculée EN BASE (BNF1 : jamais par le modèle d'IA).

Ce module remplace/complète les modules Laravel existants RechercheTerrain et
RechercheProximite pour le service Python ; la même logique peut aussi être lue
à travers les vues carte_v_* (voir `Settings.lot_disponible_sql`, hypothèse à confirmer).

Règles métier utilisées (extraites du dump et du PPTX) :
 - lot disponible = condition configurable (par défaut : état 1, sans promoteur, surface > 0) ;
 - prix du terrain = zones.prixunitaire (DT/m²) ; 0 ou NULL → « non communiqué » ;
 - zone de développement régional = zones.zone_devReg = 1 (l'aide APII est déduite du prix) ;
 - si aucun lot ne suffit seul, on propose un regroupement (max 3 lots), à vérifier côté AFI.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..config import GOUVERNORATS, get_settings


@dataclass
class ZoneInfo:
    zone_id: int
    nom_fr: str
    nom_ar: str | None
    gouv_id: int | None
    prix_m2: float | None
    dev_regional: bool
    nb_lots: int = 0
    sup_totale_dispo: int = 0
    sup_min: int | None = None
    sup_max: int | None = None
    # remplis par `proposer_lots`
    lots: list[dict] = field(default_factory=list)
    regroupement: bool = False
    prix_total: float | None = None
    distance_km: float | None = None
    commodite: str | None = None

    @property
    def gouvernorat(self) -> str:
        return GOUVERNORATS.get(self.gouv_id or 0, "")

    def as_facts(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v not in (None, [], "")}


def _joli_nom(nom: str) -> str:
    """« SOUSSE II » → « Sousse II » : les noms tout en majuscules sont adoucis, chiffres romains gardés."""
    nom = (nom or "").strip()
    if nom.isupper():
        nom = re.sub(r"\b(Ii|Iii|Iv|Vi)\b", lambda m: m.group(1).upper(), nom.title())
    return nom


def _zone_from_row(r: dict) -> ZoneInfo:
    prix = r.get("prixunitaire")
    return ZoneInfo(int(r["code_zone"]), _joli_nom(r["nom_fr"]),
                    r.get("nom_ar"), r.get("gouv_id"), float(prix) if prix and float(prix) > 0 else None,
                    bool(r.get("zone_devReg")), int(r.get("nb_lots") or 0), int(r.get("sup_dispo") or 0),
                    r.get("sup_min"), r.get("sup_max"))


def zones_avec_stats(db, gouv_ids: list[int] | None = None, zone_ids: list[int] | None = None) -> list[ZoneInfo]:
    """Zones visibles + nombre de lots disponibles et surfaces (une seule requête agrégée)."""
    s = get_settings()
    where, params = [s.zone_visible_sql.replace("zone_show", "z.zone_show")], []
    if gouv_ids:
        where.append("z.gouv_id IN (%s)" % ",".join(["%s"] * len(gouv_ids))); params += list(gouv_ids)
    if zone_ids:
        where.append("z.code_zone IN (%s)" % ",".join(["%s"] * len(zone_ids))); params += list(zone_ids)
    sql = f"""
        SELECT z.code_zone, z.zone_libelle_francais AS nom_fr, z.zone_libelle_arabe AS nom_ar, z.gouv_id,
               z.prixunitaire, z.zone_devReg,
               COUNT(l.LOT_ID) AS nb_lots, COALESCE(SUM(l.LOT_SUP_LOTIS), 0) AS sup_dispo,
               MIN(l.LOT_SUP_LOTIS) AS sup_min, MAX(l.LOT_SUP_LOTIS) AS sup_max
        FROM zones z
        LEFT JOIN lots l ON l.ZONE_ID = z.code_zone AND ({s.lot_disponible_sql})
        WHERE {' AND '.join(where)}
        GROUP BY z.code_zone, z.zone_libelle_francais, z.zone_libelle_arabe, z.gouv_id, z.prixunitaire, z.zone_devReg
        ORDER BY z.zone_libelle_francais"""
    return [_zone_from_row(r) for r in db.query(sql, tuple(params))]


def lots_disponibles(db, zone_id: int) -> list[dict]:
    s = get_settings()
    return db.query(f"SELECT LOT_ID, LOT_NUM, LOT_SUP_LOTIS AS surface FROM lots "
                    f"WHERE ZONE_ID = %s AND ({s.lot_disponible_sql}) ORDER BY LOT_SUP_LOTIS", (str(zone_id),))


def proposer_lots(db, zone: ZoneInfo, surface: int | None, max_lots: int = 3) -> ZoneInfo:
    """Choisit le lot qui convient le mieux (le plus petit ≥ surface), sinon un regroupement."""
    lots = lots_disponibles(db, zone.zone_id)
    if not surface:
        # sans surface demandée, on ne suggère pas les « lots » minuscules (annotations, servitudes < 100 m²)
        zone.lots = [l for l in lots if l["surface"] >= 100][:5] or lots[:5]
    else:
        fit = [l for l in lots if l["surface"] >= surface]
        if fit:
            zone.lots = fit[:3]                           # du plus ajusté au plus grand
        else:                                             # regroupement : on prend les plus grands lots
            big = sorted(lots, key=lambda l: -l["surface"])[:max_lots]
            total, picked = 0, []
            for l in big:
                picked.append(l); total += l["surface"]
                if total >= surface:
                    zone.lots, zone.regroupement = picked, True
                    break
    if zone.lots and zone.prix_m2:
        base = surface or zone.lots[0]["surface"]
        zone.prix_total = round(zone.prix_m2 * base, 2)    # arithmétique sur la donnée AFI, hors aides
    return zone


def rechercher_terrain(db, gouv_ids=None, zone_ids=None, surface=None, budget=None, dev_regional=None,
                       moins_cher=False, limit=5) -> list[ZoneInfo]:
    """Zones adaptées, triées ; chaque zone porte ses lots proposés."""
    out = []
    for z in zones_avec_stats(db, gouv_ids, zone_ids):
        if z.nb_lots == 0:
            continue
        if dev_regional is not None and z.dev_regional != dev_regional:
            continue
        proposer_lots(db, z, surface)
        if not z.lots:
            continue
        if budget and z.prix_total and z.prix_total > budget:
            continue
        out.append(z)
    if moins_cher or budget:
        out.sort(key=lambda z: (z.prix_m2 is None, z.prix_m2 or 0, -z.nb_lots))
    else:
        out.sort(key=lambda z: (-z.nb_lots, z.nom_fr))
    return out[:limit]


def comparer(db, zone_ids: list[int], surface=None) -> list[ZoneInfo]:
    zs = zones_avec_stats(db, zone_ids=zone_ids)
    return [proposer_lots(db, z, surface) for z in zs]
