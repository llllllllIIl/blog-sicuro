"""Riempie un blog vuoto con due autori e quattro articoli inventati: python -m blog.dati_prova

Le password sono casuali e si vedono solo qui, una volta: nel codice non c'è nessun account pronto.
"""

import secrets

from flask import current_app
from werkzeug.security import generate_password_hash

from . import crea_app
from .archivio import db
from .articoli import adesso

ARTICOLI = [
    (
        "marta",
        "Il primo blog non si scorda",
        "Il mio primo blog funzionava: ci si registrava, si scriveva, si leggeva. Mi bastava.\n\n"
        "Poi ho provato a guardarlo con gli occhi di chi vuole entrare senza permesso, e ho "
        "riempito una pagina di appunti. Rifarlo da capo è stato più utile che scriverne uno nuovo.",
    ),
    (
        "davide",
        "Una password non si salva, si controlla",
        "Quando ti registri, questo sito non conserva la tua password. La passa a una funzione "
        "chiamata scrypt, che la trasforma in una sequenza da cui non si torna indietro, e tiene "
        "solo quella.\n\n"
        "Quando rientri si rifà lo stesso calcolo e si confrontano i risultati. Se qualcuno ruba "
        "il database trova sequenze, non password, e per indovinarne una deve ripetere il calcolo "
        "a ogni tentativo. Per questo il calcolo è lento apposta.",
    ),
    (
        "marta",
        "Cosa succede se scrivo codice in un articolo",
        "Qui sotto c'è un pezzo di JavaScript. In un sito distratto partirebbe nel browser di "
        "chiunque apre la pagina.\n\n"
        "<script>alert('Sorpresa!')</script>\n\n"
        "Se lo stai leggendo, vuol dire che è rimasto testo.",
    ),
    (
        "davide",
        "Appunti su una rete di casa",
        "Ho disegnato la rete di casa su un foglio a quadretti prima di toccare un cavo.\n\n"
        "Cose che rifarei:\n"
        "- dare un nome a ogni dispositivo\n"
        "- segnare quale porta porta dove\n"
        "- cambiare la password del router il primo giorno",
    ),
]


def riempi():
    if db().execute("SELECT count(*) FROM utenti").fetchone()[0]:
        print("Il blog contiene già degli utenti: non aggiungo niente.")
        return
    with db():
        for nome in ("marta", "davide"):
            password = secrets.token_urlsafe(12)
            db().execute(
                "INSERT INTO utenti (nome, password) VALUES (?, ?)",
                (nome, generate_password_hash(password, current_app.config["METODO_PASSWORD"])),
            )
            print(f"Nome: {nome}  Password: {password}")
        for autore, titolo, contenuto in ARTICOLI:
            db().execute(
                "INSERT INTO articoli (autore_id, titolo, contenuto, creato_il)"
                " SELECT id, ?, ?, ? FROM utenti WHERE nome = ?",
                (titolo, contenuto, adesso(), autore),
            )


if __name__ == "__main__":
    with crea_app().app_context():
        riempi()
