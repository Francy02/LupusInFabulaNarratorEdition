# Appunti di sviluppo

[English](DEVELOPMENT.md) · **Italiano**

Che cosa si può fare con il codice: vedi [LICENSE](../LICENSE).

- **Avvio in casa (Windows):** doppio clic su `avvia.bat`, poi tutti aprono dal telefono l'indirizzo che appare (stesso Wi-Fi). Altrove: `pip install -r requirements.txt`, poi `python server.py` (Python 3.12).
- **Provare da soli sul PC:** doppio clic su `prova-con-bot.bat`, poi crea un villaggio: entrano da soli 9 finti giocatori che giocano a caso. Per averne di più o di meno: `prova-con-bot.bat 14` (da 4 a 17). Funziona solo su quel computer.
- **Regole:** in `gioco.py`. Ogni villaggio nuovo parte dalla prima scelta di ogni regola; chi conduce può cambiarle nella stanza, sotto «Regole», e valgono finché quel villaggio resta aperto.
- **Ruoli segreti:** il ruolo di chi muore non si dice e non si mostra mai; tutti i ruoli si scoprono insieme, a partita finita. L'unica eccezione è il Medium: la notte dopo un rogo sa, lui solo, se il condannato era un lupo. La voce lo chiama anche se è morto, per non dare indizi.
- **Partenze pronte:** sono in `PARTENZE`, in `gioco.py`. Ognuna sceglie il mazzo e poche regole; le altre restano come le ha messe chi conduce. La spiegazione del narratore (`spiega_…`) si sente una volta sola per villaggio.
- **Classifica della serata:** `serata`, in `gioco.py`, segue il nome dei giocatori e vive quanto il villaggio. Le partite interrotte non contano.
- **Ricordo della partita:** [`public/ricordo.js`](../public/ricordo.js) dipinge l'immagine finale sul telefono, con lo stesso villaggio di `scena.js`. Non passa dal server.
- **I lupi si accordano indicando:** un tocco manda `indica`, che arriva solo al branco e non conferma niente. La conferma è `scegli`. Chi cambia idea la ritira.
- **Ballottaggio:** chi è al ballottaggio non vota (regola «Chi è al ballottaggio»). Se ci finiscono tutti i vivi votano loro, altrimenti la partita resterebbe ferma.
- **Chi è morto per ultimo vota per ultimo** (regola «Chi è morto per ultimo»): sono i morti dell'ultima notte o, se non è morto nessuno, chi è finito sul rogo. `in_fila()` dice chi sta ancora aspettando. «Procedi senza chi manca» salta prima gli altri e dà il turno a loro; la seconda volta chiude il voto. Al ballottaggio votano solo i vivi, quindi la regola non conta.
- **Voti in diretta:** con i voti palesi il server manda anche `voti` (chi ha votato chi), e `palline()`, in `public/app.js`, mette i votanti attorno al ritratto. Con i voti segreti partono solo i numeri.
- **Nomi e facce:** ognuno scrive il proprio nome e, se vuole, si scatta una foto. Chi la salta riceve una faccia a caso fra quelle in `public/img/ritratto-*.webp` (i personaggi delle carte più Anselmo e Melusina, i due narratori): non dice nulla sul ruolo.
- **Foto:** il telefono le rimpicciolisce prima di mandarle. Il server le tiene solo in memoria (`album`, in `server.py`), mai su disco né nelle copie della partita, e le butta quando il villaggio chiude. Dopo un riavvio ogni telefono rimanda la propria.

## Voce

- Le frasi sono in `voce/frasi.json`. Una frase può cominciare con il tono fra parentesi, per esempio `(ironico) …`: i toni sono in cima a `voce/registra.py`, e la parentesi non si legge né si dice.
- Il narratore non dice mai i nomi dei giocatori: si leggono sullo schermo, e così va bene qualsiasi nome. Per chi muore ci sono un annuncio (`alba_uno`, `alba_molti`, `eliminato`) e un saluto (`addio_notte`, `addio_molti`, `addio_rogo`), scelti a caso. Le coppie che si ripeterebbero o si contraddirebbero sono in `STONANO`, in `gioco.py`: dopo aver aggiunto una frase, conviene rileggerla accanto alle altre.
- **Narratore veloce:** ogni frase `chiave` può avere la versione corta `rapida_chiave`. Con la regola «Poche parole» il gioco usa quella, e se manca torna alla lunga.
- Dopo una modifica: `python voce/registra.py conta` dice quanto manca, `tutte` registra solo le frasi nuove, `solo apre_gufo-3` rifà quella indicata. Solo per registrare serve una chiave di ElevenLabs nel file `.env` (`ELEVENLABS_API_KEY=…`), che resta fuori dall'archivio; per giocare non serve. Finché una frase non è registrata il gioco non la usa.
- La voce cambia tono per gradi: `voce/carica.json` dice quanto è piena ogni registrazione (la misura `strumenti/livella.py`), e il gioco non accosta mai un grido a un sussurro.
- **Dopo aver registrato frasi nuove** va lanciato `python strumenti/livella.py voci nome-frase`.

## Musica, effetti, volumi

- I brani stanno in `public/musica/`, 2 o 3 per ogni momento (vedi `LEGGIMI.txt`). L'elenco `BRANI` in `strumenti/livella.py` dice da quale originale viene ognuno.
- Gli effetti sono in `public/suoni/`, ognuno in più varianti (`civetta-1`, `civetta-2`…): il gioco le mescola. Li calcola `strumenti/crea_effetti.py`. Quale suono accompagna quale momento: tabella `SUONI` in `public/app.js`.
- Nella stessa stanza voce, effetti e musica escono solo dal telefono di chi conduce; a distanza, da tutti. Se conduce qualcun altro, il suono passa a lui.
- Su iPhone un sito non può cambiare il volume, perciò quello giusto è scritto dentro i file. `python strumenti/livella.py` porta tutto allo stesso livello (voce -16 LUFS, musica -28, rumori lontani -31; gli effetti uno per uno nella tabella `SUONO`), `misura` controlla. Parte dagli originali `voce/originali/` e `musica-originali/`, che non sono in questo archivio.

## Carte

- Le carte le disegna [`public/carta3d.js`](../public/carta3d.js) in WebGL2. Ognuna ha quattro immagini: cornice, sfondo, figura e una mappa con rilievo, oro e lucidità.
- I disegni di partenza, le cornici vuote e gli stemmi stanno in `carte/`, fuori da questo archivio; qui ci sono le versioni pronte, in `public/img/`.
- Per una carta nuova: il disegno in `carte/disegni/`, una voce in `CARTE` (`strumenti/prepara_carte.py`) e una in `RUOLI` (`gioco.py`). Poi, nell'ordine: `prepara_carte.py` compone la carta, `prepara_3d.py` la divide in strati (nel file c'è scritto come procurarsi il modello che stima la profondità), `prepara_icone.py` fa ritratti, miniature e simboli.
- I narratori Anselmo e Melusina non hanno una carta: sono soltanto due delle facce che il gioco assegna a caso (`SOLO_FACCIA` in `strumenti/prepara_carte.py`).

## Scene dei ruoli

Ogni ruolo ha un medaglione in [`public/riti.js`](../public/riti.js), disegnato dal telefono senza immagini. Il villaggio è in [`public/scena.js`](../public/scena.js). Attorno alla carta volano figure d'oro diverse per ruolo ma uguali per luce e colore, così chi siede accanto non capisce niente. Se il dispositivo ha le animazioni disattivate nelle impostazioni, le scene restano ferme.

## Server

- `render.yaml` è pronto per Render. Le partite vivono nella memoria del server e, in copia cifrata, su tutti i telefoni (`salvataggio.py`). La variabile `SEGRETO` cifra le copie; in casa se ne crea una da sola nel file `.segreto`.
- **File pesanti da GitHub Pages.** Su Render il server chiede al sito GitHub Pages del proprio archivio il file `public/impronte.json`, e manda i telefoni a prendere da lì solo i file identici ai suoi. Se Pages non risponde, o un telefono non lo raggiunge, arriva tutto dal server, come in casa. Vale per immagini, audio, caratteri, programmi e stili. **Dopo aver cambiato qualsiasi file in `public/` va lanciato `python strumenti/impronte.py`.** La variabile `DEPOSITO` indica un altro indirizzo; lasciata vuota, spegne tutto questo.
- **Limiti.** Al massimo 80 villaggi aperti insieme (variabile `VILLAGGI`), 15 nuovi all'ora e 100 collegamenti per ogni indirizzo, 1500 collegamenti in tutto. Chi si collega e dopo un minuto non è entrato in nessun villaggio viene staccato.
- **Traffico.** Il primo messaggio porta a un telefono lo stato intero (`stato`), i seguenti solo ciò che è cambiato (`cambia`); se non cambia niente non parte niente. Le copie cifrate vanno a tutti a ogni nuova fase, e fra una fase e l'altra a chi conduce e a un altro. Una partita in dieci pesa circa 3 MB con le foto, 1,5 senza. Ogni indirizzo può ricevere al massimo 200 MB al giorno (variabile `BYTE_AL_GIORNO`): oltre, i file arrivano da GitHub Pages e il resto si ferma fino al giorno dopo.
- **Difese.** Solo le pagine del sito possono aprire il collegamento. La pagina esegue solo i nostri programmi: quelli che arrivano da Pages hanno l'impronta scritta accanto (`integrity`). Chi prova codici di villaggio a caso viene fermato dopo 40 errori in dieci minuti.
- **Gioco a distanza** (`public/radio.js`, regola `dove`). La voce va da un telefono all'altro con WebRTC e non passa dal server, che inoltra i messaggi con cui i telefoni si trovano (`segnale`) e dice chi ha la parola (`parla`, `puo_parlare` in `gioco.py`). Chi non può parlare non si sente nemmeno se bara: sono gli altri telefoni a tenere chiusa la sua voce. Il microfono funziona solo su `https` o su `localhost`.
- **Reti difficili.** Due telefoni si trovano da soli quasi sempre, ma certe reti di cellulare non lo permettono. Con una chiave TURN di Cloudflare nelle variabili `TURN_ID` e `TURN_CHIAVE` in quei casi la voce passa, cifrata, da un loro server. È facoltativo, e oltre una certa quantità si paga: guarda prima le loro condizioni.
- **Le pagine per i motori di ricerca** (`index.html`, `en/`, `regole/`, `sitemap.xml`) le scrive `python strumenti/presentazione.py`, con i ruoli e le regole presi da `gioco.py`: non si correggono a mano. Il gioco vero non si fa indicizzare, così i motori di ricerca non lo svegliano. Il file `google232e7c08596051eb.html` dice a Google di chi è il sito: non va tolto.
- **Sonno.** Se nessuno tocca niente per 40 minuti fra una partita e l'altra, o per due ore durante una partita, i telefoni si staccano: così un server gratuito può dormire. Un tocco risveglia tutto.
- Se cade chi conduce, la partita si ferma finché non torna o finché un altro tocca «Conduci tu». Chi conduce può anche terminarla quando vuole, con due conferme.
- Il server scrive nell'indirizzo di ogni file la sua impronta, e i telefoni lo tengono finché non cambia.

## Prove

- `python prove/test_gioco.py`: le regole, le voci, la rete, i salvataggi e 400 partite casuali. Con il nome di un gruppo, per esempio `Rete` o `Suoni`, fa solo quello.
- `python prove/prova_riavvio.py`: uccide davvero il server a metà partita e controlla che tutto torni.
- `python prove/amici.py CODICE 9`: fa entrare dei finti giocatori in una stanza.
