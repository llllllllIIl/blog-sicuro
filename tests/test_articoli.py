"""Lettura, scrittura e modifica degli articoli."""

import re


def test_scrivere_e_leggere(ospite, entrato):
    indirizzo = entrato("anna").scrivi("Il primo", "Prima riga.\r\n\r\nSecondo paragrafo.")
    pagina = ospite.apri(indirizzo).text
    assert "<h1>Il primo</h1>" in pagina
    assert "<p>Prima riga.</p>" in pagina
    assert "<p>Secondo paragrafo.</p>" in pagina
    assert "Il primo" in ospite.apri("/").text


def test_home_vuota_invita_a_scrivere(ospite):
    assert "Non c'è ancora nessun articolo." in ospite.apri("/").text


def test_home_dal_piu_recente_e_a_pagine(ospite, entrato):
    anna = entrato("anna")
    for numero in range(1, 12):
        anna.scrivi(f"Articolo-{numero:02}")
    prima, seconda = ospite.apri("/").text, ospite.apri("/?pagina=2").text
    assert prima.index("Articolo-11") < prima.index("Articolo-02")
    assert "Articolo-01" not in prima and "Meno recenti" in prima
    assert "Articolo-01" in seconda and "Meno recenti" not in seconda


def test_per_scrivere_bisogna_accedere(ospite):
    for indirizzo in ("/scrivi", "/miei", "/modifica/1"):
        assert ospite.apri(indirizzo).location == "/accedi"


def test_ogni_id_e_unico_nella_pagina(ospite, entrato):
    # Con due id uguali le etichette e il salto al contenuto portano all'elemento sbagliato.
    pagine = [entrato("anna").apri("/scrivi").text, ospite.apri("/registrati").text, ospite.apri("/accedi").text]
    for pagina in pagine:
        identificativi = re.findall(r'\sid="([^"]+)"', pagina)
        assert len(identificativi) == len(set(identificativi))


def test_articolo_incompleto_rifiutato_senza_perdere_il_testo(entrato, leggi_db):
    risposta = entrato("anna").invia("/scrivi", titolo=" ", contenuto="Testo già scritto")
    assert risposta.status_code == 400
    assert "Scrivi un titolo." in risposta.text
    assert "Testo già scritto" in risposta.text
    assert re.findall(r'id="(\w+)"[^>]*autofocus', risposta.text) == ["titolo"]  # il cursore va sull'errore
    assert leggi_db("SELECT * FROM articoli") == []


def test_doppio_clic_non_pubblica_due_volte(entrato, leggi_db):
    anna = entrato("anna")
    assert anna.scrivi("Uguale", "Uguale") == anna.scrivi("Uguale", "Uguale")
    assert len(leggi_db("SELECT * FROM articoli")) == 1
    entrato("bruno").scrivi("Uguale", "Uguale")  # un altro autore può scrivere le stesse parole
    assert len(leggi_db("SELECT * FROM articoli")) == 2


def test_testi_troppo_lunghi_rifiutati(entrato, leggi_db):
    anna = entrato("anna")
    assert anna.invia("/scrivi", titolo="x" * 121, contenuto="Testo").status_code == 400
    assert anna.invia("/scrivi", titolo="Titolo", contenuto="x" * 20_001).status_code == 400
    assert anna.invia("/scrivi", titolo="Titolo", contenuto="x" * 300_000).status_code == 413
    assert leggi_db("SELECT * FROM articoli") == []


def test_modificare_il_proprio_articolo(entrato):
    anna = entrato("anna")
    indirizzo = anna.scrivi("Prima", "Vecchio testo")
    assert "Vecchio testo" in anna.apri("/modifica/1").text
    assert anna.invia("/modifica/1", titolo="Dopo", contenuto="Nuovo testo").location == indirizzo
    pagina = anna.apri(indirizzo).text
    assert "<h1>Dopo</h1>" in pagina
    assert "Nuovo testo" in pagina and "Vecchio testo" not in pagina
    assert "Modificato il" in pagina


def test_non_si_modifica_l_articolo_di_un_altro(entrato, leggi_db):
    entrato("anna").scrivi("Di Anna", "Testo di Anna")
    bruno = entrato("bruno")
    assert "/modifica/1" not in bruno.apri("/articolo/1").text
    assert bruno.apri("/modifica/1").status_code == 403
    assert bruno.invia("/modifica/1", modulo="/scrivi", titolo="Preso", contenuto="Preso").status_code == 403
    assert leggi_db("SELECT titolo, contenuto FROM articoli") == [
        {"titolo": "Di Anna", "contenuto": "Testo di Anna"}
    ]


def test_modifica_conserva_autore_e_data(entrato, leggi_db):
    anna = entrato("anna")
    anna.scrivi()
    prima = leggi_db("SELECT autore_id, creato_il FROM articoli")
    anna.invia("/modifica/1", titolo="Nuovo", contenuto="Nuovo")
    assert leggi_db("SELECT autore_id, creato_il FROM articoli") == prima


def test_titoli_uguali_restano_articoli_diversi(ospite, entrato):
    anna = entrato("anna")
    primo, secondo = anna.scrivi("Rete", "Testo uno"), anna.scrivi("Rete", "Testo due")
    assert primo != secondo
    anna.invia("/modifica/2", titolo="Rete", contenuto="Testo due cambiato")
    assert "Testo uno" in ospite.apri(primo).text
    assert "Testo due cambiato" in ospite.apri(secondo).text


def test_cambiare_titolo_non_rompe_i_link(ospite, entrato):
    anna = entrato("anna")
    indirizzo = anna.scrivi("Titolo vecchio")
    anna.invia("/modifica/1", titolo="Titolo nuovo", contenuto="Testo")
    assert f'href="{indirizzo}"' in ospite.apri("/").text
    assert "Titolo nuovo" in ospite.apri(indirizzo).text


def test_indirizzi_sbagliati_danno_404(ospite, entrato):
    entrato("anna").scrivi()
    for indirizzo in ("/articolo/2", "/articolo/t", "/articolo/99999999999999999999", "/boh"):
        assert ospite.apri(indirizzo).status_code == 404
    for pagina in ("2", "99999999999999999999"):
        assert ospite.apri(f"/?pagina={pagina}").status_code == 404
    for pagina in ("0", "-1", "boh"):
        assert ospite.apri(f"/?pagina={pagina}").status_code == 200
