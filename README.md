# Blog Sicuro

Un piccolo blog in Python e Flask: ci si registra, si accede, si scrive e si modificano i propri articoli.

È il rifacimento del mio primo blog. Quello funzionava, ma salvava le password in chiaro, e chiunque avesse letto il codice poteva entrare come amministratore. Questo fa le stesse cose e mostra che cosa è cambiato: **[PRIMA-E-DOPO.md](PRIMA-E-DOPO.md)** elenca ogni difetto, cosa poteva succedere, come è stato corretto e quale test lo dimostra.

![La pagina iniziale con gli articoli di prova](docs/home.webp)

Nel vecchio blog questo codice sarebbe partito nel browser di chi legge. Qui resta testo:

![Un articolo che contiene uno script: si legge, ma non parte](docs/articolo.webp)

## In English

Blog Sicuro ("Safe Blog") is a small blog built with Python, Flask and SQLite.
It is a rewrite of my first blog, which stored passwords in plain text.
Users can register, log in, write articles and edit only their own.
Passwords are hashed with scrypt; login attempts are limited.
Sessions live in the database, so logging out really ends them.
Every POST needs a CSRF token, and pages use no JavaScript at all.
The Content Security Policy has no exceptions.
PRIMA-E-DOPO.md lists each flaw of the old blog and the test that proves the fix.
Start it with `python -m blog`; run the tests with `python -m pytest`.
The code was written with an AI assistant, as explained below.

## Avvio

Serve Python 3.12 o più recente. La prima volta, dalla cartella del progetto (Windows):

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Poi basta un comando, e il blog è su <http://127.0.0.1:8092>:

```
.venv\Scripts\python -m blog
```

Su Linux e macOS si scrive `.venv/bin/python` al posto di `.venv\Scripts\python`.

Al primo avvio il blog è vuoto. Per avere due autori e quattro articoli **inventati**, con password casuali mostrate una sola volta nel terminale:

```
.venv\Scripts\python -m blog.dati_prova
```

Database e chiave segreta nascono nella cartella `instance/`, che Git ignora. Per ricominciare da capo basta fermare il blog e cancellarla.

| Variabile d'ambiente | A cosa serve |
|---|---|
| `PORT` | Cambia la porta (di solito 8092) |
| `BLOG_CHIAVE_SEGRETA` | Chiave che firma i cookie, almeno 32 caratteri. Se manca, il blog ne crea una casuale |
| `BLOG_HTTPS` | Con `1` il cookie viaggia solo su HTTPS |

## Test

```
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

Sono 47 e girano in meno di un minuto. GitHub li rifà a ogni modifica su Linux, con Python 3.12 e 3.15 (`.github/workflows/test.yml`). In locale sono stati provati su Windows 11, con Python 3.13 e 3.15.

## Com'è fatto

| File | Cosa contiene |
|---|---|
| `blog/__init__.py` | Crea l'applicazione: impostazioni, chiave segreta, pagine di errore |
| `blog/accesso.py` | Registrazione, accesso, uscita |
| `blog/articoli.py` | Home, lettura, scrittura, modifica |
| `blog/sicurezza.py` | Sessione, CSRF, limite ai tentativi, intestazioni |
| `blog/archivio.py`, `schema.sql` | Collegamento a SQLite e tabelle |
| `blog/dati_prova.py` | Autori e articoli inventati per provarlo |
| `blog/templates/`, `static/` | Pagine e stile |

L'unica dipendenza è Flask. L'hash delle password usa Werkzeug, che arriva con Flask.

## Limiti

- **Per metterlo online manca un pezzo.** `python -m blog` usa il server di sviluppo di Flask, adatto a provarlo sul proprio computer. In rete servono un server WSGI e HTTPS. Dietro un proxy va configurato anche `ProxyFix`, altrimenti tutti i visitatori hanno lo stesso indirizzo e il limite ai tentativi li blocca insieme.
- **Il limite ai tentativi conta per indirizzo di rete.** Rallenta chi prova da un computer solo, non un attacco da migliaia di indirizzi.
- **La registrazione è libera e senza limite.** Per un sito pubblico servirebbe un freno anche lì.
- **I nomi degli utenti non sono segreti.** Compaiono sotto gli articoli, e la registrazione deve dire se un nome è già preso. La pagina di accesso, invece, risponde allo stesso modo che il nome esista o no.
- **La sessione dura 12 ore anche mentre si scrive.** Se finisce prima di pubblicare bisogna rientrare, e il testo non inviato può andare perso.
- **Le password troppo comuni non vengono riconosciute**: si controlla solo che siano lunghe almeno 12 caratteri.
- **Non si recupera la password e non si cancella un articolo.** Mancavano anche nel primo blog.

## Uso delle AI

Codice, test, stile e testi di questa versione sono stati scritti con Claude Code, un assistente AI, partendo da un contratto con funzioni e regole deciso prima.

Che cosa è stato controllato:

- i difetti di PRIMA-E-DOPO.md sono stati riprodotti facendo girare il vecchio codice con utenti e articoli inventati, tranne tre che si vedono leggendo il codice;
- i test sono stati eseguiti, e in una copia sono state rotte 45 regole, una alla volta: ogni volta almeno un test è fallito;
- registrazione, accesso, scrittura, modifica e tentativo di modificare l'articolo di un altro sono stati provati in un browser automatico, a misura di computer e di telefono.

Anche questi controlli li ha fatti l'assistente.

## Licenza

Codice con licenza [MIT](LICENSE). Il carattere Atkinson Hyperlegible Next ha la sua licenza, la SIL Open Font License, in `blog/static/atkinson-licenza.txt`. Autori e articoli di prova sono inventati.
