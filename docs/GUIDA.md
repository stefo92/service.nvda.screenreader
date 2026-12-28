# Kodi con NVDA: guida

Questo add-on fa leggere Kodi a NVDA, in voce e in braille, con la voce e le impostazioni che usi già.

## Che cosa serve

- Windows a 64 bit
- Kodi a 64 bit, versione 19 o successiva (provato con la 21.3)
- NVDA in funzione

## Installazione

1. Estrai tutto il contenuto del file ZIP in una cartella.
2. Chiudi Kodi, se è aperto.
3. Nella cartella estratta premi Invio su `Installa.cmd`. Se Windows mostra un avviso di sicurezza, scegli "Ulteriori informazioni" e poi "Esegui comunque".
4. Segui i messaggi. Alla fine puoi avviare Kodi: sentirai "Kodi è pronto".

Per togliere l'add-on usa `Disinstalla.cmd`. Per aggiornarlo, ripeti l'installazione con la nuova versione: le tue impostazioni restano.

## Come muoversi in Kodi

- **Frecce**: ti sposti tra gli elementi
- **Invio**: apri o attivi
- **Backspace**: torni indietro
- **C**: menu contestuale dell'elemento
- **I**: informazioni sull'elemento
- **Spazio**: pausa e ripresa durante la riproduzione
- **X**: interrompi la riproduzione
- **M**: controlli di riproduzione, durante un video

Nei video alcune viste dispongono gli elementi in orizzontale: se Su e Giù non dicono nulla, prova Destra e Sinistra. Per avere sempre un elenco verticale premi Sinistra dal primo elemento, scegli il tipo di vista e imposta "Elenco".

## Guida TV

Nella guida dei programmi, a griglia:

- **Su e Giù**: cambi canale. Senti il canale, poi il programma.
- **Destra e Sinistra**: ti sposti tra gli orari dello stesso canale. "Adesso" indica il programma in onda; la data viene letta quando cambia giorno.
- **Ctrl+F3**: tutti i dettagli del programma, trama compresa.
- **Invio**: scheda del programma, con il pulsante per guardare il canale.

Mentre guardi un canale, premi **I** per sentire il programma in onda, la trama e il programma successivo.

Se premendo Destra o Sinistra non senti nulla, premi di nuovo: i programmi lunghi occupano più passi. Sui canali senza guida senti "Nessuna informazione disponibile".

## Riordinare i canali TV

Una volta sola, permetti a Kodi di cambiare l'ordine:

1. Apri Impostazioni, **PVR e Live TV**, categoria **Canali**.
2. Disattiva **Usa ordine canali dai backend**. Se non c'è, scendi in fondo all'elenco delle categorie fino a "Livello delle impostazioni" e premi Invio finché senti "Esperto".

Poi sposta i canali:

1. Nella stessa categoria apri **Gestisci canali** e premi Destra per andare all'elenco.
2. Vai sul canale, premi **C** (menu contestuale) e scegli **Sposta**. Senti "selezionato".
3. Premi **Su** o **Giù** fino alla posizione voluta: la senti a ogni passo.
4. Premi **Invio** per lasciare il canale lì. Ripeti per gli altri.
5. Premi Sinistra per tornare ai pulsanti e scegli **OK** per salvare.

## World Live TV

In "Personalizza Liste WLTV", dalla lista premi Destra per i pulsanti: Sposta su, Sposta giù, Scegli liste o gruppi, Seleziona tutti i gruppi, Elimina, Aggiorna la lista. Su un pulsante, Su e Giù cambiano la lista a cui si riferisce. Spostano le tue liste, non i singoli canali.

## Scorciatoie dell'add-on

| Tasti | Funzione |
|---|---|
| Ctrl+F1 | Elenco delle scorciatoie |
| Ctrl+F2 | Ripete la finestra e l'elemento attuale |
| Ctrl+F3 | Dettagli dell'elemento: trama, anno, durata |
| Ctrl+F5 | Legge tutta la finestra |
| Ctrl+F6 | Stato della riproduzione: titolo, tempo, volume |
| Ctrl+F7 | Interrompe la voce |
| Ctrl+F8 | Disattiva o riattiva la voce dell'add-on |
| Ctrl+F9 | Impostazioni dell'add-on |

Su alcuni portatili devi premere anche Fn. Come sempre con NVDA, anche il solo tasto Ctrl interrompe la voce.

## Impostazioni

Con Ctrl+F9 scegli che cosa ascoltare: tipo degli elementi, posizione negli elenchi, descrizioni, caratteri digitati, annunci sulla riproduzione, braille. Puoi anche far leggere i dettagli da soli, dopo qualche secondo su un elemento.

## Limiti noti

- **Notifiche a comparsa**: senti "Notifica", ma non il testo. Kodi non lo rende leggibile agli add-on.
- **Inserimento di numeri**: in quella finestra le scorciatoie dell'add-on non funzionano.
- **Menu di spegnimento**: qualunque scorciatoia dell'add-on lo chiude.
- **Altre skin**: l'add-on è pensato per Estuary, la skin predefinita. Con le altre alcuni elementi possono essere letti in modo incompleto.
- **Kodi in secondo piano**: l'add-on tace di proposito e riprende quando torni alla finestra di Kodi.

## Se Kodi non parla

1. Controlla che NVDA sia in funzione. Non serve riavviare Kodi: il collegamento riprende da solo.
2. Premi Ctrl+F8: la voce dell'add-on potrebbe essere disattivata.
3. Chiudi Kodi e ripeti l'installazione.
4. Se non basta, cerca `service.nvda.screenreader` nel file `%APPDATA%\Kodi\kodi.log`: lì sono scritti gli errori.
