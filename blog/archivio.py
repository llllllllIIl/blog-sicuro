"""Collegamento a SQLite: uno per richiesta, chiuso alla fine."""

import sqlite3

from flask import current_app, g


def db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def chiudi(_errore=None):
    if "db" in g:
        g.pop("db").close()


def prepara(app):
    app.teardown_appcontext(chiudi)
    with app.app_context(), app.open_resource("schema.sql", "r", encoding="utf-8") as schema:
        db().executescript(schema.read())
