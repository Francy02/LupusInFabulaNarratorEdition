"""Registra il narratore con ElevenLabs. La chiave sta nel file .env e non esce da questo computer.
   python voce/registra.py provini          crea qualche voce maschile fantasy da ascoltare
   python voce/registra.py scegli 2b        salva nel tuo account la voce preferita
   python voce/registra.py tutte            registra le frasi che mancano (rilanciabile: non rifà quelle già pronte)
   python voce/registra.py solo alba_uno-3 voto-2   registra soltanto queste
   python voce/registra.py conta            dice quanti caratteri mancano, senza registrare nulla
"""
import asyncio, base64, hashlib, json, os, re, sys
from pathlib import Path
import aiohttp

BASE = Path(__file__).resolve().parent.parent
AUDIO, ORIGINALI, PROVINI, ENV = BASE / 'public/audio', BASE / 'voce/originali', BASE / 'voce/provini', BASE / '.env'
API = 'https://api.elevenlabs.io/v1'
MODELLO = 'eleven_v4'
PERSONAGGI = [
    ('Il vecchio cantastorie', 'Old Italian male storyteller, around 75 years old, native Italian speaker. Deep, warm, gravelly voice, worn by smoke and winters. '
     'Tells dark folk tales by a dying fire: slow pacing, long dramatic pauses, a hint of a cruel smile. Medieval fantasy narrator. Studio quality recording.'),
    ('Il signore della notte', 'Italian man in his fifties, native Italian speaker. Very deep, cavernous bass voice, velvety and menacing, like an ancient vampire lord. '
     'Slow, whispered intensity, perfectly controlled, elegant and dangerous. Dark fantasy narrator. Studio quality recording.'),
    ('Il monaco del villaggio', 'Italian male monk, around 60, native Italian speaker. Low, solemn, hushed voice with a dry, breathy rasp, as if speaking in a cold stone crypt. '
     'Grave, slow, foreboding, every sentence sounds like a warning. Medieval gothic narrator. Studio quality recording.'),
    ('Il banditore', 'Italian man around 45, native Italian speaker. Powerful, dark baritone with a rough edge, theatrical like an epic fantasy trailer. '
     'Commanding, tense, measured pacing, ominous. Studio quality recording.'),
]
PROVA = ("Cala la prima notte sul villaggio. Le lanterne si spengono, una dopo l'altra... e qualcosa, là fuori, ha fame. Chiudete gli occhi. Tutti. "
         "Lupi... aprite gli occhi. Riconoscetevi. E scegliete la vostra preda. Addio, viandante. Il villaggio ha parlato.")

# il tono si scrive all'inizio della frase, fra parentesi; senza, vale quello solito della sua chiave
TONI = dict(calmo='calm, clear voice', racconto='warm storyteller', ironico='dry, sarcastic', divertito='amused, mischievous', severo='stern, commanding',
            triste='sad, weary', inquieto='tense, urgent', solenne='solemn, dramatic', feroce='fierce, growling')

def tono(chiave, voluto=None):
    if voluto: return f'[{TONI[voluto]}] '
    if chiave.startswith('rapida_'):  # il narratore di poche parole: stessi toni, senza lentezze
        k = chiave[7:]; return '[hushed, ominous] ' if k.startswith(('apre_', 'chiude', 'visioni')) else '[grave] ' if k.startswith(('alba_uno', 'alba_molti', 'nome_', 'addio_')) else '[solemn] ' if k.startswith(('vince_', 'eliminato')) else '[storyteller voice] '
    if chiave.startswith(('apre_', 'chiude_', 'chiudete', 'visioni')): return '[low, hushed, ominous] '
    if chiave.startswith(('vince_', 'eliminato', 'voto', 'rivoto')): return '[solemn, dramatic] '
    if chiave.startswith(('addio_', 'alba_uno', 'alba_molti')): return '[grave, slow] '
    return '[deep storyteller voice] '

def env():
    d = {}
    if ENV.exists():
        for r in ENV.read_text(encoding='utf8').splitlines():
            if '=' in r and not r.lstrip().startswith('#'):
                k, v = r.split('=', 1); d[k.strip()] = v.strip().strip('"\'')
    return d

def scrivi_env(chiave, valore):
    righe = [r for r in ENV.read_text(encoding='utf8').splitlines() if not r.startswith(chiave + '=')]
    ENV.write_text('\n'.join(righe + [f'{chiave}={valore}']) + '\n', encoding='utf8')

def elenco():
    """(file, tono, testo) di ogni registrazione."""
    frasi = json.loads((BASE / 'voce/frasi.json').read_text(encoding='utf8'))
    for k, testi in frasi.items():
        if k == 'sogni': continue  # si leggono solo sullo schermo
        for i, t in enumerate(testi):
            voluto = re.match(r'\((\w+)\) ', t); come = tono(k, voluto and voluto[1]); t = t[voluto.end():] if voluto else t
            yield f'{k}-{i}', come, t

async def chiama(s, via, corpo, **query):
    for giro in range(5):
        async with s.post(API + via, json=corpo, params=query) as r:
            if r.status == 200: return await r.read()
            testo = (await r.text())[:400]
            if r.status in (409, 429, 500, 502, 503) and giro < 4: await asyncio.sleep(2 ** giro * 2); continue
            sys.exit(f'ElevenLabs ha risposto {r.status}: {testo}')

async def provini(s):
    PROVINI.mkdir(parents=True, exist_ok=True)
    async def uno(n, nome, descr):
        r = json.loads(await chiama(s, '/text-to-voice/design', dict(voice_description=descr, model_id='eleven_ttv_v4', text=PROVA), output_format='mp3_44100_128'))
        out = []
        for lettera, p in zip('abc', r['previews']):
            (PROVINI / f'{n}{lettera}.mp3').write_bytes(base64.b64decode(p['audio_base_64']))
            out.append(dict(codice=f'{n}{lettera}', nome=nome, descrizione=descr, id=p['generated_voice_id']))
        return out
    tutti = sum(await asyncio.gather(*(uno(i + 1, *p) for i, p in enumerate(PERSONAGGI))), [])
    (PROVINI / 'provini.json').write_text(json.dumps(tutti, ensure_ascii=False, indent=1), encoding='utf8')
    pezzi = ''.join(f'<h2>{nome}</h2>' + ''.join(f'<p><b>{t["codice"]}</b><audio controls preload="none" src="{t["codice"]}.mp3"></audio></p>' for t in tutti if t['nome'] == nome) for nome, _ in PERSONAGGI)
    (PROVINI / 'ascolta.html').write_text('<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Provini del narratore</title>'
        '<style>body{background:#071126;color:#f6dfb3;font:18px Georgia,serif;max-width:560px;margin:auto;padding:24px}h2{margin:28px 0 8px}p{display:flex;gap:16px;align-items:center;margin:8px 0}audio{flex:1}</style>'
        f'<h1>Provini del narratore</h1><p>«{PROVA}»</p>{pezzi}</html>', encoding='utf8')
    print(f'{len(tutti)} provini pronti in voce/provini/ascolta.html')

async def scegli(s, codice):
    t = next((t for t in json.loads((PROVINI / 'provini.json').read_text(encoding='utf8')) if t['codice'] == codice), None) or sys.exit('Codice non trovato.')
    r = json.loads(await chiama(s, '/text-to-voice', dict(voice_name=f'Lupus in Fabula, {t["nome"]}', voice_description=t['descrizione'], generated_voice_id=t['id'])))
    scrivi_env('ELEVENLABS_VOICE_ID', r['voice_id']); print('Voce salvata:', t['nome'])

def mancanti(voce):
    f = AUDIO / 'registrate.json'; fatte = json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
    impronta = lambda come, t: hashlib.sha1(f'{voce}|{MODELLO}|{come}{t}'.encode()).hexdigest()[:12]
    return f, fatte, impronta, [x for x in elenco() if fatte.get(x[0]) != impronta(*x[1:]) or not (AUDIO / f'{x[0]}.mp3').exists()]

async def tutte(s, voce, solo=None):
    AUDIO.mkdir(parents=True, exist_ok=True); ORIGINALI.mkdir(exist_ok=True)
    f, fatte, impronta, da_fare = mancanti(voce)
    if solo: da_fare = [x for x in da_fare if x[0] in solo]
    limite, quante = asyncio.Semaphore(3), 0
    async def una(n, come, t):
        nonlocal quante
        async with limite:
            corpo = dict(text=come + t, model_id=MODELLO, language_code='it', voice_settings=dict(stability=.5, similarity_boost=.8, speed=1.04 if n.startswith('rapida_') else .92))
            suono = await chiama(s, f'/text-to-speech/{voce}', corpo, output_format='mp3_44100_128')
            for dove in (ORIGINALI, AUDIO): (dove / f'{n}.mp3').write_bytes(suono)
            fatte[n] = impronta(come, t); quante += 1; f.write_text(json.dumps(fatte, indent=0), encoding='utf8')
            print(f'{quante}/{len(da_fare)} {n}', flush=True)
    await asyncio.gather(*(una(*x) for x in da_fare)); print(f'{quante} frasi registrate.' + (f'\nOra portale al volume delle altre: python strumenti/livella.py voci {" ".join(x[0] for x in da_fare)}' if quante else ''))

async def main():
    cosa = sys.argv[1] if len(sys.argv) > 1 else ''
    if cosa == 'conta':
        x, m = list(elenco()), mancanti(env().get('ELEVENLABS_VOICE_ID'))[3]; print(f'{len(x)} registrazioni in tutto. Ne mancano {len(m)}: {sum(len(c + t) for _, c, t in m)} caratteri.'); return
    e = env(); chiave = os.environ.get('ELEVENLABS_API_KEY') or e.get('ELEVENLABS_API_KEY')
    if not chiave: sys.exit('Manca la chiave: aprila dal tuo account ElevenLabs e incollala nel file .env')
    async with aiohttp.ClientSession(headers={'xi-api-key': chiave}, timeout=aiohttp.ClientTimeout(total=120)) as s:
        if cosa == 'provini': await provini(s)
        elif cosa == 'scegli' and len(sys.argv) > 2: await scegli(s, sys.argv[2])
        elif cosa == 'tutte': await tutte(s, e.get('ELEVENLABS_VOICE_ID') or sys.exit('Prima scegli una voce fra i provini.'))
        elif cosa == 'solo': await tutte(s, e['ELEVENLABS_VOICE_ID'], sys.argv[2:])
        else: print(__doc__)
if __name__ == '__main__': asyncio.run(main())
