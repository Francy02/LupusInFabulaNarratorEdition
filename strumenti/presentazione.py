"""Scrive le pagine di presentazione che stanno su GitHub Pages, quelle che si trovano con i motori di ricerca:
   index.html (italiano), en/index.html (inglese), regole/index.html e sitemap.xml.
   python strumenti/presentazione.py
Il testo sta già dentro le pagine, senza aspettare JavaScript: così lo leggono anche i motori di ricerca. Le pagine non si ritoccano a mano, si cambia qui."""
import datetime, html, json, sys
from pathlib import Path
CASA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CASA))
from gioco import MAX_GIOCATORI, MIN_GIOCATORI, REGOLE, RUOLI, composizione_consigliata

SITO = 'https://francy02.github.io/LupusInFabulaNarratorEdition/'
GIOCA = 'https://lupus-narrator-edition.onrender.com/'
REPO = 'https://github.com/Francy02/LupusInFabulaNarratorEdition'
VERIFICA = {}  # i codici con cui Google e Bing riconoscono il proprietario: {'google-site-verification': '…', 'msvalidate.01': '…'}

STILE = '''@font-face{font-family:Libertinus;font-weight:700;font-display:swap;src:url(@public/font/libertinus-serif-latin-700-normal.woff2) format("woff2")}
@font-face{font-family:Libertinus;font-weight:400;font-display:swap;src:url(@public/font/libertinus-serif-latin-400-normal.woff2) format("woff2")}
@font-face{font-family:Libertinus;font-weight:400;font-style:italic;font-display:swap;src:url(@public/font/libertinus-serif-latin-400-italic.woff2) format("woff2")}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;color:#e9dfca;font:400 17px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;position:relative;overflow-x:hidden}
img{display:block;pointer-events:none;-webkit-user-drag:none}a{color:#f4c56b}button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer}
:focus-visible{outline:2px solid #f4c56b;outline-offset:3px}
.lingua{position:absolute;z-index:3;right:calc(18px + env(safe-area-inset-right));top:calc(10px + env(safe-area-inset-top));min-height:44px;padding:0 6px;display:grid;place-items:center;color:#f4c56b;font-weight:600;font-size:15px;text-decoration:none}.lingua.casa{right:auto;left:calc(18px + env(safe-area-inset-left))}
main{max-width:1080px;margin:auto;padding:0 20px calc(40px + env(safe-area-inset-bottom));display:grid;justify-items:center;text-align:center}
h1{margin:clamp(210px,50vw,262px) 0 0;font:700 clamp(74px,21vw,118px)/.86 Libertinus,serif;letter-spacing:-.02em;color:#ffe9c2;text-shadow:0 3px 0 #7a4413,0 8px 30px #040a18}
h1 i{display:block;font-size:.5em;font-weight:400;letter-spacing:0;color:#f4c56b;margin-top:.14em;text-shadow:0 2px 0 #5b300c,0 6px 24px #040a18}
h1 small{display:block;margin-top:.9em;font-size:max(13px,.15em);line-height:1;font-weight:700;letter-spacing:.24em;text-indent:.24em;text-transform:uppercase;text-shadow:0 2px 8px #040a18}
.dice{max-width:26em;margin:clamp(118px,30vw,186px) 0 24px;font-size:19px;text-wrap:balance}
.vai{display:flex;flex-wrap:wrap;gap:12px;justify-content:center}
.vai a{min-height:54px;padding:0 26px;display:grid;place-items:center;border-radius:15px;font:700 20px/1 Libertinus,serif;text-decoration:none;color:#f5ead2;background:linear-gradient(#30384a,#222938);box-shadow:0 4px 0 #10141d,inset 0 1px #ffffff1a}
.vai a:first-child{color:#2a1703;background:linear-gradient(#ffd083,#efa63c);box-shadow:0 4px 0 #9c6116,inset 0 1px #fff6}
.vai a:active{transform:translateY(3px)}
h2{margin:64px 0 6px;font:700 32px/1.15 Libertinus,serif;color:#f5ead2;text-wrap:balance}.nota{margin:0 0 22px;color:#a8acba;font-size:16px}
.c3d{position:relative;width:min(72vw,310px);aspect-ratio:941/1672;perspective:1100px;touch-action:pan-y;cursor:grab}
.dipinta{position:absolute;left:-14%;top:-9.12%;width:128%;height:118.24%;pointer-events:none}
.ombra{position:absolute;inset:3% 4% 0;border-radius:10%;background:#000;filter:blur(20px);opacity:.62;pointer-events:none}
.corpo{position:absolute;inset:0;transform-style:preserve-3d}.viva .corpo{visibility:hidden}.attesa .corpo,.attesa .ombra{opacity:0}
.lato{position:absolute;inset:0;width:100%;height:100%;border-radius:3.4%/1.9%;-webkit-backface-visibility:hidden;backface-visibility:hidden}.lato.b{transform:rotateY(180deg)}
.che{min-height:7.2em;margin:26px 0 0;max-width:25em}.che b{display:block;font:700 26px/1.2 Libertinus,serif;color:#f4c56b}
.striscia{display:flex;gap:11px;max-width:min(100vw,1080px);overflow-x:auto;padding:12px 20px 16px;margin:6px -20px 0;scrollbar-width:none}.striscia::-webkit-scrollbar{display:none}
.striscia button{flex:none;width:54px;opacity:.55;transition:opacity .2s,transform .2s;border-radius:4px}.striscia img{width:100%;height:auto;border-radius:7%/4%}
.striscia [aria-pressed=true]{opacity:1;transform:translateY(-6px)}.striscia [aria-pressed=true] img{box-shadow:0 0 0 2.5px #e9a83f,0 8px 18px #000a}
.passi{list-style:none;padding:0;margin:22px 0 0;display:grid;gap:14px;counter-reset:n;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));width:100%;text-align:left}
.passi li{counter-increment:n;padding:18px 20px;border-radius:18px;background:#1a2133;box-shadow:inset 0 0 0 1px #ffffff14}.passi li::before{content:counter(n);display:block;font:700 34px/1 Libertinus,serif;color:#f4c56b;margin-bottom:8px}
.domande{width:100%;max-width:40em;text-align:left;margin-top:18px}.domande details{border-top:1px solid #ffffff1c}.domande details:last-child{border-bottom:1px solid #ffffff1c}
.domande summary{min-height:56px;display:flex;align-items:center;justify-content:space-between;gap:16px;cursor:pointer;font:700 19px/1.25 Libertinus,serif;color:#f5ead2;list-style:none}.domande summary::-webkit-details-marker{display:none}
.domande summary::after{content:"";flex:none;width:9px;height:9px;border:solid #f4c56b;border-width:0 2px 2px 0;transform:rotate(45deg) translate(-3px,-3px);transition:transform .2s}.domande [open] summary::after{transform:rotate(225deg) translate(-2px,-2px)}
.domande details p{margin:0 0 18px}
footer{margin-top:60px;color:#a8acba;font-size:15px;max-width:36em}footer a{display:inline-block;padding:4px 0}
.testo h1{font-size:clamp(40px,11vw,64px);line-height:1;margin:clamp(150px,38vw,190px) 0 clamp(132px,35vw,190px);text-wrap:balance}
.testo section{width:100%;max-width:40em;text-align:left}.testo h2{margin-top:52px}.testo p{margin:10px 0}.testo .vai{justify-content:flex-start;margin:22px 0}
.ruoli{list-style:none;margin:18px 0 0;padding:0}.ruoli li{display:grid;grid-template-columns:62px 1fr;gap:0 16px;align-items:center;padding:14px 0;border-top:1px solid #ffffff1c}.ruoli img{width:62px;height:auto;border-radius:7%/4%}
.ruoli h3{margin:0;font:700 22px/1.2 Libertinus,serif;color:#f4c56b}.ruoli h3 small{font:600 14px/1 system-ui,sans-serif;color:#a8acba;margin-left:8px}.ruoli p{margin:4px 0 0}
table{width:100%;border-collapse:collapse;margin:16px 0;font-variant-numeric:tabular-nums}th{color:#a8acba;font-size:14px;font-weight:600}th,td{text-align:left;padding:10px 12px 10px 0;border-bottom:1px solid #ffffff1c;vertical-align:top}td:nth-child(-n+2){font-weight:700;color:#f5ead2}
@media (min-width:820px){.carte{display:grid;grid-template-columns:330px 24em;gap:0 64px;align-items:center;justify-content:center;text-align:left}.carte .che{margin:0}.carte .c3d{justify-self:center}}'''

def pagina(lingua, dove, titolo, descrive, corpo, fondo, dati, alba=''):
    """Una pagina intera. «@» all'inizio di un indirizzo è la strada per tornare alla cartella principale."""
    su, t, d = '../' * dove.count('/'), html.escape(titolo), html.escape(descrive)
    altre = ''.join(f'<link rel="alternate" hreflang="{k}" href="{SITO}{v}">\n' for k, v in (('it', ''), ('en', 'en/'), ('x-default', ''))) if dove in ('', 'en/') else ''
    verifica = ''.join(f'<meta name="{k}" content="{html.escape(v)}">\n' for k, v in VERIFICA.items())
    testo = f'''<!doctype html>
<html lang="{lingua}">
<head>
<meta charset="utf-8">
<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{SITO}{dove}">
{altre}{verifica}<meta property="og:site_name" content="Lupus in Fabula – Narrator Edition">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:image" content="{SITO}docs/images/social.jpg">
<meta property="og:url" content="{SITO}{dove}">
<meta property="og:type" content="website">
<meta property="og:locale" content="{'it_IT' if lingua == 'it' else 'en_US'}">
<meta name="twitter:card" content="summary_large_image">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#050b1c">
<link rel="icon" type="image/png" href="@public/img/icona.png">
<link rel="apple-touch-icon" href="@public/img/icona.png">
<link rel="stylesheet" href="@public/scena.css">
<script type="application/ld+json">{json.dumps({'@context': 'https://schema.org', '@graph': dati}, ensure_ascii=False).replace('<', chr(92) + 'u003c')}</script>
<style>
{STILE}
</style>
</head>
<body>
<div id="scena" aria-hidden="true"></div>
{corpo}
<script src="@public/scena.js"></script>
{fondo}
<script>
// il gioco dorme quando nessuno lo usa, e per svegliarsi gli serve un minuto: appena qualcuno tocca la pagina lo si chiama, così è pronto prima
addEventListener('pointerdown', () => fetch('{GIOCA}robots.txt', {{ mode: 'no-cors' }}).catch(() => {{ }}), {{ once: true }})
const villaggio = () => {{ const h = document.querySelector('h1').getBoundingClientRect(), w = innerWidth; Scena.mostra('{alba or 'notte'}', {{ n: w > 800 ? 18 : 11, orizzonte: Math.round(h.bottom + scrollY + Math.min(132, w * .24)), astro: {{ x: 50, y: w > 800 ? .24 : .25, w: Math.min(170, w * .4) }} }}) }}
villaggio(); document.fonts?.ready.then(villaggio); addEventListener('resize', villaggio)
</script>
</body>
</html>
'''
    f = CASA / dove / 'index.html'; f.parent.mkdir(exist_ok=True); f.write_bytes(testo.replace('"@', '"' + su).replace('(@', '(' + su).encode('utf8'))

GIOCO = {'@type': ['VideoGame', 'WebApplication'], '@id': SITO + '#gioco', 'name': 'Lupus in Fabula – Narrator Edition', 'alternateName': ['Lupus in Fabula', 'Lupus in Fabula online', 'Lupi e contadini'], 'url': SITO, 'image': SITO + 'docs/images/social.jpg',
         'genre': ['Party game', 'Social deduction'], 'inLanguage': 'it', 'gamePlatform': ['iOS', 'Android', 'Web browser'], 'operatingSystem': 'Any', 'applicationCategory': 'GameApplication', 'playMode': 'MultiPlayer',
         'numberOfPlayers': {'@type': 'QuantitativeValue', 'minValue': MIN_GIOCATORI, 'maxValue': MAX_GIOCATORI}, 'isAccessibleForFree': True, 'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'EUR', 'url': GIOCA},
         'author': {'@type': 'Person', 'name': 'Francy02', 'url': 'https://github.com/Francy02'}, 'sameAs': REPO}

CARTE = ['lupo-aldrico', 'veggente-selene', 'strega-malvina', 'medium-lazzaro', 'cavaliere-baldovino', 'pazzo-zanni', 'gufo-prospero', 'cacciatore-tancredi', 'indemoniato-fosco', 'massone-odilia', 'massone-ermete', 'lupo-ysolda', 'contadino-ginevra', 'criceto-nocciolo', 'lupo-griselda', 'contadino-bastiano']
BREVI = {
    'lupo': ('Lupo', 'Ogni notte il branco sceglie una preda.', 'Wolf', 'Every night the pack chooses a prey.'),
    'gufo': ('Gufo', 'Marchia una persona: per quella notte il Veggente la vede cattiva.', 'Owl', 'Marks a person: for that night the Seer sees them as bad.'),
    'strega': ('Strega', 'Sta con i lupi, e ogni notte scopre se una persona è dei buoni.', 'Witch', 'Plays for the wolves, and every night finds out if a person is on the good side.'),
    'indemoniato': ('Indemoniato', 'Vince se vincono i lupi, che però non sanno chi è.', 'Possessed', 'Wins if the wolves win, but they do not know who it is.'),
    'veggente': ('Veggente', 'Ogni notte scopre se una persona è buona o cattiva.', 'Seer', 'Every night finds out if a person is good or bad.'),
    'medium': ('Medium', 'La notte dopo un rogo, uno spirito gli dice se il condannato era un lupo.', 'Medium', 'The night after somebody is burnt, a spirit tells them if it was a wolf.'),
    'cavaliere': ('Cavaliere', 'Ogni notte protegge qualcuno, mai la stessa persona due volte di fila.', 'Knight', 'Every night protects somebody, never the same person twice in a row.'),
    'cacciatore': ('Cacciatore', 'Ha un colpo solo in tutta la partita, e lo spara di notte.', 'Hunter', 'Has only one shot in the whole game, and fires it at night.'),
    'massone': ('Massone', 'Sono due, e la prima notte si riconoscono.', 'Mason', 'There are two, and they recognise each other on the first night.'),
    'contadino': ('Contadino', 'Non ha poteri: discute e vota.', 'Villager', 'Has no powers: talks and votes.'),
    'pazzo': ('Pazzo', 'Vince da solo se il villaggio lo manda al rogo.', 'Fool', 'Wins alone if the village sends them to the stake.'),
    'criceto': ('Criceto Mannaro', 'Se arriva vivo alla fine, ruba la vittoria a tutti.', 'Werehamster', 'If still alive at the end, steals the victory from everybody.')}

T = {
  'it': dict(dove='', altra='English', la='en', titolo='Lupus in Fabula online: gratis sul telefono, con narratore',
    descrive='Gioca a Lupus in Fabula con gli amici, gratis e senza scaricare niente: la carta è sul telefono e una voce chiama la notte. Da 5 a 18 persone, anche a distanza.',
    dice='Ognuno tiene la sua carta sul telefono, e una voce chiama la notte. Nessuno resta fuori a fare il narratore.', gioca='Gioca ora', leggi='Regole e ruoli', carte='Sedici carte, dodici ruoli', gira='Trascina la carta per girarla.', come='Com’è una serata',
    passi=['Uno crea il villaggio. Gli altri inquadrano un codice ed entrano, senza installare niente.', 'Ognuno scopre in segreto chi è: lupo, veggente, contadino…', 'Di notte gli occhi si chiudono. La voce chiama i ruoli, e chi è chiamato sceglie.', 'All’alba manca qualcuno. Si parla, si accusa, si vota.'],
    domande='Domande', d=[
      ('Serve un narratore?', 'No. Il telefono di chi conduce chiama la notte con una voce registrata, e chi conduce gioca come gli altri.'),
      ('Va bene per chi non ha mai giocato?', 'Sì. Chi conduce sceglie «Prima volta»: pochi ruoli, la voce spiega le regole in un minuto, e la prima notte non muore nessuno.'),
      ('In quanti si gioca?', f'Da {MIN_GIOCATORI} a {MAX_GIOCATORI}. Da otto in su ci sono più ruoli speciali, e il mazzo si adatta da solo al numero di persone.'),
      ('Si può giocare a distanza?', 'Sì. Chi conduce accende il gioco a distanza: la voce del narratore esce da tutti i telefoni, e per parlare si tiene premuto un tasto.'),
      ('Quanto costa?', 'Niente. Non c’è pubblicità e non serve iscriversi.'),
      ('Serve scaricare un’app?', 'No, si apre nel browser. Va bene un iPhone con iOS 16.4 o più recente, oppure un Android con Chrome aggiornato.'),
      ('È il gioco in scatola?', 'No. È la mia versione del classico gioco dei lupi e dei contadini, con carte disegnate per questo progetto. Non ha legami con nessun editore.')],
    fondo=f'In italiano, per iPhone, Android e computer.<br>Di Francy02 · <a href="@regole/">Regole</a> · <a href="{REPO}/blob/main/README.it.md">Il progetto</a> · <a href="{REPO}/blob/main/README.it.md#installazione">Sul tuo computer</a> · <a href="{REPO}/blob/main/CREDITS.it.md">Crediti</a> · <a href="{REPO}/blob/main/LICENSE">Licenza</a>'),
  'en': dict(dove='en/', altra='Italiano', la='it', titolo='Lupus in Fabula: Werewolf on your phones, with a narrator',
    descrive='The Italian party game of wolves and villagers, free in the browser: your card is on your phone and a recorded voice calls the night. From 5 to 18 players.',
    dice='Everybody holds their card on their phone, and a voice calls the night. Nobody has to stay out to be the narrator.', gioca='Play now', leggi='How to host it', carte='Sixteen cards, twelve roles', gira='Drag the card to turn it.', come='What an evening looks like',
    passi=['One of you creates the village. The others scan a code and come in, with nothing to install.', 'Everybody finds out in secret who they are: wolf, seer, villager…', 'At night all eyes are closed. The voice calls the roles, and who is called chooses.', 'At dawn somebody is missing. You talk, accuse and vote.'],
    domande='Questions', d=[
      ('Do we need a narrator?', 'No. The host’s phone calls the night with a recorded voice, and the host plays like everybody else.'),
      ('Is it good for beginners?', 'Yes. The host chooses «Prima volta»: few roles, the voice explains the rules in a minute, and nobody dies on the first night.'),
      ('How many players?', f'From {MIN_GIOCATORI} to {MAX_GIOCATORI}. From eight up there are more special roles, and the deck adapts to the number of people.'),
      ('Can we play from different places?', 'Yes. The host turns on remote play: the narrator speaks from every phone, and you hold a button to talk.'),
      ('Which language is it in?', 'The game and the voice are in Italian.'),
      ('What does it cost?', 'Nothing. There are no ads and no account.')],
    fondo=f'For iPhone, Android and computers.<br>By Francy02 · <a href="{REPO}#readme">The project</a> · <a href="{REPO}/blob/main/CREDITS.md">Credits</a> · <a href="{REPO}/blob/main/LICENSE">License</a>')}

def presentazione(lingua):
    t, k = T[lingua], 0 if lingua == 'it' else 2
    ruolo = lambda c: BREVI[c.split('-')[0]][k:k + 2]
    nome = lambda c: c.split('-')[1].capitalize()
    strisce = ''.join(f'<button data-c="{c}" aria-pressed="{"true" if c == CARTE[0] else "false"}" aria-label="{nome(c)}, {ruolo(c)[0]}"><img src="@public/img/mini-{c}.webp" alt="" loading="lazy" width="54" height="96"></button>' for c in CARTE)
    corpo = f'''<a class="lingua" href="@{T[t['la']]['dove'] or './'}" lang="{t['la']}" hreflang="{t['la']}">{t['altra']}</a>
<main>
<h1>Lupus<i>in Fabula</i><small>Narrator Edition</small></h1>
<p class="dice">{t['dice']}</p>
<div class="vai"><a href="{GIOCA}">{t['gioca']}</a><a href="{'@regole/' if lingua == 'it' else REPO + '#install'}">{t['leggi']}</a></div>
<h2>{t['carte']}</h2><p class="nota">{t['gira']}</p>
<div class="carte"><div id="carta"></div><p class="che" id="che" aria-live="polite"><b>{ruolo(CARTE[0])[0]}</b>{ruolo(CARTE[0])[1]}</p></div>
<div class="striscia" id="striscia">{strisce}</div>
<h2>{t['come']}</h2>
<ol class="passi">{''.join(f'<li>{x}</li>' for x in t['passi'])}</ol>
<h2>{t['domande']}</h2>
<div class="domande">{''.join(f'<details><summary>{a}</summary><p>{b}</p></details>' for a, b in t['d'])}</div>
<footer>{t['fondo']}</footer>
</main>'''
    fondo = f'''<script>
// la stessa carta tridimensionale del gioco, con le immagini di questa cartella
const immagine = n => `{'../' * t['dove'].count('/')}public/img/${{n}}.webp`, lontano = () => false, guasto = () => {{ }}
</script>
<script src="@public/carta3d.js"></script>
<script>
'use strict'
const RUOLI = {json.dumps({r: v[k:k + 2] for r, v in BREVI.items()}, ensure_ascii=False)}
const $ = s => document.querySelector(s)
function apri(c) {{
  $('#carta').innerHTML = carta3d(c); Carta3D.monta($('#carta')); const r = RUOLI[c.split('-')[0]]; $('#che').innerHTML = `<b>${{r[0]}}</b>${{r[1]}}`
  for (const b of $('#striscia').children) b.setAttribute('aria-pressed', b.dataset.c === c)
}}
$('#striscia').onclick = e => {{ const b = e.target.closest('button'); if (b) {{ apri(b.dataset.c); b.scrollIntoView({{ behavior: 'smooth', block: 'nearest', inline: 'center' }}) }} }}
apri('{CARTE[0]}')
</script>'''
    pagina(lingua, t['dove'], t['titolo'], t['descrive'], corpo, fondo, [GIOCO, {'@type': 'WebSite', 'name': 'Lupus in Fabula – Narrator Edition', 'alternateName': 'Lupus in Fabula', 'url': SITO, 'inLanguage': ['it', 'en']}])

def regole():
    squadra = {'lupi': 'con i lupi', 'buoni': 'con il villaggio'}
    ruoli = ''.join(f'<li><img src="@public/img/mini-{v["carte"][0]}.webp" alt="La carta del ruolo {v["nome"]}" loading="lazy" width="62" height="110"><div><h3>{v["nome"]}<small>{squadra.get(v["squadra"], "da solo")}</small></h3><p>{v["testo"]}</p></div></li>' for v in RUOLI.values())
    def riga(n):
        c = composizione_consigliata(n); altri = [RUOLI[r]['nome'] if c[r] == 1 else f'{c[r]} {"Massoni" if r == "massone" else RUOLI[r]["nome"]}' for r in RUOLI if r != 'lupo' and c.get(r)]
        return f'<tr><td>{n}</td><td>{c["lupo"]}</td><td>{", ".join([*altri, f"{n - sum(c.values())} Contadini"] if n - sum(c.values()) != 1 else [*altri, "1 Contadino"])}</td></tr>'
    varianti = ''.join(f'<details><summary>{REGOLE[r][0]}</summary><p>{"; oppure ".join((x[0].lower() if i else x[0]) + x[1:] for i, x in enumerate(REGOLE[r][1].values()))}.</p></details>' for r in ('narratore', 'morti', 'ultimo', 'ballottaggio', 'difesa', 'pari_finale', 'voti', 'prima_notte', 'protegge_se', 'indemoniato', 'criceto_lupi'))
    corpo = f'''<a class="lingua casa" href="@./">Lupus in Fabula</a>
<main class="testo">
<h1>Le regole di Lupus in Fabula</h1>
<section>
<p>Lupus in Fabula è un gioco di gruppo in cui pochi lupi si nascondono in un villaggio. I lupi sanno chi sono, gli altri no. Di notte i lupi eliminano qualcuno, di giorno il villaggio discute e vota chi mandare al rogo.</p>
<p>Qui trovi le regole, tutti i ruoli e quanti lupi servono. Per giocare non hai bisogno di carte né di un narratore: bastano i telefoni.</p>
<div class="vai"><a href="{GIOCA}">Gioca ora</a></div>
</section>
<section><h2>Prima di cominciare</h2>
<p>Servono da {MIN_GIOCATORI} a {MAX_GIOCATORI} persone. Ognuno riceve una carta e la guarda da solo: dice chi è, e non la mostra a nessuno fino alla fine.</p>
<p>Nella versione classica uno fa il narratore e non gioca. Con questo gioco la voce la mette un telefono, così giocate tutti.</p></section>
<section><h2>La notte</h2>
<p>Tutti chiudono gli occhi. Il narratore chiama i ruoli uno alla volta, e solo chi è chiamato li apre e fa la sua scelta in silenzio. I lupi si mettono d’accordo su una preda, il Veggente scruta una persona, il Cavaliere ne protegge un’altra. Se di giorno qualcuno è finito al rogo, il Medium scopre se era un lupo.</p></section>
<section><h2>Il giorno</h2>
<p>All’alba si scopre chi è morto. Poi si parla: ci si difende, si accusa, si mente. Quando il tempo finisce si vota, e chi riceve più voti lascia il gioco. Di regola i più votati vanno al ballottaggio: prima ognuno ha 30 secondi per difendersi, poi votano gli altri.</p>
<p>Chi muore non dice che ruolo aveva. Le carte si scoprono tutte insieme a partita finita. Solo il Medium sa qualcosa prima, e può dirlo o tenerselo.</p></section>
<section><h2>Chi vince</h2>
<p><b>Il villaggio</b> vince quando non resta nessun lupo. <b>I lupi</b> vincono quando sono almeno quanti tutti gli altri. Il Pazzo vince da solo se lo mandate al rogo, e il Criceto Mannaro ruba la vittoria a tutti se arriva vivo alla fine.</p></section>
<section><h2>I ruoli</h2><ul class="ruoli">{ruoli}</ul></section>
<section><h2>Quanti lupi servono</h2>
<p>È il mazzo «Classica», quello da cui si parte. Ce ne sono altri due già pronti: «Prima volta», con pochi ruoli, ed «Esperti», con il Medium e tutti quelli che ci stanno. Chi conduce può cambiare ogni carta.</p>
<table><thead><tr><th>Giocatori</th><th>Lupi</th><th>Gli altri</th></tr></thead><tbody>{''.join(riga(n) for n in range(MIN_GIOCATORI, MAX_GIOCATORI + 1))}</tbody></table></section>
<section><h2>Le varianti</h2>
<p>Ogni gruppo ha le sue abitudini. Queste si scelgono prima di cominciare; la prima di ogni riga è quella di partenza.</p>
<div class="domande">{varianti}</div>
<div class="vai"><a href="{GIOCA}">Gioca ora</a></div></section>
<footer>Di Francy02 · <a href="@./">Presentazione</a> · <a href="{REPO}/blob/main/README.it.md">Il progetto</a> · <a href="{REPO}/blob/main/CREDITS.it.md">Crediti</a> · <a href="{REPO}/blob/main/LICENSE">Licenza</a></footer>
</main>'''
    briciole = {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': 1, 'name': 'Lupus in Fabula', 'item': SITO}, {'@type': 'ListItem', 'position': 2, 'name': 'Regole', 'item': SITO + 'regole/'}]}
    pagina('it', 'regole/', 'Lupus in Fabula: regole, ruoli e quanti lupi servono', 'Le regole di Lupus in Fabula in due minuti: la notte, il giorno, che cosa fanno i dodici ruoli, chi vince e quanti lupi servono da 5 a 18 giocatori.',
           corpo, '', [briciole, {'@type': 'Article', 'headline': 'Le regole di Lupus in Fabula', 'inLanguage': 'it', 'image': SITO + 'docs/images/social.jpg', 'mainEntityOfPage': SITO + 'regole/', 'author': GIOCO['author'], 'about': {'@id': SITO + '#gioco'}}], 'crepuscolo')

if __name__ == '__main__':
    presentazione('it'); presentazione('en'); regole()
    oggi = datetime.date.today().isoformat()
    (CASA / 'sitemap.xml').write_bytes(('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{SITO}{d}</loc><lastmod>{oggi}</lastmod></url>\n' for d in ('', 'regole/', 'en/')) + '</urlset>\n').encode('utf8'))
    print('pagine scritte')
