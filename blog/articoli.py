"""Lettura, scrittura e modifica degli articoli."""

from datetime import datetime, timezone

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .archivio import db
from .sicurezza import accesso_richiesto

pagine = Blueprint("articoli", __name__)

PER_PAGINA = 10
TITOLO_MAX = 120
CONTENUTO_MAX = 20_000
MESI = (
    "gennaio febbraio marzo aprile maggio giugno "
    "luglio agosto settembre ottobre novembre dicembre"
).split()

ARTICOLI_CON_AUTORE = (
    "SELECT articoli.*, utenti.nome AS autore FROM articoli JOIN utenti ON utenti.id = autore_id"
)
STESSO_ARTICOLO = "SELECT id FROM articoli WHERE autore_id = ? AND titolo = ? AND contenuto = ?"


def adesso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def data_italiana(testo):
    giorno = datetime.fromisoformat(testo).astimezone()  # dall'ora UTC a quella del computer
    return f"{giorno.day} {MESI[giorno.month - 1]} {giorno.year}"


def trova_articolo(articolo_id):
    articolo = db().execute(ARTICOLI_CON_AUTORE + " WHERE articoli.id = ?", (articolo_id,)).fetchone()
    return articolo or abort(404)


def trova_mio_articolo(articolo_id):
    articolo = trova_articolo(articolo_id)
    if articolo["autore_id"] != g.utente["id"]:
        abort(403)
    return articolo


def leggi_modulo():
    """Restituisce titolo, contenuto ed eventuali errori del modulo inviato."""
    titolo = request.form.get("titolo", "").strip()
    # I browser mandano \r\n a ogni a capo: con \n i caratteri si contano come nella pagina.
    contenuto = request.form.get("contenuto", "").replace("\r\n", "\n").strip()
    errori = {}
    if not titolo:
        errori["titolo"] = "Scrivi un titolo."
    elif len(titolo) > TITOLO_MAX:
        errori["titolo"] = f"Il titolo può avere al massimo {TITOLO_MAX} caratteri."
    if not contenuto:
        errori["contenuto"] = "Scrivi il testo dell'articolo."
    elif len(contenuto) > CONTENUTO_MAX:
        errori["contenuto"] = f"Il testo può avere al massimo {CONTENUTO_MAX} caratteri."
    return titolo, contenuto, errori


@pagine.get("/")
def home():
    pagina = min(max(request.args.get("pagina", 1, type=int), 1), 100_000)
    # Se ne chiede uno in più per sapere se esiste una pagina successiva.
    trovati = db().execute(
        ARTICOLI_CON_AUTORE + " ORDER BY articoli.id DESC LIMIT ? OFFSET ?",
        (PER_PAGINA + 1, (pagina - 1) * PER_PAGINA),
    ).fetchall()
    if pagina > 1 and not trovati:
        abort(404)
    return render_template(
        "home.html", articoli=trovati[:PER_PAGINA], pagina=pagina, altri=len(trovati) > PER_PAGINA
    )


# Il limite evita numeri troppo grandi per SQLite, che darebbero un errore 500.
@pagine.get("/articolo/<int(max=999999999):articolo_id>")
def leggi(articolo_id):
    articolo = trova_articolo(articolo_id)
    altri = db().execute(
        "SELECT id, titolo FROM articoli WHERE id != ? ORDER BY id DESC LIMIT 3", (articolo_id,)
    ).fetchall()
    return render_template("articolo.html", articolo=articolo, altri=altri)


@pagine.get("/miei")
@accesso_richiesto
def miei():
    trovati = db().execute(
        "SELECT * FROM articoli WHERE autore_id = ? ORDER BY id DESC", (g.utente["id"],)
    ).fetchall()
    return render_template("miei.html", articoli=trovati)


@pagine.route("/scrivi", methods=["GET", "POST"])
@accesso_richiesto
def scrivi():
    titolo, contenuto, errori = "", "", {}
    if request.method == "POST":
        titolo, contenuto, errori = leggi_modulo()
        if not errori:
            articolo = (g.utente["id"], titolo, contenuto)
            # Un doppio clic invia due volte lo stesso modulo: la seconda non deve creare una copia.
            # Controllo e scrittura sono un comando solo, quindi vale anche se arrivano insieme.
            with db():
                db().execute(
                    "INSERT INTO articoli (autore_id, titolo, contenuto, creato_il)"
                    " SELECT ?, ?, ?, ? WHERE NOT EXISTS (" + STESSO_ARTICOLO + ")",
                    (*articolo, adesso(), *articolo),
                )
            pubblicato = db().execute(STESSO_ARTICOLO, articolo).fetchone()
            flash("Articolo pubblicato.")
            return redirect(url_for("articoli.leggi", articolo_id=pubblicato["id"]))
    pagina = render_template(
        "scrivi.html", intestazione="Scrivi un articolo", pulsante="Pubblica",
        titolo=titolo, contenuto=contenuto, errori=errori,
    )
    return pagina, 400 if errori else 200


@pagine.route("/modifica/<int(max=999999999):articolo_id>", methods=["GET", "POST"])
@accesso_richiesto
def modifica(articolo_id):
    articolo = trova_mio_articolo(articolo_id)
    titolo, contenuto, errori = articolo["titolo"], articolo["contenuto"], {}
    if request.method == "POST":
        titolo, contenuto, errori = leggi_modulo()
        if not errori:
            # Autore e data di pubblicazione non si toccano.
            with db():
                db().execute(
                    "UPDATE articoli SET titolo = ?, contenuto = ?, modificato_il = ? WHERE id = ?",
                    (titolo, contenuto, adesso(), articolo_id),
                )
            flash("Modifiche salvate.")
            return redirect(url_for("articoli.leggi", articolo_id=articolo_id))
    pagina = render_template(
        "scrivi.html", intestazione="Modifica l'articolo", pulsante="Salva le modifiche",
        titolo=titolo, contenuto=contenuto, errori=errori,
    )
    return pagina, 400 if errori else 200
