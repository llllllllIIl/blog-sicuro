# Prima e dopo

I difetti del primo blog, uno per uno. Sono stati riprodotti facendo girare il vecchio codice con dati inventati, tranne i numeri 2, 7 e 12, che si vedono leggendo il codice. Ognuno ha un test in questo progetto. Qui non compaiono dati, password o articoli del vecchio blog.

| | Difetto del primo blog | Che rischio era |
|---|---|---|
| 1 | Password salvate in chiaro | Furto di tutti gli account |
| 2 | Account nella cartella del codice | Password pubblicate insieme al progetto |
| 3 | Tentativi di accesso infiniti | Password indovinate a forza di prove |
| 4 | Password di un carattere | Password indovinate subito |
| 5 | Account in un file JSON | Account persi |
| 6 | «Anna» e «anna» diversi | Fingersi un altro |
| 7 | Email chiesta e mai usata | Dati personali esposti per niente |
| 8 | Chiave segreta scritta nel codice | Entrare da amministratore senza password |
| 9 | Nessuna protezione CSRF | Azioni fatte a nome di un altro |
| 10 | Sessione che non muore | Accesso anche dopo l'uscita |
| 11 | Chi modifica diventa autore | Articoli altrui presi |
| 12 | `debug` acceso | Comandi eseguiti sul server |
| 13 | HTML degli articoli eseguito | Codice nel browser di chi legge |
| 14 | Indirizzo ricopiato nella pagina di errore | Codice nel browser di chi apre un link |
| 15 | Nessuna intestazione di sicurezza | Meno difese nel browser |
| 16 | Articoli cercati per pezzo di nome | Si legge o si sovrascrive quello sbagliato |
| 17 | Nessun limite di dimensione | Disco riempito |
| 18 | Pagine che non tornavano | Link rotti e utenti bloccati |

## Account e password

### 1. Password salvate in chiaro

- **Com'era.** La registrazione scriveva la password così com'era in un file, e l'accesso la confrontava con `==`.
- **Cosa poteva succedere.** Chi leggeva quel file aveva tutte le password, comprese quelle che le persone usano uguali su altri siti.
- **Com'è adesso.** Si salva solo un hash calcolato con scrypt, diverso anche per due password uguali perché ognuno ha il suo sale. Il calcolo è lento apposta, così provare milioni di password costa.
- **Test.** `test_password_salvata_solo_come_hash`, `test_stessa_password_hash_diversi`

### 2. Account nella cartella del codice

- **Com'era.** Il file con gli account stava accanto al programma, e finiva su Git insieme al resto.
- **Cosa poteva succedere.** Pubblicare il progetto voleva dire pubblicare gli account. Cancellare il file dopo non basta, perché Git conserva la storia.
- **Com'è adesso.** Database e chiave stanno in `instance/`, che `.gitignore` esclude.
- **Test.** `test_dati_fuori_dal_codice`

### 3. Tentativi di accesso infiniti

- **Com'era.** Dopo una password sbagliata se ne poteva provare subito un'altra, senza fine. Nella prova il vecchio codice ne ha controllate 200 di fila senza fermarsi.
- **Cosa poteva succedere.** Un programma prova le password più comuni finché ne trova una giusta.
- **Com'è adesso.** Dallo stesso indirizzo si può sbagliare 5 volte su un nome e 20 volte in tutto, poi si aspettano 15 minuti. Il tentativo si conta prima di controllare la password, così tante richieste insieme non passano.
- **Test.** `test_troppi_tentativi_bloccati`, `test_tentativi_insieme_non_superano_il_limite`, `test_il_limite_non_si_aggira`, `test_tanti_nomi_dallo_stesso_indirizzo_bloccati`, `test_accesso_riuscito_azzera_i_tentativi`

### 4. Password di un carattere

- **Com'era.** Bastava che il campo non fosse vuoto.
- **Cosa poteva succedere.** Una password così si indovina in pochi tentativi.
- **Com'è adesso.** Servono almeno 12 caratteri. Non sono obbligatori simboli o maiuscole: conta la lunghezza.
- **Test.** `test_password_corta_rifiutata`

### 5. Account in un file JSON

- **Com'era.** Ogni registrazione rileggeva e riscriveva tutto il file. Se il file era rovinato, il programma lo trattava come vuoto.
- **Cosa poteva succedere.** Due persone che si registravano insieme potevano cancellarsi a vicenda. E con un file rovinato la registrazione successiva eliminava tutti gli account. Nella prova sono successe entrambe le cose.
- **Com'è adesso.** SQLite scrive dentro una transazione, quindi le registrazioni contemporanee restano tutte. Un database rovinato ferma l'avvio invece di essere sovrascritto.
- **Test.** `test_registrazioni_insieme_non_si_perdono`, `test_database_rovinato_non_viene_sovrascritto`

### 6. «Anna» e «anna» diversi

- **Com'era.** Il controllo sui nomi già usati distingueva maiuscole e minuscole.
- **Cosa poteva succedere.** Qualcuno poteva registrarsi con un nome quasi identico e farsi passare per un altro.
- **Com'è adesso.** Il database considera uguali i due nomi e rifiuta il secondo. Sono ammesse solo lettere senza accenti, cifre, `-` e `_`, perché in altri alfabeti ci sono lettere che a video sembrano le nostre.
- **Test.** `test_nome_unico_senza_badare_alle_maiuscole`, `test_nome_non_valido_rifiutato`

### 7. Email chiesta e mai usata

- **Com'era.** L'email era obbligatoria, ma serviva solo a controllare i doppioni.
- **Cosa poteva succedere.** Un dato personale in più da perdere, senza nessun vantaggio per chi lo dava.
- **Com'è adesso.** Si chiedono solo nome e password.
- **Test.** `test_si_chiede_solo_nome_e_password`

## Sessione e permessi

### 8. Chiave segreta scritta nel codice

- **Com'era.** La chiave che firma i cookie era fissa nel programma, e il cookie conteneva nome e ruolo.
- **Cosa poteva succedere.** Chi conosceva la chiave poteva fabbricarsi un cookie con scritto «amministratore» ed entrare senza password. Nella prova ha funzionato.
- **Com'è adesso.** La chiave è casuale, nasce al primo avvio fuori dal codice oppure arriva da una variabile d'ambiente. E anche con la chiave giusta non si entra: nel cookie c'è solo un gettone, di cui il database deve avere l'impronta.
- **Test.** `test_chiave_segreta_casuale_e_fuori_dal_codice`, `test_cookie_falso_non_fa_entrare`, `test_gettone_mai_in_chiaro_nel_database`

### 9. Nessuna protezione CSRF

- **Com'era.** I moduli accettavano qualsiasi richiesta con il cookie giusto, e per uscire bastava aprire un indirizzo.
- **Cosa poteva succedere.** Un altro sito poteva far partire richieste dal browser di chi era entrato: pubblicare un articolo o farlo uscire.
- **Com'è adesso.** Ogni POST deve riportare un token casuale legato alla sessione. Il controllo è uno solo per tutto il sito, quindi non si può dimenticare su una pagina nuova. Anche l'uscita è un POST, e il cookie ha `SameSite=Lax`.
- **Test.** `test_ogni_post_vuole_il_token_csrf`, `test_non_si_esce_con_un_link`, `test_cookie_protetto`

### 10. Sessione che non muore

- **Com'era.** All'accesso si aggiungevano dati alla sessione già presente, e all'uscita si cancellava solo il cookie del browser.
- **Cosa poteva succedere.** Un cookie copiato continuava a funzionare dopo l'uscita. E chi perdeva il ruolo di amministratore lo conservava finché teneva il cookie.
- **Com'è adesso.** A ogni accesso la sessione riparte da zero con un gettone nuovo, che dura al massimo 12 ore. All'uscita il gettone viene cancellato dal database. Le pagine non restano salvate nel browser.
- **Test.** `test_sessione_nuova_a_ogni_accesso`, `test_cookie_copiato_non_vale_dopo_l_uscita`, `test_sessione_scade`, `test_pagine_non_salvate_dal_browser`

### 11. Chi modifica diventa autore

- **Com'era.** Ogni amministratore poteva modificare qualsiasi articolo. Salvando, il suo nome prendeva il posto di quello dell'autore e la data di pubblicazione cambiava.
- **Cosa poteva succedere.** Un articolo cambiava testo e firma senza lasciare traccia.
- **Com'è adesso.** Ognuno modifica solo i propri articoli: per quelli degli altri la risposta è 403, anche se si costruisce la richiesta a mano. Autore e data di pubblicazione non cambiano mai, e la modifica ha una sua data.
- **Test.** `test_non_si_modifica_l_articolo_di_un_altro`, `test_modifica_conserva_autore_e_data`

## Pagine

### 12. `debug` acceso

- **Com'era.** Il programma partiva sempre con `debug=True`.
- **Cosa poteva succedere.** A ogni errore Flask mostra pezzi di codice e una console protetta solo da un PIN. In rete, chi la sblocca esegue comandi sul server.
- **Com'è adesso.** `debug` è spento anche se qualcuno imposta `FLASK_DEBUG`, e il blog risponde solo al proprio computer.
- **Test.** `test_debug_spento_e_solo_su_questo_computer`

### 13. HTML degli articoli eseguito

- **Com'era.** Il testo dell'articolo passava dal filtro `safe`, che dice a Jinja di non neutralizzare l'HTML.
- **Cosa poteva succedere.** Uno script scritto in un articolo partiva nel browser di chiunque lo leggesse.
- **Com'è adesso.** Il filtro non c'è più: l'HTML si legge come testo.
- **Test.** `test_html_negli_articoli_resta_testo`

### 14. Indirizzo ricopiato nella pagina di errore

- **Com'era.** «Articolo con slug … non trovato» riportava nella pagina un pezzo dell'indirizzo, senza neutralizzarlo.
- **Cosa poteva succedere.** Bastava mandare a qualcuno un link preparato per eseguire codice nel suo browser, anche senza un account sul blog.
- **Com'è adesso.** La pagina di errore ha un testo fisso e gli articoli si aprono solo con un numero.
- **Test.** `test_indirizzo_sbagliato_non_finisce_nella_pagina`

### 15. Nessuna intestazione di sicurezza

- **Com'era.** Nessuna istruzione al browser. Script e stili erano mescolati all'HTML, e i caratteri arrivavano dai server di Google.
- **Cosa poteva succedere.** Se una difesa cedeva, il browser non ne aveva una seconda. Il blog poteva essere nascosto dentro un'altra pagina per far cliccare a sorpresa. E Google riceveva l'indirizzo di rete di ogni visitatore.
- **Com'è adesso.** La Content Security Policy parte da «niente» e permette solo stile, carattere e immagini del sito, senza eccezioni. Le pagine non usano JavaScript e il carattere è dentro il progetto.
- **Test.** `test_intestazioni_su_ogni_risposta`, `test_pagine_senza_script_e_senza_siti_esterni`

### 16. Articoli cercati per pezzo di nome

- **Com'era.** Si apriva il primo file il cui nome *conteneva* il testo dell'indirizzo.
- **Cosa poteva succedere.** Bastava una lettera per aprire un articolo a caso. Con due titoli uguali il secondo non si poteva leggere, e modificandolo si sovrascriveva il primo.
- **Com'è adesso.** Ogni articolo ha un numero suo, e un indirizzo sbagliato dà 404.
- **Test.** `test_titoli_uguali_restano_articoli_diversi`, `test_indirizzi_sbagliati_danno_404`

### 17. Nessun limite di dimensione

- **Com'era.** Titolo e testo potevano avere qualsiasi lunghezza. Nella prova è stato accettato un articolo da 5 milioni di caratteri.
- **Cosa poteva succedere.** Tanti invii così potevano riempire il disco e rallentare la home, che caricava tutti gli articoli.
- **Com'è adesso.** Il titolo arriva a 120 caratteri, il testo a 20.000 e una richiesta a 256 KB. La home mostra 10 articoli per pagina.
- **Test.** `test_testi_troppo_lunghi_rifiutati`, `test_home_dal_piu_recente_e_a_pagine`

### 18. Pagine che non tornavano

Qui la sicurezza non c'entra, ma chi usava il blog se ne accorgeva.

| Com'era | Com'è adesso | Test |
|---|---|---|
| Cambiando il titolo, il link all'articolo si rompeva | L'indirizzo usa il numero e resta uguale | `test_cambiare_titolo_non_rompe_i_link` |
| Chi si registrava non poteva scrivere niente | Ogni utente scrive e modifica i propri articoli | `test_scrivere_e_leggere`, `test_modificare_il_proprio_articolo` |
| Dopo l'accesso la home invitava ancora ad accedere | Il menu mostra chi è entrato | `test_registrazione_accesso_e_uscita` |

## Che cosa non c'è più

- **Il ruolo di amministratore.** Ognuno gestisce i propri articoli, quindi non serve.
- **Gli articoli «speciali».** Li sceglieva l'amministratore; con tutti che scrivono, ognuno avrebbe messo in evidenza il proprio.
- **L'occhio per mostrare la password.** Richiedeva JavaScript.
