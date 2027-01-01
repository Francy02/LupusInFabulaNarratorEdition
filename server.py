"""Server di Lupus in Fabula - Narrator Edition: consegna il sito e tiene in contatto i telefoni.
Avvio: doppio clic su avvia.bat, oppure  python server.py
"""
import asyncio, base64, collections, functools, gzip, hashlib, io, ipaddress, json, logging, os, random, re, secrets, socket, time, zlib
from pathlib import Path
from urllib.parse import quote, urlsplit
import segno
from aiohttp import ClientError, ClientSession, ClientTimeout, WSMsgType, web
import salvataggio
from gioco import AUDIO, BASE, PARTENZE, REGOLE, RUOLI, Errore, Partita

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
sbagli = {}  # indirizzo -> quando ha chiesto un villaggio che non c'è, negli ultimi dieci minuti
speso = collections.Counter()  # indirizzo -> quanti byte gli abbiamo mandato oggi
AL_GIORNO = int(os.environ.get('BYTE_AL_GIORNO', 200_000_000))  # una serata in dieci ne usa pochi milioni: il resto è di chi vuole consumare il traffico di tutti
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
    chi = req.headers.get('CF-Connecting-IP') or req.headers.get('X-Forwarded-For', '').split(',')[0].strip() or req.remote or ''
    try: ip = ipaddress.ip_address(chi)
    except ValueError: return chi[:45]
    return str(ip) if ip.version == 4 else str(ipaddress.ip_network((ip, 64), False))  # con IPv6 una casa sola ne ha miliardi: conta la casa

def di_casa(req):
    """Falso se a collegarsi è la pagina di un altro sito: questo server non lavora per gli altri."""
    da = req.headers.get('Origin')
    return not da or urlsplit(da).netloc in (req.host, req.headers.get('X-Forwarded-Host'))

def recenti(elenco, secondi):
    """Toglie dall'elenco ciò che è successo da più tempo."""
    ora = time.time()
    for k in list(elenco):
        elenco[k] = [t for t in elenco[k] if ora - t < secondi]
        if not elenco[k]: del elenco[k]
    return elenco

def cerca(codice, chi, testo=None):
    """Il villaggio con quel codice. Le quattro lettere non si possono provare tutte: dopo un po' di codici inventati si aspetta."""
    if len(recenti(sbagli, 600).get(chi, [])) >= 40:  # uno che sbaglia a scrivere non ci arriva mai
        raise Errore('Troppi codici sbagliati. Riprova fra dieci minuti.')
    p = recupera(str(codice).upper(), testo)
    if not p: sbagli.setdefault(chi, []).append(time.time())
    return p

def fai_posto(chi):
    """Prima di aprire un villaggio: il sito è di tutti, e nessuno deve poterlo riempire da solo."""
    if len(recenti(creati, 3600).get(chi, [])) >= 15:
        raise Errore('Hai creato troppi villaggi in un’ora. Riprova più tardi.')
    if len(stanze) >= MASSIMO:  # i primi a lasciare il posto sono quelli vuoti da più tempo: se qualcuno torna, la copia è sul suo telefono
        vuoti = [p for p in stanze.values() if not any((p.codice, g.id) in fili for g in p.giocatori)]
        if not vuoti: raise Errore('In questo momento tutti i villaggi sono occupati. Riprova fra qualche minuto.')
        stanze.pop(min(vuoti, key=lambda p: p.toccata).codice)
    creati.setdefault(chi, []).append(time.time())

class Filo(web.WebSocketResponse):
    """Il collegamento con un telefono, e che cosa ne sappiamo: l'ultimo stato che gli abbiamo mandato, l'ultima copia, da dove chiama, se capisce i soli cambiamenti."""
    stato = copia = chi = None; brevi = False

def scrivi(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))

async def manda(ws, tipo, **k):
    await spedisci(ws, scrivi(dict(t=tipo, **k)))

async def spedisci(ws, testo):
    if ws is not None and not ws.closed:
        speso[ws.chi] += len(testo) + 40
        try:
            await asyncio.wait_for(ws.send_str(testo), 5)
        except asyncio.TimeoutError:
            ws.stato = None  # non si sa che cosa gli è arrivato: la prossima volta di nuovo tutto
        except (ConnectionError, RuntimeError):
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
    """L'impronta di ogni file della pagina. La stessa tabella, scritta da strumenti/impronte.py, sta nell'archivio pubblico."""
    pesanti = [f for c in ('audio', 'musica', 'suoni', 'img', 'font') for f in sorted((PUB / c).rglob('*')) if f.suffix in ('.mp3', '.webp', '.png', '.woff2')]
    return {f.relative_to(PUB).as_posix(): edizione(f)[1:] for f in [*pesanti, *(PUB / x for x in CODICE)]}

CODICE = 'scena.css', 'stile.css', 'scena.js', 'carta3d.js', 'riti.js', 'radio.js', 'ricordo.js', 'app.js', 'icone.svg'
@functools.lru_cache(None)
def firma(f, modificato):
    """Il telefono la ricalcola: se da GitHub arrivasse un file diverso da questo, non lo eseguirebbe."""
    return 'sha384-' + base64.b64encode(hashlib.sha384(f.read_bytes()).digest()).decode()

async def confronta():
    """Chiede a GitHub che cosa ha, e segna i file uguali ai nostri. Vero se ha risposto."""
    loro = {}
    try:
        nostre = await asyncio.to_thread(impronte)
        async with ClientSession(timeout=ClientTimeout(total=8)) as s, s.get(DEPOSITO + 'impronte.json') as r:
            if r.status == 200: loro = dict(await r.json(content_type=None))
    except (ClientError, asyncio.TimeoutError, OSError, ValueError, TypeError):
        pass
    altrove.clear(); pronti.clear()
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

def novita(ws, s, comunque):
    """Il messaggio per un telefono: la prima volta tutto lo stato, poi solo ciò che è cambiato. None se per lui non è cambiato niente."""
    adesso, prima = scrivi(s.pop('adesso')), ws.stato
    ora = {k: scrivi(v) for k, v in s.items()}  # si confrontano i testi: gli originali continuano a cambiare sotto
    fila = lambda d: '{' + ','.join(f'"{k}":{v}' for k, v in (d | dict(adesso=adesso)).items()) + '}'
    if ws.brevi: ws.stato = ora
    if prima is None: return f'{{"t":"stato","s":{fila(ora)}}}'
    nuovo, via = {k: v for k, v in ora.items() if prima.get(k) != v}, [k for k in prima if k not in ora]
    return f'{{"t":"cambia","s":{fila(nuovo)},"via":{scrivi(via)}}}' if nuovo or via or comunque else None

async def diffondi(p, avviso=None, solo=None, chi=None):
    """Aggiorna i telefoni. A chi ha fatto la mossa si risponde sempre, anche se non è cambiato niente."""
    async def uno(ws, *testi):
        for x in testi:
            if x: await spedisci(ws, x)
    posta = []
    for g in solo or p.giocatori:
        ws = fili.get((p.codice, g.id))
        if ws:
            narr = clip(p.narr) if g.id == p.host or p.a_distanza else p.narr | dict(voci=[])  # nella stessa stanza i suoni escono solo dal telefono di chi conduce
            stato = novita(ws, p.vista(g) | dict(narr=narr, adesso=p.pausa or time.time()), g is chi)
            posta.append(uno(ws, stato, avviso and scrivi(dict(t='avviso', testo=avviso))))
    await asyncio.gather(*posta)
    if parlano.get(p.codice): await chi_parla(p)  # è scesa la notte, o qualcuno è morto mentre parlava
    if solo is None: prenota_copia(p)

def telefoni(p):
    return {g.id: fili[p.codice, g.id] for g in p.giocatori if (p.codice, g.id) in fili}

# ---- il gioco a distanza: la voce va da un telefono all'altro e di qui non passa. Il server li presenta fra loro e dice chi ha la parola
parlano = {}  # codice -> chi ha il microfono acceso adesso
async def chi_parla(p, comunque=False):
    prima = parlano.get(p.codice, [])
    ora = [i for i in prima if (g := p.g(i)) and g.online and p.puo_parlare(g)]
    if ora != prima or comunque:
        parlano[p.codice] = ora
        await asyncio.gather(*(manda(ws, 'parla', chi=ora) for ws in telefoni(p).values()))

async def radio(p, g, ws, m):
    if not p.a_distanza: return
    if m['t'] == 'ponti':
        await manda(ws, 'ponti', ponti=await ponti())
    elif m['t'] == 'segnale':
        altro, testo = fili.get((p.codice, str(m.get('a')))), scrivi(m.get('d'))
        if altro and altro is not ws and isinstance(m.get('d'), dict) and len(testo) <= 9000:
            await spedisci(altro, f'{{"t":"segnale","da":"{g.id}","d":{testo}}}')
    else:
        altri = [i for i in parlano.get(p.codice, []) if i != g.id]
        parlano[p.codice] = altri + [g.id] if m.get('su') is True else altri
        await chi_parla(p, True)

# Due telefoni si trovano da soli quasi sempre: gli basta sapere il proprio indirizzo, e glielo dice Cloudflare. Certe reti di cellulare però non lo permettono:
# con una chiave TURN di Cloudflare (TURN_ID e TURN_CHIAVE) lì la voce passa da un loro server, che non può ascoltarla
STUN = [{'urls': ['stun:stun.cloudflare.com:3478']}]
ponte = [0, STUN]  # fino a quando vale, e che cosa vale
async def ponti():
    chi, chiave = os.environ.get('TURN_ID', '').strip(), os.environ.get('TURN_CHIAVE', '').strip()
    if chi and chiave and time.time() > ponte[0]:
        ponte[:] = time.time() + 60, ponte[1]  # se non risponde si riprova fra un minuto, e intanto vale quello che c'è
        try:
            async with ClientSession(timeout=ClientTimeout(total=5)) as s, s.post(f'https://rtc.live.cloudflare.com/v1/turn/keys/{quote(chi, safe="")}/credentials/generate-ice-servers', json=dict(ttl=6 * 3600), headers={'Authorization': f'Bearer {chiave}'}) as r:
                v = (await r.json())['iceServers']
                if r.status in (200, 201) and isinstance(v, list): ponte[:] = time.time() + 3600, v
        except (ClientError, asyncio.TimeoutError, OSError, ValueError, KeyError, TypeError) as e:
            logging.warning('TURN non disponibile: %s', type(e).__name__)
    return ponte[1]

in_salvo = {}  # codice -> copia in partenza
def prenota_copia(p):
    """Più mosse ravvicinate, una copia sola: subito quando cambia la fase, con più calma durante."""
    giro, attesa = asyncio.get_running_loop(), in_salvo.get(p.codice)
    quando = giro.time() + (.4 if any(ws.copia != (p.turno, p.fase) for ws in telefoni(p).values()) else 3)
    if attesa:
        if attesa.when() <= quando: return
        attesa.cancel()
    in_salvo[p.codice] = giro.call_at(quando, lambda: asyncio.ensure_future(metti_in_salvo(p)))

async def metti_in_salvo(p, tutti=False):
    """Affida ai telefoni la copia cifrata della partita. A ogni fase nuova la ricevono tutti; fra una e l'altra bastano chi conduce e un altro,
    perché dopo un riavvio vince comunque la copia più recente (vedi recupera)."""
    attesa = in_salvo.pop(p.codice, None)
    if attesa: attesa.cancel()
    if stanze.get(p.codice) is p:
        copia, ora, chi = salvataggio.chiudi(p.copia()), (p.turno, p.fase), telefoni(p)
        custodi = p.host, next((i for i in chi if i != p.host), None)
        a = [ws for i, ws in chi.items() if tutti or i in custodi or ws.copia != ora]
        for ws in a: ws.copia = ora
        await asyncio.gather(*(manda(ws, 'salva', copia=copia) for ws in a))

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

def tipo_foto(b):
    return 'image/jpeg' if b.startswith(b'\xff\xd8\xff') else 'image/webp' if b[:4] == b'RIFF' and b[8:12] == b'WEBP' else None

def leggi_foto(testo):
    """La foto arriva già rimpicciolita dal telefono, come testo. None se non c'è."""
    if not testo:
        return None
    try:
        b = base64.b64decode(re.sub(r'^data:image/(jpeg|webp);base64,', '', str(testo)), validate=True)
    except ValueError:
        b = b''
    if not tipo_foto(b) or len(b) > 90_000:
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
    if not di_casa(req):
        raise web.HTTPForbidden()
    if collegati[chi_e] >= 100 or sum(collegati.values()) >= 1500:  # un gruppo intero sullo stesso Wi-Fi ci sta comodo
        raise web.HTTPTooManyRequests()
    ws = Filo(heartbeat=20, compress=False, max_msg_size=200_000)
    await ws.prepare(req)
    collegati[chi_e] += 1; ws.chi = chi_e
    p, g, quante, da_quando = None, None, 0, time.time()
    asyncio.get_running_loop().call_later(60, lambda: p is None and asyncio.ensure_future(ws.close()))  # chi si collega e non entra da nessuna parte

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
        if p.a_distanza: await manda(ws, 'parla', chi=parlano.get(p.codice, []))
        await diffondi(p, avviso)

    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            quante += 1
            if quante > 200:  # nessuno tocca lo schermo così in fretta, e a distanza i telefoni si presentano tutti insieme
                if time.time() - da_quando < 10: break
                quante, da_quando = 0, time.time()
            if speso[chi_e] > AL_GIORNO: break
            try:
                m = json.loads(msg.data)
                t = m.get('t')
                if t == 'ping':  # tiene sveglio il server e dice al telefono che la linea è viva
                    await manda(ws, 'pong')
                    continue
                if p is None:
                    ws.brevi = m.get('brevi') is True  # questo telefono sa ricomporre lo stato dai soli cambiamenti
                    if t == 'crea':
                        foto = leggi_foto(m.get('foto'))
                        fai_posto(chi_e)
                        nuova = Partita(nuovo_codice(), regole=m.get('regole'))
                        chi = nuova.entra(m.get('nome'), bool(foto))
                        appendi(nuova, chi, foto)
                        stanze[nuova.codice] = nuova
                        await aggancia(nuova, chi)
                    elif t in ('entra', 'torna'):
                        trovata = cerca(m.get('codice', ''), chi_e, m.get('copia') if t == 'torna' else None)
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
                if t in ('segnale', 'ponti'):
                    await radio(p, g, ws, m)
                    continue
                p.toccata = time.time()
                if t == 'parla':
                    await radio(p, g, ws, m)
                    continue
                avviso = None
                # le mosse portano la fase in cui sono nate: un tocco in ritardo non vale per quella dopo
                if t in ('scegli', 'indica', 'visto', 'avanti', 'forza') and m.get('passo') != p.passo:
                    await diffondi(p, chi=g)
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
                    elif t == 'partenza':
                        p.cambia_partenza(m.get('quale'))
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
                await diffondi(p, avviso, chi=g)
            except Errore as e:
                await manda(ws, 'errore', testo=str(e))
            except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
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
    await metti_in_salvo(p, tutti=True)
    chi = [fili.pop((p.codice, g.id), None) for g in p.giocatori]
    await asyncio.gather(*(manda(ws, 'dorme') for ws in chi))
    await asyncio.gather(*(ws.close() for ws in chi if ws), return_exceptions=True)
    for g in p.giocatori: p.linea(g, False)

async def orologio(app):
    async def giro():
        oggi = None
        while True:
            await asyncio.sleep(.3)
            if oggi != (oggi := time.time() // 86400): speso.clear()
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
            for codice in parlano.keys() - stanze.keys():
                del parlano[codice]
    compito = asyncio.create_task(giro())
    yield
    compito.cancel()

async def saluta(app):
    """Il server sta per spegnersi: ultima copia ai telefoni, che poi si ricollegano da soli."""
    await asyncio.gather(*(metti_in_salvo(p, tutti=True) for p in list(stanze.values())))
    await asyncio.gather(*(ws.close(code=1012) for ws in list(fili.values())), return_exceptions=True)

pronti = {}  # ciò che è uguale per tutti e costa un po' prepararlo: nome -> (quando, che cosa)
def una_volta(nome, fai):
    if nome not in pronti or time.time() - pronti[nome][0] > 2: pronti[nome] = time.time(), fai()
    return pronti[nome][1]

def prepara_pagina():
    # ogni file porta la sua impronta nell'indirizzo: chi è già stato qui non deve richiedere niente
    html, sigla = (PUB / 'index.html').read_text('utf8'), lambda x: firma(PUB / x, (PUB / x).stat().st_mtime_ns)
    nostro = {x: f'/static/{x}{edizione(PUB / x)}' for x in CODICE}
    fuori = all(x in altrove for x in (*CODICE, *(f.relative_to(PUB).as_posix() for f in (PUB / 'font').glob('*.woff2'))))  # codice e caratteri: o tutti da GitHub, o nessuno
    loro = {x: altrove[x] + edizione(PUB / x) for x in CODICE} if fuori else {}
    for x in CODICE:
        if x.endswith('.css') and fuori: html = html.replace(f'href="/static/{x}"', f'href="{loro[x]}" integrity="{sigla(x)}" crossorigin data-qui="{nostro[x]}"')
        else: html = html.replace(f'href="/static/{x}"', f'href="{nostro[x]}"')
    if fuori: html = html.replace('href="/static/font/', f'href="{DEPOSITO}font/')
    if 'img/icona.png' in altrove: html = html.replace('/static/img/icona.png', altrove['img/icona.png'])
    html = html.replace('[/*CODICE*/]', json.dumps([[nostro[x], *([loro[x], sigla(x)] if fuori else [])] for x in CODICE if x.endswith('.js')]))
    dove = DEPOSITO + 'img/' if altrove and all(f.relative_to(PUB).as_posix() in altrove for f in (PUB / 'img').glob('*.*')) else '/static/img/'
    dati = dict(deposito=DEPOSITO if altrove else '', cartella=dove, img=edizione_immagini(), icone=nostro['icone.svg'], ruoli='/api/ruoli' + una_volta('ruoli', prepara_ruoli)[1])
    if fuori: dati |= dict(disegni=loro['icone.svg'], firma=sigla('icone.svg'))
    return html.replace('<html', '<html ' + ' '.join(f'data-{k}="{v}"' for k, v in dati.items()), 1)

def difese(segno):
    """Da dove la pagina può prendere le cose. Tutto il resto, anche se qualcuno riuscisse a infilarcelo, il telefono lo rifiuta."""
    return (f"default-src 'none'; script-src 'self' 'nonce-{segno}' {DEPOSITO}; style-src 'self' 'unsafe-inline' {DEPOSITO}; img-src 'self' data: blob: {DEPOSITO}; font-src 'self' {DEPOSITO}; "
            f"media-src 'self' data: blob: {DEPOSITO}; connect-src 'self' {DEPOSITO}; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

async def pagina(req):
    segno = secrets.token_urlsafe(12)
    return web.Response(text=una_volta('pagina', prepara_pagina).replace('<script>', f'<script nonce="{segno}">'), content_type='text/html', headers={'Cache-Control': 'no-cache', 'Content-Security-Policy': difese(segno)})

async def robots(req):
    # a farsi trovare è la pagina di presentazione, che sta su GitHub: è sempre sveglia e non consuma il traffico del gioco. Qui i motori possono solo leggere che non devono tenerne conto
    return web.Response(text='User-agent: *\nAllow: /$\nDisallow: /\n')

async def stanza(req):
    try: p = cerca(req.match_info['codice'], chi_chiama(req))
    except Errore as e: return web.json_response(dict(errore=str(e)), status=429)
    if not p:
        return web.json_response(dict(esiste=False))
    return web.json_response(dict(esiste=True, iniziata=p.fase != 'lobby', nomi=[g.nome for g in p.giocatori],
                                  assenti=[g.nome for g in p.giocatori if not g.online]))

async def foto(req):
    b = album.get(req.match_info['codice'], {}).get(req.match_info['quale'])
    if not b:
        raise web.HTTPNotFound()
    return web.Response(body=b, content_type=tipo_foto(b), headers={'Cache-Control': 'private, max-age=43200, immutable'})

async def qr(req):
    codice = req.match_info['codice'].upper()
    if codice not in stanze:
        raise web.HTTPNotFound()
    b = io.BytesIO()
    segno.make(f'{indirizzo(req)}/?v={codice}', error='m').save(b, kind='svg', border=0, dark='#0d1826', light=None, omitsize=True)
    return web.Response(body=b.getvalue(), content_type='image/svg+xml', headers={'Cache-Control': 'private, max-age=43200'})

async def ruoli(req):
    testo, segno = una_volta('ruoli', prepara_ruoli)
    return web.Response(text=testo, content_type='application/json', headers={'Cache-Control': 'public, max-age=31536000, immutable' if '?' + req.query_string == segno else 'no-cache'})

def prepara_ruoli():
    def brani(cartella):
        return sorted((f for f in cartella.glob('*') if f.suffix.lower() in ('.mp3', '.m4a', '.ogg', '.wav')), key=lambda f: f.suffix.lower() != '.mp3')
    effetti, lontani, musica = {}, {}, {}
    for cartella, elenco in ((PUB / 'suoni', effetti), (PUB / 'suoni/lontani', lontani)):
        for f in brani(cartella):
            elenco.setdefault(f.stem.rstrip('0123456789').rstrip('-'), []).append(indirizzo_di(f))  # campana-1, campana-2...: varianti dello stesso suono
    for m in ('attesa', 'notte', 'giorno', 'voto', 'finale'):
        musica[m] = [indirizzo_di(f) for f in brani(PUB / 'musica' / m)]
    t = scrivi(dict(ruoli={k: dict(nome=v['nome'], squadra=v['squadra'], testo=v['testo']) for k, v in RUOLI.items()}, effetti=effetti, lontani=lontani, musica=musica, cadute=[indirizzo_di(f) for f in sorted(AUDIO.glob('caduta-*.mp3'))],
                                  carte=[dict(file=c, ruolo=k) for k, v in RUOLI.items() for c in v['carte'] if c != 'retro'],
                                  partenze={k: dict(nome=v['nome'], testo=v['testo']) for k, v in PARTENZE.items()}, regole={k: dict(nome=v[0], scelte=v[1]) for k, v in REGOLE.items()}))
    return t, f'?{zlib.crc32(t.encode()):x}'

def fisso(percorso, chiesta):
    """Vero se l'indirizzo cambia insieme al file, e l'impronta è proprio quella di adesso: solo così si può tenere per sempre."""
    if percorso.endswith('.woff2'): return True
    f = AUDIO / percorso[7:] if percorso.startswith('/audio/') else PUB / percorso[8:]
    return bool(chiesta) and f.is_file() and '?' + chiesta == (edizione_immagini() if f.parent == PUB / 'img' else edizione(f))

@functools.lru_cache(64)
def compresso(f, modificato):
    return gzip.compress(f.read_bytes(), 9, mtime=0)

async def conta(req, r):
    """Quanto pesa ogni risposta, sul conto di chi l'ha chiesta."""
    speso[chi_chiama(req)] += (r.content_length or 0) + 400

@web.middleware
async def intestazioni(req, handler):
    if speso[chi_chiama(req)] > AL_GIORNO:  # oltre il tetto i file li dà soltanto GitHub, che non ha questo problema
        f = req.path.removeprefix('/static/').lstrip('/')
        return web.Response(status=302, headers={'Location': altrove[f]}) if f in altrove else web.Response(status=429, text='Oggi da questo collegamento sono passati troppi dati. Riprova domani.')
    r = await handler(req)
    if not r.prepared:
        leggero = 'gzip' in req.headers.get('Accept-Encoding', '') and r.status == 200
        f = PUB / req.path[8:] if req.path.startswith('/static/') else None
        if leggero and f and f.suffix in ('.js', '.css', '.svg') and f.is_file():
            r = web.Response(body=compresso(f, f.stat().st_mtime_ns), content_type={'.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml'}[f.suffix], charset='utf-8', headers={'Content-Encoding': 'gzip', 'Vary': 'Accept-Encoding'})
        elif leggero and isinstance(r, web.Response) and r.content_type in ('text/html', 'application/json', 'image/svg+xml') and (r.content_length or 0) > 600:
            r.enable_compression(web.ContentCoding.gzip); r.headers['Vary'] = 'Accept-Encoding'
        r.headers.update(DIFESE)
        r.headers['Referrer-Policy'] = 'same-origin'  # a GitHub arrivano le richieste dei file, non il nome di questo sito né il codice del villaggio
        r.headers['X-Robots-Tag'] = 'noindex, nofollow'  # si trova la presentazione su GitHub, non le stanze di chi gioca
        if req.path.startswith(('/static/', '/audio/')):
            r.headers.setdefault('Cache-Control', 'public, max-age=31536000, immutable' if fisso(req.path, req.query_string) else 'no-cache' if req.path.endswith(('.js', '.css', '.svg')) else 'public, max-age=86400')
    return r

DIFESE = {'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Resource-Policy': 'same-origin', 'Strict-Transport-Security': 'max-age=31536000',
          'Permissions-Policy': 'camera=(self), microphone=(self), geolocation=(), payment=(), usb=(), bluetooth=(), display-capture=()'}

def crea_app():
    app = web.Application(middlewares=[intestazioni])
    (AUDIO).mkdir(exist_ok=True)
    app.router.add_get('/', pagina)
    app.router.add_get('/ws', canale)
    app.router.add_get('/robots.txt', robots)
    app.router.add_get('/api/stanza/{codice}', stanza)
    app.router.add_get('/api/ruoli', ruoli)
    app.router.add_get('/qr/{codice}.svg', qr)
    app.router.add_get('/foto/{codice}/{quale}.jpg', foto)
    app.router.add_static('/audio', AUDIO)
    app.router.add_static('/static', PUB)
    app.cleanup_ctx.append(orologio)
    app.cleanup_ctx.append(deposito)
    app.on_shutdown.append(saluta)
    app.on_response_prepare.append(conta)
    return app

if __name__ == '__main__':
    print(f'\n  LUPUS IN FABULA - NARRATOR EDITION\n\n  Apri dal telefono (stessa rete Wi-Fi):  http://{ip_locale()}:{PORTA}\n\n  Per chiudere: Ctrl+C\n', flush=True)
    web.run_app(crea_app(), port=PORTA, print=None)
