"""Registrazione, accesso e uscita."""

import re
import sqlite3

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .archivio import db
from .sicurezza import (
    FINESTRA_TENTATIVI,
    apri_sessione,
    azzera_tentativi,
    chiudi_sessione,
    tentativo_permesso,
)

pagine = Blueprint("accesso", __name__)

# Solo lettere senza accenti e cifre: evita nomi diversi che a video sembrano uguali.
NOME_VALIDO = re.compile(r"[A-Za-z0-9_-]{3,30}")
PASSWORD_MIN = 12


@pagine.get("/registrati")
def registrati():
    return render_template("registrati.html", nome="", errori={})


@pagine.post("/registrati")
def registra():
    nome = request.form.get("nome", "").strip()
    password = request.form.get("password", "")
    errori = {}

    if not NOME_VALIDO.fullmatch(nome):
        errori["nome"] = "Usa da 3 a 30 caratteri: lettere senza accenti, cifre, - e _."
    if len(password) < PASSWORD_MIN:
        errori["password"] = f"La password deve avere almeno {PASSWORD_MIN} caratteri."
    elif password != request.form.get("conferma", ""):
        errori["conferma"] = "Le due password non coincidono."

    if not errori:
        try:
            with db():
                db().execute(
                    "INSERT INTO utenti (nome, password) VALUES (?, ?)",
                    (nome, generate_password_hash(password, current_app.config["METODO_PASSWORD"])),
                )
        except sqlite3.IntegrityError:
            errori["nome"] = (
                "Questo nome è già in uso. Se ti sei appena registrato, accedi; altrimenti scegline un altro."
            )

    if errori:
        return render_template("registrati.html", nome=nome, errori=errori), 400
    flash("Registrazione completata. Ora puoi accedere.")
    return redirect(url_for("accesso.accedi"))


@pagine.get("/accedi")
def accedi():
    return render_template("accedi.html", nome="", errore=None)


@pagine.post("/accedi")
def entra():
    nome = request.form.get("nome", "").strip()

    if not tentativo_permesso(nome):
        errore = "Troppi tentativi. Aspetta 15 minuti e riprova."
        return (
            render_template("accedi.html", nome=nome, errore=errore),
            429,
            {"Retry-After": FINESTRA_TENTATIVI},
        )

    utente = db().execute("SELECT id, password FROM utenti WHERE nome = ?", (nome,)).fetchone()
    # Se il nome non esiste si controlla un hash finto: il messaggio e il tempo di risposta
    # restano gli stessi, quindi da qui non si capisce quali nomi sono registrati.
    hash_finto = current_app.config["METODO_PASSWORD"] + "$nessuno$" + "0" * 128
    password_giusta = check_password_hash(
        utente["password"] if utente else hash_finto, request.form.get("password", "")
    )
    if not utente or not password_giusta:
        return render_template("accedi.html", nome=nome, errore="Nome o password sbagliati."), 401

    azzera_tentativi(nome)
    apri_sessione(utente["id"])
    return redirect(url_for("articoli.home"))


@pagine.post("/esci")
def esci():
    chiudi_sessione()
    flash("Sei uscito.")
    return redirect(url_for("articoli.home"))
