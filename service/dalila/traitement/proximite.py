"""Proximité d'une commodité (port, aéroport, gare, autoroute) et équipements d'une zone.

Données : zone_commodites (distance en km pour com_id 1-5 ; valeurs textuelles pour les
réseaux : électricité, eau, gaz, téléphone) et zone_services (hôtel, banque, hôpital… OSM).
"""
from __future__ import annotations

from ..config import COMMODITES, get_settings
from .lots import ZoneInfo, proposer_lots, zones_avec_stats

DISTANCE_CATS = {"aeroport", "port", "gare", "autoroute", "route"}
INVERSE = {v: k for k, v in COMMODITES.items()}


def zones_proches(db, categorie: str, max_km: float | None = None, gouv_ids=None, surface=None,
                  limit: int = 10) -> list[ZoneInfo]:
    """Zones triées par distance croissante à la commodité (la plus proche par zone)."""
    com_id = INVERSE.get(categorie)
    if com_id is None:
        return []
    s = get_settings()
    rows = db.query(
        "SELECT zc.code_zone, zc.zc_libelle_francais AS nom, zc.zc_distance AS km, zc.value FROM zone_commodites zc "
        "JOIN zones z ON z.code_zone = zc.code_zone WHERE zc.com_id = %s AND "
        + s.zone_visible_sql.replace("zone_show", "z.zone_show"), (com_id,))
    best: dict[int, dict] = {}
    for r in rows:
        if categorie in DISTANCE_CATS:
            if r["km"] is None:
                continue
            km = float(r["km"])
            if max_km is not None and km > max_km:
                continue
            if r["code_zone"] not in best or km < best[r["code_zone"]]["km"]:
                best[r["code_zone"]] = {"km": km, "nom": (r["nom"] or "").strip()}
        else:                                           # réseau : présence de la commodité
            best.setdefault(r["code_zone"], {"km": None, "nom": (r["value"] or "").strip()})
    if not best:
        return []
    zs = {z.zone_id: z for z in zones_avec_stats(db, gouv_ids, list(best))}
    out = []
    for zid, b in best.items():
        z = zs.get(zid)
        if not z or z.nb_lots == 0:                     # une zone sans lot disponible n'aide pas l'investisseur
            continue
        z.distance_km, z.commodite = b["km"], b["nom"]
        proposer_lots(db, z, surface)
        if surface and not z.lots:
            continue
        out.append(z)
    out.sort(key=lambda z: (z.distance_km is None, z.distance_km or 0))
    return out[:limit]


def equipements(db, zone_id: int) -> list[dict]:
    """Équipements/réseaux d'une zone : [{categorie, valeur, unite}]."""
    rows = db.query("SELECT com_id, zc_libelle_francais AS nom, zc_distance, zc_unite, value FROM zone_commodites "
                    "WHERE code_zone = %s", (zone_id,))
    return [{"categorie": COMMODITES.get(r["com_id"], str(r["com_id"])), "nom": (r["nom"] or "").strip(),
             "valeur": (r["value"] or "").strip()} for r in rows]


def services_proches(db, zone_id: int, categories: list[str] | None = None) -> list[dict]:
    rows = db.query("SELECT categorie, nom, distance_km FROM zone_services WHERE code_zone = %s "
                    "ORDER BY distance_km", (zone_id,))
    return [r for r in rows if not categories or r["categorie"] in categories]
