"""Accès SQL en lecture seule : validation, exécution bornée et schéma."""
import sqlite3
import time
from pathlib import Path

from . import config

ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
                   sqlite3.SQLITE_RECURSIVE}


class SQLRefused(ValueError):
    pass


def _connect():
    if not Path(config.DB_PATH).is_file():
        raise FileNotFoundError("Base absente. Lancez : python db/create_db.py")
    # Première barrière : le fichier est ouvert en lecture seule.
    return sqlite3.connect(f"{Path(config.DB_PATH).resolve().as_uri()}?mode=ro", uri=True)


def clean_sql(text):
    """Retire les balises de code qu'un modèle ajoute souvent autour du SQL."""
    text = text.strip()
    if "```" in text:
        text = text.split("```")[1]
        if text.lower().startswith("sql"):
            text = text[3:]
    return text.strip().rstrip(";").strip()


def run_readonly(query, timeout_s=3.0):
    query = clean_sql(query)
    if not query.lower().startswith(("select", "with")):
        raise SQLRefused("Seules les requêtes SELECT sont autorisées.")
    connection = _connect()
    try:
        # Deuxième barrière : SQLite refuse toute action autre que la lecture.
        connection.set_authorizer(
            lambda action, *_: sqlite3.SQLITE_OK if action in ALLOWED_ACTIONS else sqlite3.SQLITE_DENY
        )
        deadline = time.monotonic() + timeout_s
        connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
        cursor = connection.execute(query)  # refuse plusieurs instructions
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(config.MAX_SQL_ROWS + 1)
    finally:
        connection.close()
    truncated = len(rows) > config.MAX_SQL_ROWS
    return columns, rows[: config.MAX_SQL_ROWS], truncated


def schema_description():
    """Schéma et valeurs possibles, pour aider le modèle à écrire le SQL."""
    connection = _connect()
    try:
        tables = connection.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        parts = [sql for _, sql in tables]
        for table, column in (("formes_juridiques", "sigle"), ("entreprises", "gouvernorat"),
                              ("entreprises", "secteur")):
            values = [row[0] for row in connection.execute(
                f"SELECT DISTINCT {column} FROM {table} ORDER BY 1")]
            parts.append(f"-- Valeurs de {table}.{column} : {', '.join(values)}")
    finally:
        connection.close()
    return "\n".join(parts)