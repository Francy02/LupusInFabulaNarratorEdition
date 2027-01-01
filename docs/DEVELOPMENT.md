# Development notes

**English** · [Italiano](SVILUPPO.md)

What you may do with the code: see [LICENSE](../LICENSE). Names, comments and messages in the code are in Italian.

- **Start it at home (Windows):** double-click `avvia.bat`, then everybody opens the address that appears (same Wi-Fi). Elsewhere: `pip install -r requirements.txt`, then `python server.py` (Python 3.12).
- **Try it alone:** double-click `prova-con-bot.bat`, then create a village: 9 made-up players come in and play at random. For more or fewer: `prova-con-bot.bat 14` (from 4 to 17). It works on that computer only.
- **Rules:** in `gioco.py`. A new village starts from the first choice of every rule; the host can change them in the room, under "Regole".
- **Secret roles:** the role of a dead player is never said and never shown; all of them are revealed together, when the game is over.
- **The wolves agree by pointing:** a touch sends `indica`, which reaches only the pack, without a confirmation. The confirmation is `scegli`. Whoever changes their mind withdraws it.
- **Runoff:** who is in the runoff does not vote. If all the living are in it they do vote, otherwise the game would be stuck.
- **Names and faces:** everybody writes their name and, if they like, takes a photo. Those who skip it get one of the faces in `public/img/ritratto-*.webp`, by chance: it says nothing about the role.
- **Photos:** the phone makes them small before sending. The server keeps them in memory only (`album`, in `server.py`), never on a disk or in the copies of the game, and throws them away when the village closes.

## Voice

- The lines are in `voce/frasi.json`. A line can begin with its tone in brackets, such as `(ironico) …`: the tones are at the top of `voce/registra.py`.
- The narrator never says the names of the players, so any name works. For the dead there are an announcement (`alba_uno`, `alba_molti`, `eliminato`) and a farewell (`addio_notte`, `addio_molti`, `addio_rogo`), chosen at random. Pairs that would repeat or contradict each other are in `STONANO`, in `gioco.py`.
- After a change, `python voce/registra.py conta` says what is missing and `tutte` records only the new lines. Only recording needs a key of ElevenLabs in the file `.env` (`ELEVENLABS_API_KEY=…`), which stays out of the repository.
- `voce/carica.json` says how full each recording is, and the game never puts a shout next to a whisper. After recording: `python strumenti/livella.py voci line-name`.

## Music, effects, volumes

- The pieces are in `public/musica/`, two or three for each moment. The effects are in `public/suoni/`, each in several variants, computed by `strumenti/crea_effetti.py`. Which sound goes with which moment: table `SUONI` in `public/app.js`.
- On iPhone a site cannot change the volume, so the right one is written inside the files. `python strumenti/livella.py` brings everything to the same level (voice -16 LUFS, music -28), starting from originals that are not in this repository.

## Cards and scenes

- The cards are drawn by [`public/carta3d.js`](../public/carta3d.js) in WebGL2. Each one has four pictures: frame, background, figure, and a map with relief, gold and shine.
- The starting drawings are out of this repository. For a new card: the drawing in `carte/disegni/`, a line in `CARTE` (`strumenti/prepara_carte.py`) and one in `RUOLI` (`gioco.py`), then `prepara_carte.py`, `prepara_3d.py` and `prepara_icone.py`, in this order.
- Every role has a medallion in [`public/riti.js`](../public/riti.js), drawn without pictures. The village is in [`public/scena.js`](../public/scena.js). If the device asks for less motion, they stay still.

## Server

- `render.yaml` is ready for Render. The games live in the memory of the server and, encrypted, on every phone (`salvataggio.py`). The variable `SEGRETO` encrypts the copies; at home one is made by itself in the file `.segreto`.
- **Heavy files from GitHub Pages.** On Render the server asks the GitHub Pages of its own repository for `public/impronte.json`, and lets the phones take from there only the files that are identical to its own. If Pages does not answer, or a phone cannot reach it, everything comes from the server, as at home. **After changing a file in `audio`, `musica`, `suoni` or `img`, run `python strumenti/impronte.py`.** The variable `DEPOSITO` sets another address, and leaving it empty turns this off.
- **Limits.** At most 80 villages open together (variable `VILLAGGI`), 15 new ones per hour and 100 connections for each address.
- **Traffic.** The first message gives a phone the whole state (`stato`), the next ones only what changed (`cambia`); when nothing changes, nothing is sent. The encrypted copies go to everybody at every new phase, and between phases to the host and one more. A game with ten players weighs about 3 MB with photos, 1.5 without. Each address can receive at most 200 MB per day (variable `BYTE_AL_GIORNO`): beyond that, files come from GitHub Pages and the rest stops until the next day.
- **Defences.** Only the pages of the site can open the connection. The page runs only our programs: those that come from Pages have their hash next to them (`integrity`). Who tries village codes at random is stopped after 40 mistakes in ten minutes.
- **Playing far apart** (`public/radio.js`, rule `dove`). Voices go from phone to phone with WebRTC and never through the server, which forwards the messages that let phones find each other (`segnale`) and says who may be heard (`parla`, `puo_parlare` in `gioco.py`). Who may not talk is not heard even if they cheat: the other phones keep that voice closed. The microphone works only on `https` or `localhost`.
- **Difficult networks.** Two phones almost always find each other, but some mobile networks do not allow it. With a Cloudflare TURN key in the variables `TURN_ID` and `TURN_CHIAVE`, in those cases the voice goes, encrypted, through one of their servers. It is optional, and beyond a certain amount it costs money: read their terms first.
- **The pages for search engines** (`index.html`, `en/`, `regole/`, `sitemap.xml`) are written by `python strumenti/presentazione.py`, with the roles and the rules taken from `gioco.py`: do not edit them by hand. The real game asks not to be indexed, so search engines do not wake it up.
- **Sleep.** When nobody touches anything for 40 minutes between games, or two hours during one, the phones disconnect, so that a free server can sleep. One touch wakes everything up.
- If the host goes away, the game waits until they come back or somebody touches "Conduci tu".
- The server writes in the address of each file its fingerprint, and the phones keep it until it changes.

## Tests

- `python prove/test_gioco.py`: the rules, the voice, the network, the copies, and 400 random games. With the name of a group, such as `Rete` or `Suoni`, it runs only that one.
- `python prove/prova_riavvio.py`: really kills the server in the middle of a game and checks that everything comes back.
- `python prove/amici.py CODE 9`: brings made-up players into a room.
