"""Accès base de données : MariaDB en production, SQLite en dev/tests (même code).

Les requêtes s'écrivent avec des paramètres `%s` (style MySQL) ; le wrapper les adapte
à SQLite. On ouvre une connexion par appel : simple et sûr (pas d'état partagé entre
requêtes), suffisant pour la charge d'un chatbot ; passer à un pool si besoin.
"""
from __future__ import annotations

import sqlite3
import threading
from urllib.parse import unquote, urlparse


class Database:
    def __init__(self, url: str):
        self.url = url
        u = urlparse(url)
        self.kind = "sqlite" if u.scheme == "sqlite" else "mysql"
        self._lock = threading.Lock()
        if self.kind == "sqlite":
            path = url.replace("sqlite:///", "", 1)
            self._path = path or ":memory:"
            self._mem = sqlite3.connect(self._path, check_same_thread=False) if self._path == ":memory:" else None
        else:
            self._cfg = dict(host=u.hostname or "127.0.0.1", port=u.port or 3306,
                             user=unquote(u.username or ""), password=unquote(u.password or ""),
                             database=u.path.lstrip("/"), charset="utf8mb4")

    # ---- connexion -------------------------------------------------------
    def _conn(self):
        if self.kind == "sqlite":
            con = self._mem or sqlite3.connect(self._path, check_same_thread=False)
            con.row_factory = sqlite3.Row
            return con
        import pymysql                      # import tardif : absent en dev SQLite
        from pymysql.cursors import DictCursor
        return pymysql.connect(cursorclass=DictCursor, autocommit=True, **self._cfg)

    def _sql(self, sql: str) -> str:
        return sql.replace("%s", "?") if self.kind == "sqlite" else sql

    # ---- API -------------------------------------------------------------
    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        with self._lock:
            con = self._conn()
            try:
                cur = con.cursor()
                cur.execute(self._sql(sql), params)
                rows = cur.fetchall()
                return [dict(r) for r in rows]
            finally:
                if con is not self._mem:
                    con.close()

    def one(self, sql: str, params: tuple = ()) -> dict | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params: tuple = ()) -> int:
        """Exécute une écriture ; renvoie l'id inséré (ou le nombre de lignes)."""
        with self._lock:
            con = self._conn()
            try:
                cur = con.cursor()
                cur.execute(self._sql(sql), params)
                con.commit()
                return cur.lastrowid or cur.rowcount
            finally:
                if con is not self._mem:
                    con.close()

    def executescript(self, script: str) -> None:
        """Pour les migrations SQLite de test uniquement."""
        with self._lock:
            con = self._conn()
            try:
                con.executescript(script)
                con.commit()
            finally:
                if con is not self._mem:
                    con.close()

    def now(self) -> str:
        return "CURRENT_TIMESTAMP" if self.kind == "sqlite" else "NOW()"
