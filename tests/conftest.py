import re

import pytest

from blog import crea_app
from blog.archivio import db

PASSWORD = "cavallo batteria graffetta"


class Visitatore:
    """Un browser finto: apre la pagina, prende il token CSRF e lo rimanda col modulo."""

    def __init__(self, app):
        self.client = app.test_client()

    def apri(self, indirizzo):
        return self.client.get(indirizzo)

    def invia(self, indirizzo, modulo=None, **campi):
        pagina = self.apri(modulo or indirizzo).text
        campi["csrf"] = re.search(r'name="csrf" value="([^"]+)"', pagina)[1]
        return self.client.post(indirizzo, data=campi)

    def registra(self, nome, password=PASSWORD, conferma=None):
        return self.invia("/registrati", nome=nome, password=password, conferma=conferma or password)

    def accedi(self, nome, password=PASSWORD):
        return self.invia("/accedi", nome=nome, password=password)

    def esci(self):
        return self.invia("/esci", modulo="/")

    def scrivi(self, titolo="Titolo", contenuto="Testo"):
        """Pubblica un articolo e restituisce il suo indirizzo."""
        return self.invia("/scrivi", titolo=titolo, contenuto=contenuto).location


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv("BLOG_CHIAVE_SEGRETA", raising=False)
    monkeypatch.delenv("BLOG_HTTPS", raising=False)
    app = crea_app(str(tmp_path))
    # scrypt è lento apposta: qui si usa una versione leggera per non aspettare a ogni accesso.
    app.config["METODO_PASSWORD"] = "scrypt:1024:8:1"
    return app


@pytest.fixture
def ospite(app):
    return Visitatore(app)


@pytest.fixture
def entrato(app):
    """Crea un utente e lo fa accedere: entrato("anna")."""

    def crea(nome):
        visitatore = Visitatore(app)
        visitatore.registra(nome)
        assert visitatore.accedi(nome).status_code == 302
        return visitatore

    return crea


@pytest.fixture
def leggi_db(app):
    """Legge righe direttamente dal database: leggi_db("SELECT ...")."""

    def leggi(domanda, *valori):
        with app.app_context():
            return [dict(riga) for riga in db().execute(domanda, valori)]

    return leggi
