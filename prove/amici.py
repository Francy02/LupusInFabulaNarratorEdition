"""Finti giocatori che entrano in una stanza e giocano da soli: utile per provare il sito con un telefono solo.
   python prove/amici.py CODICE [quanti] [--veloci]
Senza codice, creano una stanza e giocano una partita intera."""
import asyncio, random, sys, json
import aiohttp
NOMI = ['Bianca', 'Tommaso', 'Viola', 'Ettore', 'Ginevra', 'Leone', 'Matilde', 'Ruggero', 'Isotta', 'Gaspare', 'Livia', 'Orlando', 'Cosimo', 'Adele', 'Brando', 'Celeste', 'Dante']
args = [a for a in sys.argv[1:] if not a.startswith('-')]
CODICE = args[0] if args else None
QUANTI = int(args[1]) if len(args) > 1 else 9
VELOCI = '--veloci' in sys.argv or not CODICE
URL = 'http://localhost:8080/ws'
fasi = []

def ricomponi(m, intero):
    """Dopo il primo stato il server manda solo i cambiamenti: qui tornano a essere uno stato intero, come fa il telefono."""
    if m['t'] == 'cambia':
        intero.update(m['s'])
        for k in m['via']: del intero[k]
        return dict(t='stato', s=dict(intero))
    if m['t'] == 'stato': intero.clear(); intero.update(m['s'])
    return m

def decidi(s, fatte, scegli=random.choice, bot=None):
    """Che cosa fa un finto giocatore davanti a questa schermata (niente, se ha già fatto). bot: gli id dei finti giocatori."""
    f, mossa = s['passo'], None
    if s.get('fatto'): return
    if s['fase'] in ('ruoli', 'visioni') or s.get('visione') or s['fase'] == 'difesa' and s['difesa']['chi'] == s['io']['id']: mossa = dict(t='visto', passo=f)
    elif s.get('azione'):
        a, branco = s['azione'], s.get('branco') or {}
        veri = [i for i in branco if bot is not None and i not in bot]
        guida = veri[0] if veri else min(branco, default='~')  # nel branco i bot seguono le persone vere; fra loro decide chi ha l'id più basso
        if a['tipo'] == 'sbrana' and (veri or guida < s['io']['id']): scelta = branco[guida]
        elif fatte.get('passo') == f: return
        else: scelta = scegli(a['bersagli'])
        mossa = dict(t='scegli', passo=f, id=scelta)
        mira = [b for i, b in (s.get('indicati') or {}).items() if bot is not None and i not in bot]
        if mira and not veri: mossa = dict(t='indica', passo=f, id=mira[0])  # una persona sta solo indicando: le si va dietro, ma si conferma dopo di lei
    if mossa and mossa != fatte.get('mossa'):
        fatte.update(passo=f, mossa=mossa); return mossa

async def amico(sess, i, codice, pronto=None, capo=False):
    fatte, intero = {}, {}
    async with sess.ws_connect(URL) as ws:
        async def di(**k): await ws.send_str(json.dumps(k))
        await di(brevi=True, t='crea' if capo else 'entra', codice=codice, nome=NOMI[i])
        async for msg in ws:
            m = ricomponi(json.loads(msg.data), intero)
            if m['t'] == 'benvenuto' and pronto: pronto.set_result(m['codice'])
            if m['t'] == 'errore': print(NOMI[i], '->', m['testo'])
            if m['t'] == 'fuori': print(NOMI[i], 'fuori:', m['testo']); return
            if m['t'] != 'stato': continue
            s = m['s']; f = s['passo']
            if capo and (not fasi or fasi[-1] != f):
                if s['fase'] != 'lobby' or len(s['giocatori']) == QUANTI: fasi.append(f)
                if s['fase'] == 'lobby' and len(s['giocatori']) == QUANTI: await di(t='inizia')
                if s['fase'] in ('spiega', 'alba', 'giorno', 'esito', 'difesa'): await di(t='avanti', passo=f)
            if s['fase'] == 'fine' and not CODICE: return s
            await asyncio.sleep(0 if VELOCI else random.uniform(.6, 2.5))
            mossa = decidi(s, fatte)
            if mossa: await di(**mossa)

async def main():
    async with aiohttp.ClientSession() as sess:
        if CODICE: await asyncio.gather(*(amico(sess, i, CODICE) for i in range(QUANTI))); return
        pronto = asyncio.get_running_loop().create_future()
        capo = asyncio.create_task(amico(sess, 0, None, pronto, True)); codice = await pronto
        altri = [asyncio.create_task(amico(sess, i, codice)) for i in range(1, QUANTI)]
        s = await asyncio.wait_for(capo, 40); await asyncio.gather(*altri)
        print(f'{QUANTI} giocatori, vince: {s["vince"]}, fasi: {len(fasi)}, notti: {s["turno"]}')
if __name__ == '__main__': asyncio.run(main())
