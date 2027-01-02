# Development notes

**English** · [Italiano](SVILUPPO.md)

What you may do with the code: see [LICENSE](../LICENSE). Names, comments and messages in the code are in Italian.

- **Start it at home (Windows):** double-click `avvia.bat`, then everybody opens the address that appears (same Wi-Fi). Elsewhere: `pip install -r requirements.txt`, then `python server.py` (Python 3.12).
- **Try it alone:** double-click `prova-con-bot.bat`, then create a village: 9 made-up players come in and play at random. For more or fewer: `prova-con-bot.bat 14` (from 4 to 17). It works on that computer only.
- **Rules:** in `gioco.py`. A new village starts from the first choice of every rule; the host can change them in the room, under "Regole", and they last as long as that village stays open.
- **Secret roles:** the role of a dead player is never said and never shown; all of them are revealed together, when the game is over. The only exception is the Medium: the night after somebody is burnt, they alone know if it was a wolf. The voice calls them even when they are dead, so as not to give hints.
- **Ready-made starts:** they are in `PARTENZE`, in `gioco.py`. Each one sets the deck and a few rules; the others stay as the host left them. The explanation of the narrator (`spiega_…`) is heard only once in a village.
- **Ranking of the evening:** `serata`, in `gioco.py`, follows the names of the players and lasts as long as the village. Games that were stopped do not count.
- **Keepsake of the game:** [`public/ricordo.js`](../public/ricordo.js) paints the final picture on the phone, with the same village of `scena.js`. It does not go through the server.
- **The wolves agree by pointing:** a touch sends `indica`, which reaches only the pack, without a confirmation. The confirmation is `scegli`. Whoever changes their mind withdraws it.
- **Runoff:** who is in the runoff does not vote. If all the living are in it they do vote, otherwise the game would be stuck.
- **Whoever died last votes last** (rule "Chi è morto per ultimo"): they are the dead of the last night or, if nobody died, whoever was burnt. `in_fila()` says who is still waiting. "Procedi senza chi manca" first skips the others and gives them the turn; the second time it closes the vote. In the runoff only the living vote, so the rule does not apply.
- **Live votes:** when votes are open the server also sends `voti` (who voted for whom), and `palline()`, in `public/app.js`, puts the voters around the portrait. With secret votes it sends only the numbers.
- **Names and faces:** everybody writes their name and, if they like, takes a photo. Those who skip it get one of the faces in `public/img/ritratto-*.webp` by chance (the characters of the cards, plus Anselmo and Melusina, the two narrators): it says nothing about the role.
- **Photos:** the phone makes them small before sending. The server keeps them in memory only (`album`, in `server.py`), never on a disk or in the copies of the game, and throws them away when the village closes. After a restart each phone sends its own again.

## Voice

- The lines are in `voce/frasi.json`. A line can begin with its tone in brackets, such as `(ironico) …`: the tones are at the top of `voce/registra.py`, and what is in brackets is neither shown nor said.
- The narrator never says the names of the players, so any name works. For the dead there are an announcement (`alba_uno`, `alba_molti`, `eliminato`) and a farewell (`addio_notte`, `addio_molti`, `addio_rogo`), chosen at random. Pairs that would repeat or contradict each other are in `STONANO`, in `gioco.py`: after adding a line, read it again next to the others.
- **Quick narrator:** each line `key` can have a short version, `rapida_key`. With the rule "Poche parole" the game uses that one, and goes back to the long one if it is missing.
- After a change, `python voce/registra.py conta` says what is missing, `tutte` records only the new lines, `solo apre_gufo-3` records that one again. Only recording needs a key of ElevenLabs in the file `.env` (`ELEVENLABS_API_KEY=…`), which stays out of the repository; to play you do not need it. Until a line is recorded, the game does not use it.
- The voice changes tone by degrees: `voce/carica.json` says how full each recording is (`strumenti/livella.py` measures it), and the game never puts a shout next to a whisper.
- **After recording new lines**, run `python strumenti/livella.py voci line-name`.

## Music, effects, volumes

- The pieces are in `public/musica/`, two or three for each moment (see `LEGGIMI.txt`, in Italian). The list `BRANI` in `strumenti/livella.py` says which original each one comes from.
- The effects are in `public/suoni/`, each in several variants (`civetta-1`, `civetta-2`…) that the game shuffles. They are computed by `strumenti/crea_effetti.py`. Which sound goes with which moment: table `SUONI` in `public/app.js`.
- In the same room voice, effects and music come only from the phone of the host; far apart, from every phone. If somebody else becomes the host, the sound moves to them.
- On iPhone a site cannot change the volume, so the right one is written inside the files. `python strumenti/livella.py` brings everything to the same level (voice -16 LUFS, music -28, distant noises -31; the effects one by one in the table `SUONO`), and `misura` checks. It starts from the originals `voce/originali/` and `musica-originali/`, which are not in this repository.

## Cards

- The cards are drawn by [`public/carta3d.js`](../public/carta3d.js) in WebGL2. Each one has four pictures: frame, background, figure, and a map with relief, gold and shine.
- The starting drawings, the empty frames and the emblems are in `carte/`, out of this repository; here you find the finished versions, in `public/img/`.
- For a new card: the drawing in `carte/disegni/`, a line in `CARTE` (`strumenti/prepara_carte.py`) and one in `RUOLI` (`gioco.py`), then, in this order: `prepara_carte.py` puts the card together, `prepara_3d.py` splits it into layers (the file says how to get the model that estimates the depth), `prepara_icone.py` makes portraits, thumbnails and symbols.
- The narrators Anselmo and Melusina have no card: they are only two of the faces that the game gives by chance (`SOLO_FACCIA` in `strumenti/prepara_carte.py`).

## Scenes of the roles

Every role has a medallion in [`public/riti.js`](../public/riti.js), drawn by the phone without pictures. The village is in [`public/scena.js`](../public/scena.js). Around the card fly golden figures, different for each role but equal in light and colour, so those who sit next to you understand nothing. If the device asks for less motion, the scenes stay still.

## Server

- `render.yaml` is ready for Render. The games live in the memory of the server and, encrypted, on every phone (`salvataggio.py`). The variable `SEGRETO` encrypts the copies; at home one is made by itself in the file `.segreto`.
- **Heavy files from GitHub Pages.** On Render the server asks the GitHub Pages of its own repository for `public/impronte.json`, and lets the phones take from there only the files that are identical to its own. If Pages does not answer, or a phone cannot reach it, everything comes from the server, as at home. It works for pictures, audio, fonts, programs and styles. **After changing any file in `public/`, run `python strumenti/impronte.py`.** The variable `DEPOSITO` sets another address, and leaving it empty turns this off.
- **Limits.** At most 80 villages open together (variable `VILLAGGI`), 15 new ones per hour and 100 connections for each address, 1500 connections in all. Whoever connects and has not entered a village after a minute is disconnected.
- **Traffic.** The first message gives a phone the whole state (`stato`), the next ones only what changed (`cambia`); when nothing changes, nothing is sent. The encrypted copies go to everybody at every new phase, and between phases to the host and one more. A game with ten players weighs about 3 MB with photos, 1.5 without. Each address can receive at most 200 MB per day (variable `BYTE_AL_GIORNO`): beyond that, files come from GitHub Pages and the rest stops until the next day.
- **Defences.** Only the pages of the site can open the connection. The page runs only our programs: those that come from Pages have their hash next to them (`integrity`). Who tries village codes at random is stopped after 40 mistakes in ten minutes.
- **Playing far apart** (`public/radio.js`, rule `dove`). Voices go from phone to phone with WebRTC and never through the server, which forwards the messages that let phones find each other (`segnale`) and says who may be heard (`parla`, `puo_parlare` in `gioco.py`). Who may not talk is not heard even if they cheat: the other phones keep that voice closed. The microphone works only on `https` or `localhost`.
- **Difficult networks.** Two phones almost always find each other, but some mobile networks do not allow it. With a Cloudflare TURN key in the variables `TURN_ID` and `TURN_CHIAVE`, in those cases the voice goes, encrypted, through one of their servers. It is optional, and beyond a certain amount it costs money: read their terms first.
- **The pages for search engines** (`index.html`, `en/`, `regole/`, `sitemap.xml`) are written by `python strumenti/presentazione.py`, with the roles and the rules taken from `gioco.py`: do not edit them by hand. The real game asks not to be indexed, so search engines do not wake it up. The file `google232e7c08596051eb.html` tells Google whose site this is: do not remove it.
- **Sleep.** When nobody touches anything for 40 minutes between games, or two hours during one, the phones disconnect, so that a free server can sleep. One touch wakes everything up.
- If the host goes away, the game waits until they come back or somebody touches "Conduci tu". The host can also end it at any time, with two confirmations.
- The server writes in the address of each file its fingerprint, and the phones keep it until it changes.

## Tests

- `python prove/test_gioco.py`: the rules, the voice, the network, the copies, and 400 random games. With the name of a group, such as `Rete` or `Suoni`, it runs only that one.
- `python prove/prova_riavvio.py`: really kills the server in the middle of a game and checks that everything comes back.
- `python prove/amici.py CODE 9`: brings made-up players into a room.
