"""Le difese che valgono per tutto il sito: sessione, CSRF, tentativi, intestazioni."""

import functools
import hashlib
import hmac
import secrets
import time

from flask import abort, flash, g, redirect, request, session, url_for

from .archivio import db

DURATA_SESSIONE = 12 * 60 * 60
FINESTRA_TENTATIVI = 15 * 60
MAX_PER_NOME = 5
MAX_PER_INDIRIZZO = 20

INTESTAZIONI = {
    # Si parte da "niente" e si riapre solo ciò che serve. Le pagine non usano JavaScript.
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}


def prepara(app):
    # L'ordine conta: la pagina di errore del CSRF deve già sapere chi è entrato.
    app.before_request(carica_utente)
    app.before_request(controlla_csrf)
    app.after_request(aggiungi_intestazioni)
    app.jinja_env.globals["csrf_token"] = csrf_token


# --- Sessione ---------------------------------------------------------------
# Nel cookie c'è solo un gettone casuale. Chi è l'utente lo dice il database,
# così all'uscita la sessione muore davvero, anche se qualcuno ha copiato il cookie.


def impronta(gettone):
    return hashlib.sha256(gettone.encode()).hexdigest()


def apri_sessione(utente_id):
    chiudi_sessione()
    adesso = int(time.time())
    gettone = secrets.token_urlsafe(32)
    with db():
        db().execute("DELETE FROM sessioni WHERE scade_il <= ?", (adesso,))
        db().execute(
            "INSERT INTO sessioni (impronta, utente_id, scade_il) VALUES (?, ?, ?)",
            (impronta(gettone), utente_id, adesso + DURATA_SESSIONE),
        )
    session["gettone"] = gettone


def chiudi_sessione():
    with db():
        db().execute("DELETE FROM sessioni WHERE impronta = ?", (impronta(session.get("gettone", "")),))
    session.clear()


def carica_utente():
    g.utente = None
    if "gettone" in session:
        g.utente = db().execute(
            "SELECT utenti.id, utenti.nome FROM sessioni JOIN utenti ON utenti.id = utente_id"
            " WHERE impronta = ? AND scade_il > ?",
            (impronta(session["gettone"]), int(time.time())),
        ).fetchone()


def accesso_richiesto(vista):
    @functools.wraps(vista)
    def protetta(*args, **kwargs):
        if g.utente is None:
            flash("Per continuare devi accedere.")
            return redirect(url_for("accesso.accedi"))
        return vista(*args, **kwargs)

    return protetta


# --- CSRF -------------------------------------------------------------------


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def controlla_csrf():
    """Vale per ogni POST del sito, così non si può dimenticare su una pagina nuova."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    atteso = session.get("csrf", "")
    ricevuto = request.form.get("csrf", "")
    if not atteso or not hmac.compare_digest(atteso.encode(), ricevuto.encode()):
        abort(400)


# --- Tentativi di accesso ---------------------------------------------------


def tentativo_permesso(nome):
    """Conta il tentativo prima di guardare la password, così tante richieste insieme non passano."""
    adesso = int(time.time())
    with db():
        db().execute("DELETE FROM tentativi WHERE quando <= ?", (adesso - FINESTRA_TENTATIVI,))
        per_indirizzo = db().execute(
            "SELECT count(*) FROM tentativi WHERE indirizzo = ?", (request.remote_addr,)
        ).fetchone()[0]
        per_nome = db().execute(
            "SELECT count(*) FROM tentativi WHERE indirizzo = ? AND nome = ?", (request.remote_addr, nome)
        ).fetchone()[0]
        if per_nome >= MAX_PER_NOME or per_indirizzo >= MAX_PER_INDIRIZZO:
            return False
        db().execute(
            "INSERT INTO tentativi (indirizzo, nome, quando) VALUES (?, ?, ?)",
            (request.remote_addr, nome, adesso),
        )
    return True


def azzera_tentativi(nome):
    with db():
        db().execute("DELETE FROM tentativi WHERE indirizzo = ? AND nome = ?", (request.remote_addr, nome))


# --- Intestazioni -----------------------------------------------------------


def aggiungi_intestazioni(risposta):
    risposta.headers.update(INTESTAZIONI)
    if request.endpoint != "static":
        # Su un PC condiviso il tasto Indietro non deve mostrare le pagine di chi è uscito.
        risposta.headers["Cache-Control"] = "no-store"
    if request.is_secure:
        risposta.headers["Strict-Transport-Security"] = "max-age=31536000"
    return risposta
