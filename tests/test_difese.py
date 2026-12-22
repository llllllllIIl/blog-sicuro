"""Le protezioni che valgono per tutto il sito."""

import re
import runpy
import sqlite3
from pathlib import Path

import pytest
from flask import Flask
from flask.sessions import SecureCookieSessionInterface

import blog
from blog import crea_app

PROGETTO = Path(__file__).parent.parent
ATTACCO = "<img src=x onerror=alert(1)></textarea><script>alert(1)</script>"


def cookie_firmato_con(chiave, dati):
    finta = Flask("finta")
    finta.secret_key = chiave
    return SecureCookieSessionInterface().get_signing_serializer(finta).dumps(dati)


def test_html_negli_articoli_resta_testo(entrato):
    anna = entrato("anna")
    anna.scrivi(ATTACCO, ATTACCO)
    anna.scrivi("Un altro")  # qui il titolo del primo compare fra gli "Altri articoli"
    for indirizzo in ("/", "/articolo/1", "/articolo/2", "/miei", "/modifica/1"):
        pagina = anna.apri(indirizzo).text
        assert "&lt;img src=x" in pagina
        assert "<img" not in pagina and "<script" not in pagina


def test_indirizzo_sbagliato_non_finisce_nella_pagina(ospite):
    risposta = ospite.apri("/articolo/<img src=x onerror=alert(1)>")
    assert risposta.status_code == 404
    assert "onerror" not in risposta.text


def test_ogni_post_vuole_il_token_csrf(app, entrato, leggi_db):
    anna = entrato("anna")
    anna.scrivi("Originale")
    # L'elenco viene dalle rotte vere: una pagina nuova entra nel controllo da sola.
    con_post = [str(rotta) for rotta in app.url_map.iter_rules() if "POST" in rotta.methods]
    assert len(con_post) == 5
    for rotta in con_post:
        indirizzo = re.sub("<.*>", "1", rotta)
        dati = {"titolo": "Falso", "contenuto": "Falso", "nome": "falso"}
        assert anna.client.post(indirizzo, data=dati).status_code == 400
        assert anna.client.post(indirizzo, data=dati | {"csrf": "inventato"}).status_code == 400
    assert leggi_db("SELECT titolo FROM articoli") == [{"titolo": "Originale"}]
    assert "Esci (anna)" in anna.apri("/").text


def test_non_si_esce_con_un_link(entrato):
    anna = entrato("anna")
    risposta = anna.apri("/esci")
    assert risposta.status_code == 405
    assert "POST" in risposta.headers["Allow"]
    assert "Esci (anna)" in anna.apri("/").text


def test_chiave_segreta_casuale_e_fuori_dal_codice(tmp_path, monkeypatch):
    monkeypatch.delenv("BLOG_CHIAVE_SEGRETA", raising=False)
    primo, secondo = crea_app(str(tmp_path / "uno")), crea_app(str(tmp_path / "due"))
    assert len(primo.secret_key) == 64
    assert primo.secret_key != secondo.secret_key
    assert crea_app(str(tmp_path / "uno")).secret_key == primo.secret_key  # resta uguale al riavvio

    monkeypatch.setenv("BLOG_CHIAVE_SEGRETA", "corta")
    with pytest.raises(RuntimeError):
        crea_app(str(tmp_path / "tre"))


def test_cookie_falso_non_fa_entrare(app, ospite, entrato):
    entrato("anna")
    dati = {"gettone": "inventato", "nome": "anna", "ruolo": "amministratore"}
    # Nemmeno chi conoscesse la chiave potrebbe entrare: il gettone deve esistere nel database.
    for chiave in ("una-chiave-indovinata", app.secret_key):
        ospite.client.set_cookie("session", cookie_firmato_con(chiave, dati))
        assert ospite.apri("/miei").location == "/accedi"


def test_dati_fuori_dal_codice():
    app = Flask("blog")
    assert Path(app.instance_path) == PROGETTO / "instance"
    assert "instance/" in (PROGETTO / ".gitignore").read_text().splitlines()


def test_debug_spento_e_solo_su_questo_computer(app, monkeypatch):
    avvio = {}
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.setattr(blog, "crea_app", lambda: app)
    monkeypatch.setattr(Flask, "run", lambda _app, **opzioni: avvio.update(opzioni))
    runpy.run_module("blog", run_name="__main__")
    assert avvio["debug"] is False
    assert avvio["host"] == "127.0.0.1"


def test_intestazioni_su_ogni_risposta(ospite):
    for indirizzo in ("/", "/accedi", "/scrivi", "/boh", "/static/stile.css"):
        intestazioni = ospite.apri(indirizzo).headers
        assert intestazioni["Content-Security-Policy"] == (
            "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
        )
        assert intestazioni["X-Content-Type-Options"] == "nosniff"
        assert intestazioni["Referrer-Policy"] == "same-origin"


def test_pagine_senza_script_e_senza_siti_esterni(ospite, entrato):
    anna = entrato("anna")
    anna.scrivi()
    pagine = [anna.apri(i).text for i in ("/", "/articolo/1", "/miei", "/scrivi", "/modifica/1")]
    pagine += [ospite.apri(i).text for i in ("/", "/accedi", "/registrati", "/boh")]
    for pagina in pagine:
        assert not re.search(r"<script|<style|\sstyle=|\son\w+=|https?://", pagina)


def test_cookie_protetto(tmp_path, monkeypatch, ospite):
    cookie = ospite.apri("/accedi").headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Secure" not in cookie

    monkeypatch.setenv("BLOG_HTTPS", "1")
    online = crea_app(str(tmp_path / "online")).test_client().get("/accedi", base_url="https://localhost")
    assert "Secure" in online.headers["Set-Cookie"]
    assert "Strict-Transport-Security" in online.headers


def test_pagine_non_salvate_dal_browser(ospite):
    assert ospite.apri("/").headers["Cache-Control"] == "no-store"


def test_database_rovinato_non_viene_sovrascritto(tmp_path):
    (tmp_path / "blog.sqlite3").write_text("[{ rovinato")
    with pytest.raises(sqlite3.DatabaseError):
        crea_app(str(tmp_path))
    assert (tmp_path / "blog.sqlite3").read_text() == "[{ rovinato"
