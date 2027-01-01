"""Porta voci, suoni e musiche al volume giusto, scrivendolo dentro i file: su iPhone un sito non può cambiare il volume.
   python strumenti/livella.py            tutto        (serve numpy e Windows)
   python strumenti/livella.py voci       solo voci, suoni o musiche
   python strumenti/livella.py misura     controlla i file pronti, senza toccare nulla
Il volume si misura in LUFS, come fanno radio e servizi di streaming: conta quanto un suono sembra forte, non i picchi.
Gli originali non si toccano: voce/originali, musica-originali; i suoni li calcola crea_effetti.py."""
import json, subprocess, sys, tempfile, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
BASE = Path(__file__).resolve().parent.parent
AUDIO, ORIGINALI, SUONI, MUSICA, GREZZA = BASE / 'public/audio', BASE / 'voce/originali', BASE / 'public/suoni', BASE / 'public/musica', BASE / 'musica-originali'
VOCE, SFONDO, LONTANO = -16., -28., -31.  # la voce comanda; la musica le sta 12 dB sotto; i rumori lontani ancora meno
# i suoni che annunciano un momento stanno poco sotto la voce; quelli che si ripetono spesso, di più
SUONO = dict(tocco=-27, grilli=-36, ramo=-24, battito=-22, orologio=-24, colpo=-19, tuono=-20, vento=-24, sfera=-22, sonagli=-22, uccelli=-24, ruota=-23, chiavi=-22, scalpello=-22)
INTORNO = ['civetta', 'vento', 'ramo', 'porta', 'passi', 'lontano', 'tuono', 'corvo', 'uccelli', 'martello', 'rintocco']  # anche in versione lontana
# brano -> (file originale, secondi da tenere): un tempo di sinfonia intero sarebbe lungo da scaricare e non finirebbe mai
BRANI = {'attesa/saint-saens-danse-macabre': ('attesa', None), 'attesa/dvorak-molto-vivace': ('attesa-dvorak-scherzo', 420),
         'notte/grieg-la-morte-di-ase': ('notte', None), 'notte/satie-gnossienne-1': ('notte-gnossienne-1', None), 'notte/satie-gnossienne-3': ('notte-gnossienne-3', None),
         'giorno/grieg-holberg-aria': ('giorno', None), 'giorno/dvorak-largo': ('giorno-dvorak-largo', 420),
         'voto/grieg-antro-del-re-della-montagna': ('voto', None), 'voto/chopin-marcia-funebre-op72': ('voto-chopin-op72', None), 'voto/chopin-marcia-funebre-sonata': ('voto-chopin-sonata', 420),
         'finale/grieg-il-mattino': ('finale', None), 'finale/dvorak-allegro-con-fuoco': ('finale-dvorak-allegro', 420)}
SR = 44100

def converti(coppie, quanti=4):
    """Tante conversioni in pochi processi."""
    coppie = list(coppie)
    with tempfile.TemporaryDirectory() as t, ThreadPoolExecutor(quanti) as e:
        def gruppo(i):
            f = Path(t) / f'{i}.txt'; f.write_text('\n'.join(f'{a}|{b}' for a, b in coppie[i::quanti]), encoding='utf-8-sig')
            if coppie[i::quanti]: subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(BASE / 'strumenti/converti_audio.ps1'), '-Elenco', str(f)], check=True)
        list(e.map(gruppo, range(quanti)))
def leggi(f):
    with wave.open(str(f)) as w: return np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()).astype(np.float32) / 32768, w.getframerate()
def scrivi(f, x, sr=SR):
    with wave.open(str(f), 'wb') as w: w.setnchannels(x.shape[1]); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())

def _biquad(b, a, f, sr):
    z = np.exp(-2j * np.pi * f / sr); return (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
def blocchi(x, sr):
    """Volume percepito di ogni finestra di 0,4 s (ITU-R BS.1770, coefficienti a 48 kHz)."""
    out = 0; n = max(len(x), int(.4 * sr) + 1); f = np.fft.rfftfreq(n, 1 / sr); f = np.minimum(f, 23000)
    H = np.abs(_biquad((1.53512485958697, -2.69169618940638, 1.19839281085285), (1, -1.69065929318241, .73248077421585), f, 48000) * _biquad((1, -2, 1), (1, -1.99004745483398, .99007225036621), f, 48000))
    canali = x if x.shape[1] == 2 and not np.array_equal(x[:, 0], x[:, 1]) else x[:, :1]
    for c in canali.T:
        y = np.fft.irfft(np.fft.rfft(c, n) * H, n); s = np.concatenate([[0], np.cumsum(y.astype(np.float64) ** 2)]); w = int(.4 * sr); i = np.arange(0, n - w + 1, w // 4); out = out + (s[i + w] - s[i]) / w
    if canali.shape[1] == 1: out = out * 2  # un suono mono esce da due altoparlanti
    return -.691 + 10 * np.log10(out + 1e-12)
def volume(x, sr):  # medio, senza contare i silenzi
    b = blocchi(x, sr); m = lambda q: 10 * np.log10(np.mean(10 ** (q / 10)))
    b = b[b > -70]; return m(b[b > m(b) - 10]) if len(b) else -70
def punta(x, sr): return float(blocchi(x, sr).max())  # il momento più forte: è quello che fa sobbalzare
def limita(x, tetto=.89):
    """Abbassa per un istante i soli picchi, senza distorcerli."""
    p = np.abs(x).max(1); g = np.minimum(1, tetto / np.maximum(p, 1e-6)); k = 220  # 5 ms prima e dopo
    if g.min() >= 1: return x
    n = len(g) // k + 1; m = np.pad(g, (0, n * k - len(g)), constant_values=1).reshape(n, k).min(1); m = np.minimum(m, np.minimum(np.r_[m[1:], 1], np.r_[1, m[:-1]]))
    return x * np.interp(np.arange(len(x)), (np.arange(n) + .5) * k, np.convolve(np.pad(m, 1, 'edge'), [.25, .5, .25], 'valid').clip(max=1) if n > 2 else m)[:, None].astype(np.float32)
def porta_a(x, sr, meta, misura):
    for _ in range(3): x = limita(x * np.float32(10 ** ((meta - misura(x, sr)) / 20)))
    return x

def in_lotto(lavori, elabora):
    """lavori: (originale, [uscite]); elabora(wav, sr, originale) -> [onde], una per uscita."""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); converti((a, t / f'{i}.wav') for i, (a, _) in enumerate(lavori)); dopo = []
        def uno(q):
            i, (a, uscite) = q
            for k, (u, (x, sr)) in enumerate(zip(uscite, elabora(*leggi(t / f'{i}.wav'), a))): scrivi(t / f'{i}-{k}.wav', x, sr); u.parent.mkdir(parents=True, exist_ok=True); dopo.append((t / f'{i}-{k}.wav', u))
        with ThreadPoolExecutor(4) as e: list(e.map(uno, enumerate(lavori)))
        converti(dopo)

CARICA = BASE / 'voce/carica.json'
def voci(quali=None):
    carica = json.loads(CARICA.read_text(encoding='utf8')) if CARICA.exists() else {}
    ORIGINALI.mkdir(exist_ok=True); nomi = [f for f in sorted(ORIGINALI.glob('*.mp3')) if not quali or f.stem in quali]
    def elabora(x, sr, a):
        carica[a.stem] = round(volume(x, sr), 1)  # com'era in origine: un sussurro resta un sussurro anche quando si alza il volume
        vivo = np.flatnonzero(np.abs(x).max(1) > .012)
        if len(vivo): x = x[max(0, vivo[0] - sr // 20):vivo[-1] + sr // 4]  # via i silenzi in testa e in coda
        return [(porta_a(x, sr, VOCE, volume), sr)]
    in_lotto([(f, [AUDIO / f.name]) for f in nomi], elabora)
    CARICA.write_text(json.dumps(dict(sorted(carica.items())), indent=0) + '\n', encoding='utf8', newline='\n'); print(len(nomi), 'voci livellate')
def suoni(cartella):
    """Chiamata da crea_effetti.py con i suoni appena calcolati."""
    lavori = []
    for f in sorted(Path(cartella).glob('*.wav')):
        nome = f.stem.rsplit('-', 1)[0]; meta = SUONO.get(nome, -21); x, sr = leggi(f)
        if nome == 'grilli': scrivi(SUONI / f.name, porta_a(x, sr, meta, volume), sr); continue  # in mp3 il giro avrebbe un buco
        for m, dove in [(meta, SUONI)] + ([(LONTANO, SUONI / 'lontani')] if nome in INTORNO else []):
            dove.mkdir(parents=True, exist_ok=True); g = Path(cartella) / f'pronto-{dove.name}-{f.name}'; scrivi(g, porta_a(x, sr, m, punta), sr); lavori.append((g, dove / f'{f.stem}.mp3'))
    converti(lavori); print(len(lavori), 'suoni livellati')
def musiche(quali=None):
    def elabora(x, sr, a):
        forte = np.flatnonzero(np.abs(x).max(1) > .008); x = x[max(0, forte[0] - sr // 10):forte[-1] + sr // 2]
        tieni = {o: s for o, s in BRANI.values()}[a.stem]
        if tieni and len(x) > tieni * sr:  # si taglia nel punto più quieto degli ultimi 40 secondi
            z = x[(tieni - 40) * sr:tieni * sr]; q = (z[:len(z) // sr * sr] ** 2).reshape(-1, sr * x.shape[1]).mean(1); x = x[:((tieni - 40) + int(np.convolve(q, np.ones(4) / 4, 'same')[4:-4].argmin()) + 6) * sr]
        passo = sr // 4; n = len(x) // passo; p = (x[:n * passo] ** 2).reshape(n, -1).mean(1); w = np.hanning(19); w /= w.sum()  # circa 4 secondi
        db = 10 * np.log10(np.convolve(np.pad(p, 9, 'edge'), w, 'valid') + 1e-9); g = np.clip(.75 * (-24 - db), -14, 16)  # avvicina pianissimo e fortissimo: dal telefono si perderebbero
        x = x * (10 ** (np.interp(np.arange(len(x)), (np.arange(n) + .5) * passo, g) / 20))[:, None].astype(np.float32); x = porta_a(x, sr, SFONDO, volume)
        k = int(.05 * sr); x[:k] *= np.linspace(0, 1, k)[:, None]; k = 4 * sr; x[-k:] *= (np.linspace(1, 0, k) ** 1.5)[:, None]; return [(x.astype(np.float32), sr)]
    lavori = [(GREZZA / f'{o}.mp3', [MUSICA / f'{b}.mp3']) for b, (o, _) in BRANI.items() if not quali or b.split('/')[1] in quali]
    for i in range(0, len(lavori), 3): in_lotto(lavori[i:i + 3], elabora)  # pochi per volta: un brano intero occupa memoria
    print(len(lavori), 'musiche livellate')
def misura():
    for nome, f, m in (('voci', sorted(AUDIO.glob('*.mp3')), volume), ('suoni', sorted(SUONI.glob('*.mp3')), punta), ('lontani', sorted((SUONI / 'lontani').glob('*.mp3')), punta), ('musiche', sorted(MUSICA.glob('*/*.mp3')), volume)):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); converti((a, t / f'{i}.wav') for i, a in enumerate(f)); r = []
            for i, a in enumerate(f): x, sr = leggi(t / f'{i}.wav'); r.append((round(float(m(x, sr)), 1), round(20 * np.log10(np.abs(x).max() + 1e-9), 1), round(len(x) / sr, 1), a.stem))
        v = np.array([q[0] for q in r]); print(f'{nome}: {len(r)} file, da {v.min()} a {v.max()} LUFS, media {v.mean():.1f}, scarto {v.std():.2f}; picco massimo {max(q[1] for q in r)} dB; {sum(a.stat().st_size for a in f) / 1e6:.0f} MB')
        print('   più piano:', *(f'{q[3]} {q[0]}' for q in sorted(r)[:4]), '| più forte:', *(f'{q[3]} {q[0]}' for q in sorted(r)[-4:]))

if __name__ == '__main__':
    cosa = sys.argv[1] if len(sys.argv) > 1 else ''
    if cosa == 'misura': misura()
    else:
        if cosa in ('', 'voci'): voci(sys.argv[2:])
        if cosa in ('', 'musiche'): musiche(sys.argv[2:])
        if cosa in ('', 'suoni'): subprocess.run([sys.executable, '-X', 'utf8', str(BASE / 'strumenti/crea_effetti.py')], check=True)
