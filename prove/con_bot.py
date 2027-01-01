"""Per provare il gioco da soli sul PC: apre il sito e, in ogni villaggio che crei, fa entrare dei finti giocatori.
   doppio clic su prova-con-bot.bat, oppure  python prove/con_bot.py [quanti bot] [--senza-browser]
Funziona solo su questo computer: non si collega al sito online e gli altri telefoni non lo vedono."""
import asyncio, json, random, sys, webbrowser
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import aiohttp
from aiohttp import web
import server
from amici import NOMI, decidi, ricomponi
from gioco import MAX_GIOCATORI

QUANTI = max(4, min(MAX_GIOCATORI - 1, next((int(a) for a in sys.argv[1:] if a.isdigit()), 9)))
SITO = f'http://localhost:{server.PORTA}'
GENTE = [*NOMI, 'Zio Beppe', 'Lucia', 'Ugo', 'Sara']

async def bot(sess, nome, codice, nati):
    """Guarda sempre l'ultima schermata arrivata, ci pensa qualche secondo e poi tocca."""
    fatte, ultimo, intero, nuovo = {}, {}, {}, asyncio.Event()
    async with sess.ws_connect(SITO.replace('http', 'ws') + '/ws') as ws:
        await ws.send_str(json.dumps(dict(brevi=True, t='entra', codice=codice, nome=nome)))
        async def gioca():
            while True:
                await nuovo.wait(); nuovo.clear(); await asyncio.sleep(random.uniform(1, 4.5)); s = ultimo['s']
                def scegli(chi):  # di giorno metà dei bot va dietro alla stessa voce, così il villaggio si decide
                    voce = random.Random(f"{codice}{s['passo']}").choice(sorted(x['id'] for x in s['giocatori'] if x['vivo']))
                    return voce if s['fase'] == 'voto' and voce in chi and random.random() < .5 else random.choice(chi)
                mossa = decidi(s, fatte, scegli, nati)
                if mossa: await ws.send_str(json.dumps(mossa))
        pensa = asyncio.create_task(gioca())
        try:
            async for msg in ws:
                m = ricomponi(json.loads(msg.data), intero)
                if m['t'] == 'benvenuto': nati.add(m['id'])
                elif m['t'] == 'stato': ultimo['s'] = m['s']; nuovo.set()
                elif m['t'] == 'fuori': return
        finally: pensa.cancel()

async def custode(sess):
    """Ogni villaggio nuovo riceve i suoi bot; quando chi gioca se ne va, si chiude."""
    seguiti = {}
    while True:
        await asyncio.sleep(.5)
        for codice, p in list(server.stanze.items()):
            if codice not in seguiti and p.giocatori:
                await asyncio.sleep(1); nomi = {g.nome.lower() for g in p.giocatori}
                chi = random.sample([n for n in GENTE if n.lower() not in nomi], QUANTI)
                nati = set(); seguiti[codice] = nati, []
                print(f'Villaggio {codice}: entrano {len(chi)} bot. Quando sei pronto, tocca «Inizia la partita».', flush=True)
                for n in chi: seguiti[codice][1].append(asyncio.create_task(bot(sess, n, codice, nati))); await asyncio.sleep(random.uniform(.2, .7))
            elif codice in seguiti and seguiti[codice][0] and all(g.id in seguiti[codice][0] for g in p.giocatori):
                for t in seguiti[codice][1]: t.cancel()
                server.stanze.pop(codice, None); print(f'Villaggio {codice}: sei uscito, chiuso.', flush=True)

async def main():
    r = web.AppRunner(server.crea_app()); await r.setup()
    try: await web.TCPSite(r, 'localhost', server.PORTA).start()  # solo questo computer
    except OSError: print(f'\n  Il gioco è già aperto in un\'altra finestra: chiudila, oppure vai su {SITO}\n'); return
    print(f'\n  LUPUS IN FABULA - NARRATOR EDITION, prova con {QUANTI} bot\n\n  Apri {SITO} e crea un villaggio: i bot entrano da soli.\n  Per chiudere: Ctrl+C\n', flush=True)
    if '--senza-browser' not in sys.argv: webbrowser.open(SITO)
    async with aiohttp.ClientSession() as sess: await custode(sess)

if __name__ == '__main__':
    try: asyncio.run(main())
    except KeyboardInterrupt: pass
