#!/usr/bin/env python3
"""Convertit le dump MariaDB (afi.sql) en base SQLite pour le dev et les tests.

Pourquoi : permettre de lancer l'agent sans installer MariaDB. On ne garde que les
tables utiles à l'agent. Les `INSERT` sont réutilisés tels quels, après
adaptation de l'échappement MySQL (\\' -> '') qui diffère de SQLite.

Usage : python scripts/sqlite_from_dump.py afi.sql dalila_dev.sqlite
"""
import re
import sqlite3
import sys

TABLES = ["zones", "lots", "zone_commodites", "zone_services", "zone_documents",
          "zone_indicateurs", "chatbot_logs", "chatbot_connaissances",
          "chatbot_sources", "chatbot_besoins"]


# Tables ajoutées par l'agent (équivalent SQLite de sql/001_dalila_agent.sql)
EXTRA_DDL = """
CREATE TABLE IF NOT EXISTS chatbot_agent_meta (id INTEGER PRIMARY KEY, log_id INTEGER, script TEXT, confidence REAL,
  comprise INTEGER, flags TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS chatbot_onto_additions (id INTEGER PRIMARY KEY, kind TEXT, concept_id TEXT, label TEXT,
  lang TEXT, famille TEXT, origine TEXT, nb_sessions INTEGER, controle TEXT, status TEXT DEFAULT 'publie',
  version_publiee INTEGER, annule_par TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS chatbot_onto_versions (version INTEGER PRIMARY KEY, turtle TEXT, motif TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS chatbot_source_status (source_id TEXT PRIMARY KEY, url TEXT, derniere_lecture TEXT,
  dernier_succes TEXT, statut TEXT DEFAULT 'jamais', erreur TEXT, nb_caracteres INTEGER);
CREATE TABLE IF NOT EXISTS chatbot_agent_settings (cle TEXT PRIMARY KEY, valeur TEXT, updated_at TEXT);
"""


def mysql_to_sqlite_literal(sql: str) -> str:
    """Convertit l'échappement MySQL en échappement SQLite (dans les chaînes)."""
    sql = sql.replace("\\\\", "\x00")          # protège les antislashs réels
    sql = sql.replace("\\'", "''").replace('\\"', '"')
    sql = sql.replace("\\r", "\r").replace("\\n", "\n").replace("\\t", "\t")
    return sql.replace("\x00", "\\")


def main(dump: str, out: str) -> None:
    text = open(dump, encoding="utf8").read()
    con = sqlite3.connect(out)
    for t in TABLES:
        m = re.search(r"CREATE TABLE `%s` \((.*?)\) ENGINE" % t, text, re.S)
        if not m:
            continue
        cols = []
        for line in m.group(1).split("\n"):
            line = line.strip().rstrip(",")
            if not line.startswith("`"):
                continue
            name = line.split("`")[1]
            decl = line.split("`")[2].strip().lower()
            # on garde l'affinité de type : sans elle, ZONE_ID (texte) ne se joint pas à code_zone (entier)
            typ = ("INTEGER" if decl.startswith(("int", "bigint", "tinyint", "smallint"))
                   else "NUMERIC" if decl.startswith(("decimal", "float", "double"))
                   else "TEXT")
            if name == "id" and t.startswith("chatbot_"):
                typ = "INTEGER PRIMARY KEY"          # auto-incrément comme sous MariaDB
            cols.append('"%s" %s' % (name, typ))
        con.execute('DROP TABLE IF EXISTS "%s"' % t)
        con.execute('CREATE TABLE "%s" (%s)' % (t, ", ".join(cols)))
        for ins in re.finditer(r"INSERT INTO `%s` \(.*?\) VALUES\n.*?;\n" % t, text, re.S):
            stmt = mysql_to_sqlite_literal(ins.group(0)).replace("`", '"')
            con.executescript(stmt)
    con.executescript(EXTRA_DDL)
    con.commit()
    for t in TABLES:
        try:
            n = con.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
            print(f"{t:24s} {n}")
        except sqlite3.Error:
            pass
    con.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
