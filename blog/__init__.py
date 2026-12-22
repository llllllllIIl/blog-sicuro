"""Blog Sicuro: qui si crea e si configura l'applicazione."""

import os
import secrets
from pathlib import Path

from flask import Flask, render_template
from werkzeug.exceptions import HTTPException

from . import accesso, archivio, articoli, sicurezza

MESSAGGI = {
    400: ("Richiesta non valida", "Il modulo è scaduto o incompleto. Torna alla pagina precedente e riprova."),
    403: ("Non puoi farlo", "Puoi modificare solo gli articoli che hai scritto tu."),
    404: ("Pagina non trovata", "L'indirizzo è sbagliato oppure l'articolo non esiste."),
    405: ("Operazione non permessa", "Questa pagina non si può usare in questo modo."),
    413: ("Testo troppo grande", "Hai inviato più dati di quanti il blog ne accetti."),
    500: ("Qualcosa si è rotto", "L'errore è stato registrato. Riprova tra poco."),
}


def crea_app(cartella_dati=None):
    # Senza indicazioni Flask usa la cartella "instance" accanto al codice, che Git ignora.
    app = Flask(__name__, instance_path=cartella_dati)
    cartella = Path(app.instance_path)
    cartella.mkdir(parents=True, exist_ok=True)

    app.config.update(
        SECRET_KEY=leggi_chiave_segreta(cartella),
        DATABASE=cartella / "blog.sqlite3",
        # n=32768, r=8, p=3: una delle combinazioni consigliate da OWASP per scrypt.
        METODO_PASSWORD="scrypt:32768:8:3",
        MAX_CONTENT_LENGTH=256 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        # In locale si usa http, e con Secure il browser non rimanderebbe il cookie.
        SESSION_COOKIE_SECURE=os.environ.get("BLOG_HTTPS") == "1",
    )

    archivio.prepara(app)
    sicurezza.prepara(app)
    app.register_blueprint(accesso.pagine)
    app.register_blueprint(articoli.pagine)
    app.add_template_filter(articoli.data_italiana)
    app.register_error_handler(HTTPException, pagina_errore)
    return app


def leggi_chiave_segreta(cartella):
    """Prende la chiave dall'ambiente o, al primo avvio, ne crea una casuale su file."""
    chiave = os.environ.get("BLOG_CHIAVE_SEGRETA")
    if not chiave:
        file = cartella / "chiave-segreta"
        if not file.exists():
            file.touch(mode=0o600)
            file.write_text(secrets.token_hex(32))
        chiave = file.read_text().strip()
    if len(chiave) < 32:
        raise RuntimeError("La chiave segreta deve avere almeno 32 caratteri.")
    return chiave


def pagina_errore(errore):
    titolo, spiegazione = MESSAGGI.get(errore.code, MESSAGGI[400])
    risposta = errore.get_response()  # tiene il codice e le intestazioni, come Allow per il 405
    risposta.data = render_template("errore.html", titolo=titolo, spiegazione=spiegazione)
    return risposta
