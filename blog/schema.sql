-- NOCASE: "Anna" e "anna" sono lo stesso nome, quindi nessuno può spacciarsi per un altro.
CREATE TABLE IF NOT EXISTS utenti (
    id       INTEGER PRIMARY KEY,
    nome     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password TEXT NOT NULL            -- hash scrypt con il suo sale, mai la password
);

CREATE TABLE IF NOT EXISTS articoli (
    id            INTEGER PRIMARY KEY,
    autore_id     INTEGER NOT NULL REFERENCES utenti (id),
    titolo        TEXT NOT NULL,
    contenuto     TEXT NOT NULL,
    creato_il     TEXT NOT NULL,      -- data e ora UTC in formato ISO
    modificato_il TEXT
);

-- Del gettone di sessione si salva solo l'impronta: chi legge il database non può usarla per entrare.
CREATE TABLE IF NOT EXISTS sessioni (
    impronta  TEXT PRIMARY KEY,
    utente_id INTEGER NOT NULL REFERENCES utenti (id),
    scade_il  INTEGER NOT NULL        -- secondi dal 1970
);

-- Accessi falliti negli ultimi 15 minuti.
CREATE TABLE IF NOT EXISTS tentativi (
    indirizzo TEXT NOT NULL,
    nome      TEXT NOT NULL COLLATE NOCASE,
    quando    INTEGER NOT NULL        -- secondi dal 1970
);
