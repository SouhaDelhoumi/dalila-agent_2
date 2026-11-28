"""Lecture des sources web officielles (BF14, BF15, BNF14).

 - La liste des URL est dans la table chatbot_sources (colonnes source/url/titre) ; l'administrateur
   en ajoute ou en retire depuis l'API admin, sans toucher au code.
 - Chaque lecture met à jour chatbot_source_status (ok / échec + date + message).
 - Si une lecture échoue (site hors ligne, captcha, blocage, page quasi vide), l'ANCIEN contenu est
   conservé : le chatbot ne perd jamais une source à cause d'une panne.
 - Tout texte lu est assaini (guard.sanitize_external) : une page ne peut pas donner d'ordres à Dalila.
 - Les sources ne servent qu'aux questions générales ; zones, lots, prix et disponibilités viennent
   toujours de la base de l'AFI.
"""
from __future__ import annotations

import io
import re
import time
from html.parser import HTMLParser
from urllib.parse import urlparse

from ..agent import guard
from ..http import HttpError, request

UA = "Mozilla/5.0 (compatible; DalilaBot/1.0; +https://afi.e-industrie.gov.tn)"
_BLOCK_MARKERS = ("captcha", "cf-challenge", "access denied", "just a moment", "attention required", "robot check")


class _Text(HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "header", "noscript", "svg", "form"}

    def __init__(self):
        super().__init__()
        self.parts, self.skip, self.title, self._in_title = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag == "title":
            self._in_title = True
        if tag in ("p", "br", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip and data.strip():
            self.parts.append(data.strip() + " ")


def html_to_text(html: str) -> tuple[str, str]:
    p = _Text()
    p.feed(html)
    text = re.sub(r"[ \t]+\n", "\n", "".join(p.parts))
    return re.sub(r"\n{3,}", "\n\n", text).strip(), p.title.strip()


def pdf_to_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader                       # optionnel
    except Exception as e:
        raise HttpError("pypdf absent : pip install pypdf") from e
    return "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages)


def fetch(url: str) -> tuple[str, str]:
    """Renvoie (texte, titre) ou lève HttpError."""
    status, headers, body = request(url, headers={"User-Agent": UA, "Accept-Language": "fr,en;q=0.8"}, timeout=20)
    ctype = headers.get("Content-Type", headers.get("content-type", "")).lower()
    if "pdf" in ctype or url.lower().endswith(".pdf"):
        return pdf_to_text(body), url.rsplit("/", 1)[-1]
    html = body.decode("utf-8", errors="replace")
    low = html[:4000].lower()
    if any(m in low for m in _BLOCK_MARKERS):
        raise HttpError("page de blocage / captcha détectée")
    return html_to_text(html)


def refresh_one(db, row: dict) -> dict:
    """Relit une source ; met à jour le contenu seulement en cas de succès."""
    sid = f"{row['source']}#{row['id']}"
    now = db.now()
    try:
        text, title = fetch(row["url"])
        text = guard.sanitize_external(text)
        if len(text) < 200 and len(row.get("contenu") or "") > 600:      # page vidée : suspect
            raise HttpError("contenu anormalement court, ancienne version conservée")
        if text and text != (row.get("contenu") or ""):
            db.execute("UPDATE chatbot_sources SET contenu = %s, titre = COALESCE(NULLIF(%s,''), titre), "
                       f"updated_at = {now} WHERE id = %s", (text, title, row["id"]))
        _status(db, sid, row["url"], "ok", None, len(text), True)
        return {"id": row["id"], "statut": "ok", "nb": len(text)}
    except Exception as e:                                                 # BNF14 : on ne casse rien
        _status(db, sid, row["url"], "echec", str(e)[:480], None, False)
        return {"id": row["id"], "statut": "echec", "erreur": str(e)}


def _status(db, sid, url, statut, err, nb, success):
    now = db.now()
    db.execute("DELETE FROM chatbot_source_status WHERE source_id = %s", (sid,))
    db.execute("INSERT INTO chatbot_source_status (source_id, url, derniere_lecture, dernier_succes, statut, erreur, "
               f"nb_caracteres) VALUES (%s,%s,{now},{now if success else 'NULL'},%s,%s,%s)",
               (sid, url, statut, err, nb))


def refresh_all(db, only_source: str | None = None, pause: float = 1.0) -> list[dict]:
    """Relecture hebdomadaire (cron). Une pause évite de surcharger les sites officiels."""
    rows = db.query("SELECT id, source, url, contenu FROM chatbot_sources"
                    + (" WHERE source = %s" if only_source else ""), (only_source,) if only_source else ())
    out, last_host = [], None
    for r in rows:
        host = urlparse(r["url"]).hostname
        if host == last_host:
            time.sleep(pause)
        out.append(refresh_one(db, r))
        last_host = host
    return out


def add_source(db, source: str, url: str, titre: str | None = None) -> int:
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("URL invalide")
    now = db.now()
    return db.execute(f"INSERT INTO chatbot_sources (source, url, titre, contenu, created_at, updated_at) "
                      f"VALUES (%s,%s,%s,'',{now},{now})", (source[:30], url[:500], titre))


def remove_source(db, source_row_id: int) -> None:
    db.execute("DELETE FROM chatbot_sources WHERE id = %s", (source_row_id,))
