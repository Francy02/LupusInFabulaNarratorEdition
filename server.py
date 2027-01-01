"""Server di Lupus in Fabula - Narrator Edition: consegna il sito e tiene in contatto i telefoni.
Avvio: doppio clic su avvia.bat, oppure  python server.py
"""
import asyncio, base64, collections, functools, io, json, logging, os, random, re, secrets, socket, time, zlib
from pathlib import Path
from urllib.parse import quote
import segno
from aiohttp import ClientError, ClientSession, ClientTimeout, WSMsgType, web
import salvataggio
from gioco import AUDIO, BASE, REGOLE, RUOLI, Errore, Partita

PUB = BASE / 'public'
PORTA = int(os.environ.get('PORT', 8080))
LETTERE = 'BCDFGLMNPRSTVZAEIOU'
# In rete, voci, musica e carte arrivano da GitHub Pages: il server tiene solo la partita, e il traffico gratuito basta per molte più serate.
# È il sito dello stesso archivio da cui Render ha preso il gioco (va acceso nelle impostazioni, ramo main, cartella principale); DEPOSITO ne indica un altro.
# Vale solo per i file identici ai nostri: lo dicono le impronte pubblicate accanto. Per gli altri, o se GitHub non risponde, c'è sempre questo server
def _deposito():
    chi = os.environ.get('RENDER_GIT_REPO_SLUG', '').split('/')
    return os.environ.get('DEPOSITO', 'https://{}.github.io/{}/public/'.format(chi[0].lower(), chi[1]) if len(chi) == 2 else '')
DEPOSITO = _deposito()
altrove = {}  # «audio/notte-0.mp3» -> il suo indirizzo su GitHub
stanze, fili = {}, {}  # codice -> Partita ; (codice, id giocatore) -> websocket
MASSIMO = int(os.environ.get('VILLAGGI', 80))  # quanti villaggi stanno aperti insieme: con le foto di tutti, la memoria gratuita di Render basta
creati, collegati = {}, collections.Counter()  # indirizzo -> quando ha creato un villaggio, nell'ultima ora ; indirizzo -> telefoni collegati adesso
album = {}  # codice -> {nome in codice: foto}. Le foto stanno solo qui, in memoria, e spariscono con il villaggio

def ip_locale():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('192.0.2.1', 9))  # non invia nulla: serve a scoprire la scheda di rete in uso
        return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()

def indirizzo(req):
    """L'indirizzo che gli altri telefoni devono aprire."""
    host = req.headers.get('X-Forwarded-Host', req.host)
    nome, _, porta = host.partition(':')
    if nome in ('localhost', '127.0.0.1'):
        host = ip_locale() + (f':{porta}' if porta else '')
    return f"{req.headers.get('X-Forwarded-Proto', req.scheme)}://{host}"

def nuovo_codice():
    while True:
        c = ''.join(random.SystemRandom().choices(LETTERE, k=4))
        if c not in stanze:
            return c

def chi_chiama(req):
    """L'indirizzo di chi si collega: davanti a Render c'è Cloudflare, che lo scrive da sé e non si lascia ingannare."""
    return req.headers.get('CF-Connecting-IP') or req.headers.get('X-Forwarded-For', '').split(',')[0].strip() or req.remote

def fai_posto(chi):
    """Prima di aprire un villaggio: il sito è di tutti, e nessuno deve poterlo riempire da solo."""
    ora = time.time()
    for k in list(creati):
        creati[k] = [t for t in creati[k] if ora - t < 3600]
        if not creati[k]: del creati[k]
    if len(creati.get(chi, [])) >= 15:
        raise Errore('Hai creato troppi villaggi in un’ora. Riprova più tardi.')
    if len(stanze) >= MASSIMO:  # i primi a lasciare il posto sono quelli vuoti da più tempo: se qualcuno torna, la copia è sul suo telefono
        vuoti = [p for p in stanze.values() if not any((p.codice, g.id) in fili for g in p.giocatori)]
        if not vuoti: raise Errore('In questo momento tutti i villaggi sono occupati. Riprova fra qualche minuto.')
        stanze.pop(min(vuoti, key=lambda p: p.toccata).codice)
    creati.setdefault(chi, []).append(ora)

async def manda(ws, tipo, **k):
    if ws is not None and not ws.closed:
        try:
            await asyncio.wait_for(ws.send_str(json.dumps(dict(t=tipo, **k), ensure_ascii=False)), 5)
        except (ConnectionError, asyncio.TimeoutError, RuntimeError):
            pass

@functools.lru_cache(None)
def impronta(f, modificato):
    return zlib.crc32(f.read_bytes())

def edizione(f):
    """Un'impronta del file: i telefoni lo tengono a lungo e lo riscaricano solo se cambia."""
    return f'?{impronta(f, f.stat().st_mtime_ns):x}'

def edizione_immagini():
    return f"?{zlib.crc32(''.join(edizione(f) for f in sorted((PUB / 'img').glob('*'))).encode()):x}"

def indirizzo_di(f):
    """Da dove il telefono deve prendere questo file."""
    r = f.relative_to(PUB).as_posix()
    return altrove.get(r, '/' + quote(r) if f.parent == AUDIO else '/static/' + quote(r)) + edizione(f)

def impronte():
    """L'impronta di ogni file pesante. La stessa tabella, scritta da strumenti/impronte.py, sta nell'archivio pubblico."""
    return {f.relative_to(PUB).as_posix(): edizione(f)[1:] for c in ('audio', 'musica', 'suoni', 'img') for f in sorted((PUB / c).rglob('*')) if f.suffix in ('.mp3', '.webp', '.png')}

async def confronta():
    """Chiede a GitHub che cosa ha, e segna i file uguali ai nostri. Vero se ha risposto."""
    loro = {}
    try:
        nostre = await asyncio.to_thread(impronte)
        async with ClientSession(timeout=ClientTimeout(total=8)) as s, s.get(DEPOSITO + 'impronte.json') as r:
            if r.status == 200: loro = dict(await r.json(content_type=None))
    except (ClientError, asyncio.TimeoutError, OSError, ValueError, TypeError):
        pass
    altrove.clear()
    altrove.update({k: DEPOSITO + quote(k) for k, v in nostre.items() if loro.get(k) == v})
    return bool(loro)

async def deposito(app):
    async def giro():
        nonlocal trovato
        while True:
            await asyncio.sleep(900 if trovato else 60)
            trovato = await confronta()
    trovato = bool(DEPOSITO) and await confronta()  # prima di aprire: chi sveglia il server trova già gli indirizzi giusti
    compito = asyncio.create_task(giro()) if DEPOSITO else None
    yield
    if compito: compito.cancel()

def clip(narr):
    f = lambda v: AUDIO / f"{v['file']}.mp3"
    return narr | dict(voci=[dict(testo=v['testo'], file=v['file'], clip=indirizzo_di(f(v)) if f(v).exists() else None) for v in narr['voci']])

async def diffondi(p, avviso=None, solo=None):
    async def uno(g):
        ws = fili.get((p.codice, g.id))
        if ws:
            narr = clip(p.narr) if g.id == p.host else p.narr | dict(voci=[])  # i suoni escono solo dal telefono di chi conduce
            await manda(ws, 'stato', s=p.vista(g) | dict(narr=narr, adesso=p.pausa or time.time()))
            if avviso:
                await manda(ws, 'avviso', testo=avviso)
    await asyncio.gather(*(uno(g) for g in solo or p.giocatori))
    if solo is None and p.codice not in in_salvo:  # più mosse ravvicinate, una copia sola
        in_salvo[p.codice] = asyncio.get_running_loop().call_later(.4, lambda: asyncio.ensure_future(metti_in_salvo(p)))

in_salvo = {}  # codice -> copia in partenza
async def metti_in_salvo(p):
    """Affida ai telefoni la copia cifrata della partita."""
    attesa = in_salvo.pop(p.codice, None)
    if attesa: attesa.cancel()
    if stanze.get(p.codice) is p:
        copia = salvataggio.chiudi(p.copia())
        await asyncio.gather(*(manda(fili.get((p.codice, g.id)), 'salva', copia=copia) for g in p.giocatori))

def recupera(codice, testo):
    """La partita con quel codice; se il server è ripartito da zero, o ne ha una copia più vecchia, vale quella del telefono."""
    p, d = stanze.get(codice), salvataggio.apri(testo) if testo else None
    if d and d.get('codice') == codice and (p is None or p.nascita == d['nascita'] and p.versione < d['versione']):
        try:
            if p is None: p = Partita(codice).riprendi_da(d)
            else: p.riprendi_da(d)
            stanze[codice] = p
        except (Errore, KeyError, TypeError, ValueError, AttributeError):
            pass  # copia di un'edizione precedente del gioco: meglio ricominciare che inventare
    return p

def leggi_foto(testo):
    """La foto arriva già rimpicciolita dal telefono, come testo. None se non c'è."""
    if not testo:
        return None
    try:
        b = base64.b64decode(str(testo).removeprefix('data:image/jpeg;base64,'), validate=True)
    except ValueError:
        b = b''
    if not b.startswith(b'\xff\xd8\xff') or len(b) > 90_000:
        raise Errore('Questa foto non va bene. Scattane un’altra.')
    return b

def appendi(p, g, foto):
    """Mette la foto al posto di quella di prima. Senza foto, una faccia a caso."""
    foto_sue = album.setdefault(p.codice, {})
    foto_sue.pop(g.foto, None)
    g.foto = secrets.token_urlsafe(12) if foto else None  # l'indirizzo non si indovina: lo riceve solo chi è nel villaggio
    if foto:
        foto_sue[g.foto], g.volto = foto, None
    elif not g.volto:
        g.volto = p.faccia()

async def canale(req):
    chi_e = chi_chiama(req)
    if collegati[chi_e] >= 100:  # un gruppo intero sullo stesso Wi-Fi ci sta comodo
        raise web.HTTPTooManyRequests()
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=200_000)
    await ws.prepare(req)
    collegati[chi_e] += 1
    p, g, quante, da_quando = None, None, 0, time.time()

    async def aggancia(partita, giocatore, avviso=None):
        nonlocal p, g
        p, g = partita, giocatore
        vecchio = fili.get((p.codice, g.id))
        fili[(p.codice, g.id)] = ws
        p.toccata = time.time()
        p.linea(g, True)
        if vecchio is not None and vecchio is not ws:
            await manda(vecchio, 'fuori', testo='Partita aperta altrove.')
            await vecchio.close()
        await manda(ws, 'benvenuto', codice=p.codice, token=g.token, id=g.id, indirizzo=indirizzo(req),
                    foto_persa=bool(g.foto) and g.foto not in album.get(p.codice, {}))  # il server è ripartito: il telefono la rimanda
        await diffondi(p, avviso)

    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            quante += 1
            if quante > 150:  # nessuno tocca lo schermo così in fretta
                if time.time() - da_quando < 10: break
                quante, da_quando = 0, time.time()
            try:
                m = json.loads(msg.data)
                t = m.get('t')
                if t == 'ping':  # tiene sveglio il server e dice al telefono che la linea è viva
                    await manda(ws, 'pong')
                    continue
                if p is None:
                    if t == 'crea':
                        foto = leggi_foto(m.get('foto'))
                        fai_posto(chi_e)
                        nuova = Partita(nuovo_codice(), regole=m.get('regole'))
                        chi = nuova.entra(m.get('nome'), bool(foto))
                        appendi(nuova, chi, foto)
                        stanze[nuova.codice] = nuova
                        await aggancia(nuova, chi)
                    elif t in ('entra', 'torna'):
                        trovata = recupera(str(m.get('codice', '')).upper(), m.get('copia') if t == 'torna' else None)
                        if not trovata:
                            await manda(ws, 'fuori', testo='Quel villaggio non c’è più.' if t == 'torna' else 'Questo villaggio non esiste. Controlla le quattro lettere del codice.')
                        elif t == 'entra':
                            rientro, foto = trovata.fase != 'lobby', leggi_foto(m.get('foto'))
                            chi = trovata.entra(m.get('nome'), bool(foto))
                            if not rientro: appendi(trovata, chi, foto)
                            await aggancia(trovata, chi, f'{chi.nome} rientra da un altro telefono.' if rientro else None)
                        else:
                            chi = next((x for x in trovata.giocatori if x.token == m.get('token')), None)
                            if chi:
                                if m.get('muta') is True: trovata.torna_muto(chi)
                                await aggancia(trovata, chi)
                            else:
                                await manda(ws, 'fuori', testo='Non fai più parte di questo villaggio.')
                    continue
                if g not in p.giocatori:
                    continue
                p.toccata = time.time()
                avviso = None
                # le mosse portano la fase in cui sono nate: un tocco in ritardo non vale per quella dopo
                if t in ('scegli', 'indica', 'visto', 'avanti', 'forza') and m.get('passo') != p.passo:
                    await diffondi(p)
                    continue
                if t == 'indica':
                    if p.indica(g, m.get('id')): await diffondi(p, solo=p.vivi('lupo'))
                    continue
                if t == 'scegli':
                    p.scegli(g, m.get('id'))
                elif t == 'visto':
                    p.visto(g)
                elif t == 'esci':
                    p.esci(g)
                    album.get(p.codice, {}).pop(g.foto, None)
                    fili.pop((p.codice, g.id), None)
                    await manda(ws, 'fuori', testo='')
                    if not p.giocatori:
                        stanze.pop(p.codice, None)
                elif t == 'piu':
                    p.piu_tempo(g)
                elif t == 'foto':
                    persa = g.foto and g.foto not in album.get(p.codice, {})
                    if p.fase == 'lobby' or persa and m.get('foto'):  # a partita iniziata si rimanda soltanto quella persa
                        appendi(p, g, leggi_foto(m.get('foto')))
                elif t == 'comando':
                    p.prendi_comando(g)
                    avviso = f'Ora conduce {g.nome}.'
                else:
                    p._solo_host(g)
                    if t == 'comp':
                        p.cambia_comp(m.get('ruolo'), m.get('delta'))
                    elif t == 'consigliata' and p.fase == 'lobby':
                        p.comp_manuale = False
                        p._aggiorna_comp()
                    elif t == 'minuti' and p.fase == 'lobby':
                        p.minuti = min(15, max(1, p.minuti + (1 if m.get('delta') == 1 else -1)))
                    elif t == 'regola':
                        p.cambia_regola(m.get('chiave'), m.get('valore'))
                    elif t == 'pausa':
                        p.ferma_o_riprendi()
                    elif t == 'inizia':
                        p.inizia()
                    elif t == 'avanti':
                        p.avanti()
                    elif t == 'forza':
                        p.forza()
                    elif t == 'termina':
                        p.termina()
                    elif t == 'rivincita':
                        p.rivincita()
                    elif t == 'espelli' and p.fase == 'lobby' and p.g(m.get('id')) not in (None, g):
                        via = p.g(m['id'])
                        p.esci(via)
                        album.get(p.codice, {}).pop(via.foto, None)
                        await manda(fili.pop((p.codice, via.id), None), 'fuori', testo='Sei fuori dal villaggio.')
                await diffondi(p, avviso)
            except Errore as e:
                await manda(ws, 'errore', testo=str(e))
            except (ValueError, TypeError, AttributeError, KeyError):
                await manda(ws, 'errore', testo='Messaggio non valido.')
            if g is not None and p is not None and g not in p.giocatori:
                p = g = None
    finally:
        collegati[chi_e] -= 1
        if not collegati[chi_e]: del collegati[chi_e]
        if p and g and fili.get((p.codice, g.id)) is ws:
            fili.pop((p.codice, g.id), None)
            p.linea(g, False)
            await diffondi(p)
    await ws.close()
    return ws

async def addormenta(p):
    """Nessuno gioca da un pezzo: i telefoni si staccano, così il server può spegnersi. La partita resta in salvo, e basta un tocco per riprenderla."""
    await metti_in_salvo(p)
    chi = [fili.pop((p.codice, g.id), None) for g in p.giocatori]
    await asyncio.gather(*(manda(ws, 'dorme') for ws in chi))
    await asyncio.gather(*(ws.close() for ws in chi if ws), return_exceptions=True)
    for g in p.giocatori: p.linea(g, False)

async def orologio(app):
    async def giro():
        while True:
            await asyncio.sleep(.3)
            for p in list(stanze.values()):
                try:
                    if p.tempo():
                        await diffondi(p)
                except Exception:  # un guaio in un villaggio non deve fermare l'orologio di tutti gli altri
                    logging.exception('orologio %s', p.codice)
                fermo = time.time() - p.toccata
                if fermo > (40 if p.fase in ('lobby', 'fine') else 120) * 60 and any((p.codice, g.id) in fili for g in p.giocatori):
                    await addormenta(p)
                if fermo > 6 * 3600:
                    stanze.pop(p.codice, None)
            for codice in album.keys() - stanze.keys():
                del album[codice]
    compito = asyncio.create_task(giro())
    yield
    compito.cancel()

async def saluta(app):
    """Il server sta per spegnersi: ultima copia ai telefoni, che poi si ricollegano da soli."""
    await asyncio.gather(*(metti_in_salvo(p) for p in list(stanze.values())))
    await asyncio.gather(*(ws.close(code=1012) for ws in list(fili.values())), return_exceptions=True)

async def pagina(req):
    # ogni file porta la sua impronta nell'indirizzo: chi è già stato qui non deve richiedere niente
    html = re.sub(r'/static/([\w./-]+\.(?:js|css|svg))', lambda m: m[0] + edizione(PUB / m[1]), (PUB / 'index.html').read_text('utf8'))
    dove = DEPOSITO + 'img/' if altrove and all(f.relative_to(PUB).as_posix() in altrove for f in (PUB / 'img').glob('*.*')) else '/static/img/'
    html = html.replace('<html', f'<html data-deposito="{DEPOSITO if altrove else ""}" data-cartella="{dove}" data-img="{edizione_immagini()}" data-icone="/static/icone.svg{edizione(PUB / "icone.svg")}"', 1)
    return web.Response(text=html, content_type='text/html', headers={'Cache-Control': 'no-cache'})

async def stanza(req):
    p = stanze.get(req.match_info['codice'].upper())
    if not p:
        return web.json_response(dict(esiste=False))
    return web.json_response(dict(esiste=True, iniziata=p.fase != 'lobby', nomi=[g.nome for g in p.giocatori],
                                  assenti=[g.nome for g in p.giocatori if not g.online]))

async def foto(req):
    b = album.get(req.match_info['codice'], {}).get(req.match_info['quale'])
    if not b:
        raise web.HTTPNotFound()
    return web.Response(body=b, content_type='image/jpeg', headers={'Cache-Control': 'private, max-age=43200, immutable', 'X-Content-Type-Options': 'nosniff'})

async def qr(req):
    codice = req.match_info['codice'].upper()
    if codice not in stanze:
        raise web.HTTPNotFound()
    b = io.BytesIO()
    segno.make(f'{indirizzo(req)}/?v={codice}', error='m').save(b, kind='svg', border=0, dark='#0d1826', light=None, omitsize=True)
    return web.Response(body=b.getvalue(), content_type='image/svg+xml')

async def ruoli(req):
    def brani(cartella):
        return sorted((f for f in cartella.glob('*') if f.suffix.lower() in ('.mp3', '.m4a', '.ogg', '.wav')), key=lambda f: f.suffix.lower() != '.mp3')
    effetti, lontani, musica = {}, {}, {}
    for cartella, elenco in ((PUB / 'suoni', effetti), (PUB / 'suoni/lontani', lontani)):
        for f in brani(cartella):
            elenco.setdefault(f.stem.rstrip('0123456789').rstrip('-'), []).append(indirizzo_di(f))  # campana-1, campana-2...: varianti dello stesso suono
    for m in ('attesa', 'notte', 'giorno', 'voto', 'finale'):
        musica[m] = [indirizzo_di(f) for f in brani(PUB / 'musica' / m)]
    return web.json_response(dict(ruoli={k: dict(nome=v['nome'], squadra=v['squadra'], testo=v['testo']) for k, v in RUOLI.items()}, effetti=effetti, lontani=lontani, musica=musica, cadute=[indirizzo_di(f) for f in sorted(AUDIO.glob('caduta-*.mp3'))],
                                  carte=[dict(file=c, ruolo=k) for k, v in RUOLI.items() for c in v['carte'] if c != 'retro'],
                                  regole={k: dict(nome=v[0], scelte=v[1]) for k, v in REGOLE.items()}))

def fisso(percorso, chiesta):
    """Vero se l'indirizzo cambia insieme al file, e l'impronta è proprio quella di adesso: solo così si può tenere per sempre."""
    if percorso.endswith('.woff2'): return True
    f = AUDIO / percorso[7:] if percorso.startswith('/audio/') else PUB / percorso[8:]
    return bool(chiesta) and f.is_file() and '?' + chiesta == (edizione_immagini() if f.parent == PUB / 'img' else edizione(f))

@web.middleware
async def intestazioni(req, handler):
    r = await handler(req)
    if not r.prepared:
        r.headers['Referrer-Policy'] = 'same-origin'  # a GitHub arrivano le richieste dei file, non il nome di questo sito né il codice del villaggio
        r.headers['X-Robots-Tag'] = 'noindex, nofollow'  # è una stanza fra amici, non un sito da trovare: niente motori di ricerca
        if req.path.startswith(('/static/', '/audio/')):
            r.headers.setdefault('Cache-Control', 'public, max-age=31536000, immutable' if fisso(req.path, req.query_string) else 'no-cache' if req.path.endswith(('.js', '.css', '.svg')) else 'public, max-age=86400')
    return r

def crea_app():
    app = web.Application(middlewares=[intestazioni])
    (AUDIO).mkdir(exist_ok=True)
    app.router.add_get('/', pagina)
    app.router.add_get('/ws', canale)
    app.router.add_get('/api/stanza/{codice}', stanza)
    app.router.add_get('/api/ruoli', ruoli)
    app.router.add_get('/qr/{codice}.svg', qr)
    app.router.add_get('/foto/{codice}/{quale}.jpg', foto)
    app.router.add_static('/audio', AUDIO)
    app.router.add_static('/static', PUB)
    app.cleanup_ctx.append(orologio)
    app.cleanup_ctx.append(deposito)
    app.on_shutdown.append(saluta)
    return app

if __name__ == '__main__':
    print(f'\n  LUPUS IN FABULA - NARRATOR EDITION\n\n  Apri dal telefono (stessa rete Wi-Fi):  http://{ip_locale()}:{PORTA}\n\n  Per chiudere: Ctrl+C\n', flush=True)
    web.run_app(crea_app(), port=PORTA, print=None)
