"""Uccide davvero il server a metà partita, lo riaccende e controlla che i telefoni ritrovino tutto.
   python prove/prova_riavvio.py"""
import asyncio, base64, json, os, subprocess, sys
from pathlib import Path
import aiohttp
BASE = Path(__file__).resolve().parent.parent; PORTA = 8099
sys.path.insert(0, str(BASE / 'prove'))
from amici import ricomponi
FOTO = 'data:image/jpeg;base64,' + base64.b64encode(b'\xff\xd8\xff' + bytes(900)).decode()
def accendi(): return subprocess.Popen([sys.executable, '-X', 'utf8', 'server.py'], cwd=BASE, env=os.environ | dict(PORT=str(PORTA), SEGRETO='prova'), stdout=subprocess.DEVNULL)
async def foto_di(sess, codice, s, chi):
    x = next(x for x in s['giocatori'] if x['id'] == chi)
    async with sess.get(f"http://localhost:{PORTA}/foto/{codice}/{x['foto']}.jpg") as r: return r.status, len(await r.read())
class Telefono:
    def __init__(self, sess, nome): self.sess, self.nome, self.s, self.copia, self.noi, self.fuori, self.avvisi = sess, nome, None, None, None, None, []
    async def apri(self, primo=None):
        for _ in range(60):
            try: self.ws = await self.sess.ws_connect(f'ws://localhost:{PORTA}/ws'); break
            except aiohttp.ClientError: await asyncio.sleep(.2)
        await self.ws.send_str(json.dumps(dict(brevi=True) | (primo or dict(t='torna', codice=self.noi['codice'], token=self.noi['token'], copia=self.copia)))); self.compito = asyncio.create_task(self.ascolta())
    async def ascolta(self):
        intero = {}
        async for m in self.ws:
            m = ricomponi(json.loads(m.data), intero)
            if m['t'] == 'stato': self.s = m['s']
            elif m['t'] == 'salva': self.copia = m['copia']
            elif m['t'] == 'benvenuto': self.noi = m
            elif m['t'] == 'fuori': self.fuori = m['testo']
            elif m['t'] in ('errore', 'avviso'): self.avvisi.append(m['testo'])
    async def di(self, **m): await self.ws.send_str(json.dumps(m))
async def fino(cosa, sec=12):
    for _ in range(int(sec * 20)):
        if cosa(): return True
        await asyncio.sleep(.05)
    raise AssertionError('mai successo')
async def main():
    srv = accendi()
    try:
        async with aiohttp.ClientSession() as sess:
            T = [Telefono(sess, f'Tel{i}') for i in range(7)]; host = T[0]
            await host.apri(dict(t='crea', nome='Tel0', foto=FOTO)); await fino(lambda: host.noi)
            for t in T[1:]: await t.apri(dict(t='entra', codice=host.noi['codice'], nome=t.nome)); await fino(lambda: t.noi)
            await fino(lambda: len(host.s['giocatori']) == 7); await host.di(t='inizia'); await fino(lambda: all(t.s['fase'] == 'ruoli' for t in T))
            for t in T: await t.di(t='visto', passo=t.s['passo'])
            await fino(lambda: all(t.s['fase'] == 'notte' for t in T)); await asyncio.sleep(1); ruoli = [t.s['io']['ruolo'] for t in T]; vecchia = T[3].copia; passo = host.s['passo']
            print('partita iniziata, ruoli', ruoli)
            cod, io = host.noi['codice'], host.noi['id']; assert await foto_di(sess, cod, T[2].s, io) == (200, 903); assert all(x['volto'] and not x['foto'] for x in T[2].s['giocatori'] if x['id'] != io) and len({x['volto'] for x in T[2].s['giocatori']}) == 7
            for come in ('ucciso di colpo', 'spento con garbo'):
                (srv.kill if come == 'ucciso di colpo' else srv.terminate)(); srv.wait(); await asyncio.gather(*(t.compito for t in T)); srv = accendi()
                for t in T: t.s = None
                await T[4].apri(); await fino(lambda: T[4].s); assert T[4].s['fase'] == 'notte' and T[4].s['sospesa'] and T[4].s['pausa'], T[4].s
                await asyncio.gather(*(t.apri() for t in T if t is not T[4])); await fino(lambda: all(t.s and not t.s['pausa'] and not t.s['sospesa'] for t in T))
                assert [t.s['io']['ruolo'] for t in T] == ruoli and host.s['narr']['voci'][0]['file'].startswith('ripresa-'); print(come + ': ritrovati tutti, si riparte con', [v['file'] for v in host.s['narr']['voci']])
                # le foto erano solo in memoria: chi ne aveva una la rimanda, e gli altri la rivedono
                assert host.noi['foto_persa'] and not T[1].noi['foto_persa'] and (await foto_di(sess, cod, T[2].s, io))[0] == 404
                prima = T[2].s['giocatori'][0]['foto']; await host.di(t='foto', foto=FOTO); await fino(lambda: T[2].s['giocatori'][0]['foto'] != prima); assert await foto_di(sess, cod, T[2].s, io) == (200, 903)
                await asyncio.sleep(1)
            # una copia vecchia non riporta indietro una partita viva
            await T[3].ws.close(); await T[3].compito; buona, T[3].copia = T[3].copia, vecchia; await T[3].apri(); await asyncio.sleep(.6); assert T[3].s['passo'] >= passo and T[3].s['fase'] == 'notte' and not T[3].fuori
            # cade chi conduce: la partita si ferma, un altro prende il posto e si riparte
            await host.ws.close(); await host.compito; await fino(lambda: T[1].s['sospesa'] and T[1].s['pausa'], 9); print('cade chi conduce: tutto fermo, e nessun altro telefono parla')
            await T[2].di(t='comando'); await fino(lambda: T[2].s['host'] == T[2].noi['id'] and not T[2].s['pausa']); await host.apri(); await fino(lambda: all(x['online'] for x in host.s['giocatori'])); print('un altro conduce, e chi era caduto rientra')
            # una copia falsificata non apre nulla
            srv.kill(); srv.wait(); await asyncio.gather(*(t.compito for t in T)); srv = accendi(); T[5].copia = 'A' + T[5].copia[1:] if T[5].copia[0] != 'A' else 'B' + T[5].copia[1:]
            await T[5].apri(); await fino(lambda: T[5].fuori); print('copia ritoccata: rifiutata')
    finally: srv.kill()
asyncio.run(main()); print('TUTTO BENE')
