"""Registrazione, accesso, uscita e sessione."""

import time
from concurrent.futures import ThreadPoolExecutor

from werkzeug.security import check_password_hash

from blog import crea_app
from blog.sicurezza import DURATA_SESSIONE

from .conftest import PASSWORD, Visitatore


def test_registrazione_accesso_e_uscita(ospite):
    assert ospite.registra("anna").location == "/accedi"
    assert ospite.accedi("anna").location == "/"
    assert "Esci (anna)" in ospite.apri("/").text

    ospite.esci()
    pagina = ospite.apri("/").text
    assert "Sei uscito." in pagina
    assert "Esci (anna)" not in pagina


def test_password_salvata_solo_come_hash(tmp_path):
    app = crea_app(str(tmp_path))  # con le impostazioni vere, non quelle leggere dei test
    Visitatore(app).registra("anna")
    contenuto = (tmp_path / "blog.sqlite3").read_bytes()
    assert PASSWORD.encode() not in contenuto
    assert b"scrypt:32768:8:3$" in contenuto


def test_stessa_password_hash_diversi(ospite, leggi_db):
    ospite.registra("anna")
    ospite.registra("bruno")
    anna, bruno = leggi_db("SELECT password FROM utenti")
    assert anna != bruno


def test_password_corta_rifiutata(ospite, leggi_db):
    risposta = ospite.registra("anna", "undicicarat")
    assert risposta.status_code == 400
    assert "almeno 12 caratteri" in risposta.text
    assert leggi_db("SELECT * FROM utenti") == []


def test_password_diverse_rifiutate(ospite, leggi_db):
    risposta = ospite.registra("anna", PASSWORD, "un'altra password")
    assert "non coincidono" in risposta.text
    assert leggi_db("SELECT * FROM utenti") == []


def test_nome_non_valido_rifiutato(ospite, leggi_db):
    for nome in ("ab", "a" * 31, "anna rossi", "аnna", "<b>anna</b>"):  # la quarta ha una "a" cirillica
        assert ospite.registra(nome).status_code == 400
    assert leggi_db("SELECT * FROM utenti") == []


def test_nome_unico_senza_badare_alle_maiuscole(ospite, leggi_db):
    ospite.registra("Anna")
    risposta = ospite.registra("anna")
    assert risposta.status_code == 400
    assert "già in uso" in risposta.text
    assert len(leggi_db("SELECT * FROM utenti")) == 1


def test_registrazioni_insieme_non_si_perdono(app, leggi_db):
    with ThreadPoolExecutor(8) as insieme:
        list(insieme.map(lambda n: Visitatore(app).registra(f"utente{n}"), range(8)))
    assert len(leggi_db("SELECT * FROM utenti")) == 8


def test_si_chiede_solo_nome_e_password(ospite, leggi_db):
    assert "email" not in ospite.apri("/registrati").text.lower()
    colonne = [colonna["name"] for colonna in leggi_db("PRAGMA table_info(utenti)")]
    assert colonne == ["id", "nome", "password"]


def test_accesso_sbagliato_non_dice_se_il_nome_esiste(ospite):
    ospite.registra("anna")
    nome_giusto = ospite.accedi("anna", "password sbagliata")
    nome_inventato = ospite.accedi("nessuno", "password sbagliata")
    assert nome_giusto.status_code == nome_inventato.status_code == 401
    assert "Nome o password sbagliati." in nome_giusto.text
    assert "Nome o password sbagliati." in nome_inventato.text


def test_nome_inventato_costa_lo_stesso_calcolo(ospite, monkeypatch):
    # Se per i nomi inventati si saltasse scrypt, la risposta più veloce direbbe quali esistono.
    controllati = []

    def spia(salvato, password):
        controllati.append(salvato.split("$")[0])
        return check_password_hash(salvato, password)

    monkeypatch.setattr("blog.accesso.check_password_hash", spia)
    ospite.registra("anna")
    ospite.accedi("anna", "password sbagliata")
    ospite.accedi("nessuno", "password sbagliata")
    assert controllati == ["scrypt:1024:8:1"] * 2


def test_troppi_tentativi_bloccati(ospite, monkeypatch):
    ospite.registra("anna")
    for _ in range(5):
        assert ospite.accedi("anna", "password sbagliata").status_code == 401

    bloccato = ospite.accedi("anna")  # la password è giusta, ma è troppo tardi
    assert bloccato.status_code == 429
    assert bloccato.headers["Retry-After"] == "900"

    fra_un_quarto_d_ora = time.time() + 15 * 60 + 1
    monkeypatch.setattr("blog.sicurezza.time.time", lambda: fra_un_quarto_d_ora)
    assert ospite.accedi("anna").status_code == 302


def test_il_limite_non_si_aggira(ospite):
    ospite.registra("anna")
    ospite.registra("bruno")
    for nome in ("anna", "Anna", "ANNA", " anna "):  # per il blog sono la stessa persona
        assert ospite.accedi(nome, "password sbagliata").status_code == 401
    assert ospite.accedi("bruno").status_code == 302  # entrare col proprio account non azzera gli altri
    assert ospite.accedi("anna", "password sbagliata").status_code == 401
    ospite.client.environ_base["HTTP_X_FORWARDED_FOR"] = "203.0.113.9"  # indirizzo finto
    assert ospite.accedi("anna").status_code == 429


def test_tentativi_insieme_non_superano_il_limite(app):
    with ThreadPoolExecutor(10) as insieme:
        risposte = insieme.map(lambda _: Visitatore(app).accedi("anna", "password sbagliata"), range(10))
        esiti = sorted(risposta.status_code for risposta in risposte)
    assert esiti == [401] * 5 + [429] * 5


def test_tanti_nomi_dallo_stesso_indirizzo_bloccati(ospite):
    esiti = [ospite.accedi(f"nome{n}", "password comune").status_code for n in range(21)]
    assert esiti == [401] * 20 + [429]


def test_accesso_riuscito_azzera_i_tentativi(ospite):
    ospite.registra("anna")
    for _ in range(2):
        for _ in range(4):
            ospite.accedi("anna", "password sbagliata")
        assert ospite.accedi("anna").status_code == 302


def test_sessione_nuova_a_ogni_accesso(ospite, leggi_db):
    ospite.registra("anna")
    with ospite.client.session_transaction() as sessione:
        sessione["prima"] = "messo da un altro"
        csrf_prima = sessione["csrf"]
    ospite.accedi("anna")
    with ospite.client.session_transaction() as sessione:
        assert "prima" not in sessione
        assert sessione.get("csrf") != csrf_prima
        primo_gettone = sessione["gettone"]
    ospite.accedi("anna")
    with ospite.client.session_transaction() as sessione:
        assert sessione["gettone"] != primo_gettone
    assert len(leggi_db("SELECT * FROM sessioni")) == 1  # la sessione di prima non vale più


def test_gettone_mai_in_chiaro_nel_database(entrato, leggi_db):
    with entrato("anna").client.session_transaction() as sessione:
        gettone = sessione["gettone"]
    assert gettone not in str(leggi_db("SELECT * FROM sessioni"))


def test_cookie_copiato_non_vale_dopo_l_uscita(app, entrato):
    anna = entrato("anna")
    ladro = Visitatore(app)
    ladro.client.set_cookie("session", anna.client.get_cookie("session").value)
    assert ladro.apri("/miei").status_code == 200
    anna.esci()
    assert ladro.apri("/miei").location == "/accedi"


def test_sessione_scade(entrato, monkeypatch):
    anna = entrato("anna")
    dopo = time.time() + DURATA_SESSIONE + 1
    monkeypatch.setattr("blog.sicurezza.time.time", lambda: dopo)
    assert anna.apri("/miei").location == "/accedi"
