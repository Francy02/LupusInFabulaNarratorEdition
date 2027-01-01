"""Calcola gli effetti sonori (sintesi matematica, nessuna AI) e ritaglia gli ululati da una registrazione vera.
   python strumenti/crea_effetti.py [nome ...]      (serve numpy e Windows)
Ogni suono ha più varianti, nome-1, nome-2...: il gioco le pesca a caso, senza ripeterle finché non sono finite.
Per aggiungerne una tua basta mettere in public/suoni un file con lo stesso nome e un altro numero, per esempio civetta-9.mp3."""
import subprocess, sys, tempfile, wave
from pathlib import Path
import numpy as np
SR = 22050
BASE = Path(__file__).resolve().parent.parent
DOVE = BASE / 'public' / 'suoni'
rng = np.random.default_rng(7)
T = lambda s: np.arange(int(s * SR)) / SR
vuoto = lambda s: np.zeros(int(s * SR))
rumore = lambda s: rng.normal(size=int(s * SR))

def filtro(x, basso, alto):
    f = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(f * np.exp(-(basso / np.maximum(q, 1)) ** 4) * np.exp(-(q / alto) ** 4), len(x))
def banda(x, centro, largo):
    q = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(np.fft.rfft(x) * np.exp(-((q - centro) / largo) ** 2), len(x))
def riverbero(x, sec=1.6, quanto=.35):
    t = T(sec); coda = filtro(rng.normal(size=len(t)), 150, 3500) * np.exp(-t * 4.2 / sec) * (1 - t / sec); n = len(x) + len(t)  # si spegne del tutto: niente scatti in fondo
    y = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(coda, n), n); y /= abs(y).max() + 1e-9
    return np.pad(x, (0, len(t))) + y * quanto * abs(x).max()
def metti(z, x, quando, forza=1.):
    i = int(quando * SR); n = min(len(x), len(z) - i)
    if n > 0: z[i:i + n] += x[:n] * forza
    return z
def modi(f, elenco, sec):  # un oggetto che risuona: (rapporto, forza, smorzamento)
    t = T(sec); return sum(a * np.sin(2 * np.pi * f * r * t + i) * np.exp(-t * d) for i, (r, a, d) in enumerate(elenco) if f * r < SR * .46)
def fase(f): return 2 * np.pi * np.cumsum(f) / SR
def gobba(n, su=.15, giu=.4):  # attacco e rilascio morbidi
    u = np.linspace(0, 1, n); return np.clip(u / su, 0, 1) ** 1.5 * np.clip((1 - u) / giu, 0, 1) ** 1.3

# --- campane
BRONZO = [(.5, .8, .5), (1, 1, .8), (1.19, .7, 1.1), (1.5, .35, 1.4), (2, .6, 1.7), (2.52, .3, 2.6), (3.01, .25, 3.5), (4.1, .15, 5)]
def bronzo(f, sec): return (modi(f, BRONZO, sec) + filtro(rumore(sec), 800, 5000) * np.exp(-T(sec) * 60) * .5) * np.clip((sec - T(sec)) / 1.5, 0, 1)
def campane(colpi, sec, riv=(1.5, .25)):
    z = vuoto(sec)
    for f, q, a in colpi: metti(z, bronzo(f, sec - q), q, a)  # ogni rintocco si spegne insieme agli altri
    return riverbero(z, *riv)
def campana(k): return campane([[(196, 0, 1), (196, 1.9, .75)], [(220, 0, .9), (165, 1.1, 1), (220, 2.2, .7)], [(175, 0, 1), (233, .8, .5), (175, 2.3, .8)]][k], 6.2)
def lutto(k): return campane([[(110, 0, 1), (110, 3.1, .8)], [(98, 0, 1)], [(131, 0, .9), (98, 2.6, 1)]][k], 6.8, (2.4, .4))
def festa(k):
    note = [[392, 494, 587, 784], [349, 440, 523, 698]][k]
    return campane([(note[(i * (3 if k else 1)) % 4], i * (.27 if k else .33) + rng.uniform(0, .03), rng.uniform(.55, 1)) for i in range(13)], 6.4, (1.8, .35))
def rintocco(k): return filtro(campane([[(262, 0, 1), (262, 1.7, .9)], [(208, 0, 1)]][k], 5.5, (2.6, .9)), 60, 1500)
# --- fuoco e tamburi
def rogo(k):
    t = T(5); r = rumore(5); via = (.45, .25, .8)[k]
    vampa = filtro(r, 60, (700, 950, 560)[k]) * (np.exp(-((t - via) / .3) ** 2) * 2.4 + .55 * np.minimum(t / .5, 1) * np.exp(-t * .35))
    crepita = np.zeros(len(t))
    for i in rng.integers(int(.3 * SR), len(t) - 600, (190, 320, 130)[k]):
        n = rng.integers(40, 420); crepita[i:i + n] += rng.normal(size=n) * np.exp(-np.arange(n) / (n / 5)) * rng.uniform(.2, 1.6) ** 2
    return riverbero(vampa * 3 + filtro(crepita, 900, 8000) * .8, .5, .12)
def pelle(f=62, d=9): t = T(.7); return np.sin(2 * np.pi * (f * t + 26 * (1 - np.exp(-t * 28)) / 28 * 2)) * np.exp(-t * d) + filtro(rumore(.7), 80, 900) * np.exp(-t * 45) * .7
def tamburi(k):
    ritmi = [[(0, 1), (.32, .5), (.5, .6), (1, 1), (1.32, .5), (1.5, .6), (1.75, .7), (2, 1), (2.25, .75), (2.5, .85), (2.75, .9), (3.1, 1.4)],
             [(0, 1), (.75, .6), (1, 1), (1.75, .6), (2, 1), (2.375, .5), (2.75, .7), (3, 1.4)],
             [(0, 1.2), (.2, .4), (.4, .4), (.6, .8), (1.2, 1.2), (1.4, .4), (1.6, .4), (1.8, .8), (2.4, 1), (2.6, .7), (2.8, .85), (3, 1), (3.2, 1.5)],
             [(i * .11, .25 + i * .035) for i in range(25)] + [(2.95, 1.6)]][k]
    x = vuoto(4.2)
    for i, (q, a) in enumerate(ritmi): metti(x, pelle((62, 54, 70, 58)[k] * (1.32 if k != 3 and i % 3 == 1 else 1), 9 if k < 3 else 11), q, a)
    return riverbero(x, 1.2, .3)
def colpo(k): x = metti(vuoto(1.6), pelle((46, 52, 40)[k], 5), 0, 1); return riverbero(metti(x, pelle(50, 7), .34, .7) if k == 1 else x, 2.2, .55)
def battito(k):
    x = vuoto(5); passo = (.92, .74)[k]
    for i in range(int(4.6 / passo)):
        for q, a in ((0, 1), (.27 * passo / .92, .65)): metti(x, pelle(48 - 4 * k, 14), i * passo + q, a)
    return x
def orologio(k):
    x = vuoto(5.4)
    for i in range((6, 9)[k]):
        f = (1900, 1500)[i % 2]; c = modi(f, [(1, 1, 90), (1.7, .6, 120), (.24, .9, 45)], .2) + filtro(rumore(.2), 1500, 8000) * np.exp(-T(.2) * 220)
        metti(x, c, i * (.86, .56)[k] + .02, 1 if i % 2 == 0 else .75)
    return riverbero(x, .9, .3)
def tocco(k): x = metti(vuoto(.5), modi((310, 262, 370, 220)[k], [(1, 1, 38), (2.3, .5, 60), (3.9, .3, 90)], .4), .003); return riverbero(x + filtro(rumore(.5), 300, 3000) * np.exp(-T(.5) * 130) * .6, .6, .2)
# --- notte
def tuono(k):
    s = (5.2, 4.4, 6)[k]; t = T(s); inv = np.zeros(len(t))
    for q in rng.uniform(.1, s * .45, 9): inv += np.where(t > q, np.exp(-(t - q) * rng.uniform(1.2, 3)) * np.minimum((t - q) / .06, 1), 0) * rng.uniform(.3, 1)
    return filtro(rumore(s), 24, 130) * inv * 3 + filtro(rumore(s), 80, 480) * inv ** 2 * .35
def vento(k):
    s = (5, 6, 4.4)[k]; t = T(s); y = np.zeros(len(t)); giro = np.cumsum(filtro(rumore(s), .1, 1.2)); giro = .5 + .5 * giro / abs(giro).max()
    for c in (220, 330, 480, 680, 950): y += banda(rumore(s), c, 55 + c * .12) * np.exp(-(((180 + giro * (620, 900, 460)[k]) - c) / 190) ** 2)
    return y * np.sin(np.pi * np.clip(t / s, 0, 1)) ** 1.3
def civetta(k):
    z = vuoto(5)
    def verso(f, s, trema=0): n = int(s * SR); t = np.arange(n) / SR; w = f * (1 + .035 * np.sin(np.pi * t / s)); a = gobba(n, .22, .4) * (1 - trema * (.5 + .5 * np.sin(2 * np.pi * 9 * t))); return (np.sin(fase(w)) + .16 * np.sin(2 * fase(w)) + .05 * np.sin(3 * fase(w))) * a + banda(rng.normal(size=n), f, 60) * a * .25
    if k == 0: [metti(z, verso(f, s, tr), q, a) for f, s, tr, q, a in ((375, .75, 0, 0, 1), (360, .2, 0, 1.9, .6), (382, 1.3, .55, 2.25, 1))]  # allocco
    elif k == 1: [metti(z, verso(1240, .26), q, a) for q, a in ((0, 1), (1.75, .9), (3.5, .95))]  # assiolo, il «chiù» delle notti di campagna
    else: [metti(z, verso(f, s), q, a) for f, s, q, a in ((330, .4, 0, .9), (345, .2, .6, .7), (345, .2, .9, .7), (325, .6, 1.25, 1))]
    return riverbero(z, 2.2, .5)
def ramo(k):
    z = vuoto(1.6)
    for q, a in (((0, 1),), ((0, .5), (.16, 1)), ((0, .8), (.09, .5), (.5, .9)))[k]: metti(z, modi(rng.uniform(700, 1300), [(1, .6, 60), (2.1, .5, 90), (3.7, .4, 140)], .15) + filtro(rumore(.15), 900, 8000) * np.exp(-T(.15) * 160), q, a)
    foglie = filtro(rumore(1.6), 2500, 8500) * np.clip(filtro(rumore(1.6), 1, 14) * 14, 0, 1) * np.exp(-T(1.6) * 2); return riverbero(z + foglie * .16, 1.3, .3)
def porta(k):
    s = (1.7, 2.3, 1.3)[k]; t = T(s); u = t / s; giri = np.cumsum(((38, 26, 60)[k] + (46, 60, 30)[k] * np.sin(np.pi * u * (1, 1.6, 1)[k]) ** 2) * (1 + .12 * filtro(rumore(s), .5, 12) * 9)) / SR
    colpi = (np.diff(np.floor(giri), prepend=0) > 0) * rng.uniform(.5, 1, len(t)); x = sum(banda(colpi, f, l) * a for f, l, a in ((430, 40, 1), (890, 60, .9), (1480, 90, .7), (2450, 140, .5)))
    x = x / abs(x).max() * gobba(len(t), .2, .25); x = np.pad(x, (0, int(.5 * SR))); return riverbero(metti(x, pelle(95, 22), s + .04, .45) if k != 1 else x, 1.6, .4)
def passi(k):
    z = vuoto(4); q = .05
    for i in range((5, 4, 6)[k]):
        a = rng.uniform(.7, 1) * (1 - .09 * i if k != 1 else .55 + .13 * i); tacco = filtro(rumore(.12), 90, (900, 700, 1400)[k]) * np.exp(-T(.12) * 55); punta = filtro(rumore(.16), 700, 5200) * gobba(int(.16 * SR), .3, .6)
        metti(z, tacco, q, a); metti(z, punta, q + .085, a * .22); q += (.58, .74, .46)[k] + rng.uniform(-.03, .03)
    return riverbero(z, 1.4, .3)
def grilli(k):
    n = 12; t = T(n); y = np.zeros(len(t)); u8 = np.fft.rfftfreq(len(t), 1 / SR)
    for f, passo, via, a in (((4150, .8, 0, 1), (4480, 1.2, .35, .55), (3890, 1.5, .8, .4)), ((3650, 1, 0, .8), (4720, .6, .2, .3)), ((4300, 2.4, .5, .5), (3980, 3, 1.7, .4)))[k]:
        u = (t + via) % passo; y += a * np.sin(2 * np.pi * f * t) * (u < .3) * np.sin(np.pi * np.clip(u / .3, 0, 1)) * np.clip(np.sin(2 * np.pi * 30 * u), 0, 1) ** 2
    giro = lambda c, l: np.fft.irfft(np.fft.rfft(rng.normal(size=len(t))) * np.exp(-((u8 - c) / l) ** 2), len(t))
    aria = giro((260, 210, 330)[k], 170) * (1 + .6 * np.sin(2 * np.pi * t / n * (2, 1, 3)[k])); fuori = y * .32 + aria / abs(aria).max() * (.5, .7, .6)[k]
    if k == 2: pioggia = giro(5200, 2600); fuori += pioggia / abs(pioggia).max() * .3  # una notte di pioggia leggera
    return fuori  # tutto è periodico su 12 s: il giro non si sente
# --- giorno
def corvo(k):
    z = vuoto(3.2)
    for i in range((3, 2, 4)[k]):
        s = rng.uniform(.26, .36); n = int(s * SR); u = np.linspace(0, 1, n); f = (520, 440, 560)[k] * (1.08 - .3 * u) * (1 + .03 * rng.normal(size=n).cumsum() / 40); p = fase(f)
        sega = sum(np.sin(j * p) / j ** .6 for j in range(1, 14)) * (1 + .9 * np.sin(2 * np.pi * 78 * u * s + 3 * np.sin(2 * np.pi * 31 * u * s))) + rng.normal(size=n) * 1.6
        metti(z, (banda(sega, 1150, 330) + banda(sega, 1950, 420) * .8 + banda(sega, 3100, 500) * .3) * gobba(n, .12, .35), .05 + i * (.55, .72, .47)[k], rng.uniform(.75, 1))
    return riverbero(z, 1.9, .4)
def uccelli(k):
    z = vuoto(4.6)
    for g in range((6, 4, 8)[k]):
        q, f = rng.uniform(0, 3.7), rng.uniform(2700, 5200); n = rng.integers(2, 7); giu = rng.uniform(-.3, .3)
        for i in range(n): m = int(rng.uniform(.05, .11) * SR); u = np.linspace(0, 1, m); metti(z, np.sin(fase(f * (1 + giu * u + .06 * np.sin(np.pi * 2 * u)))) * np.sin(np.pi * u) ** 1.5, q + i * rng.uniform(.1, .14), rng.uniform(.3, 1))
    return riverbero(z, 1.3, .3)
FERRO = [(1, 1, 7), (2.76, .7, 10), (5.4, .5, 16), (8.93, .3, 26)]
def martello(k):
    z = vuoto(4)
    for q, a in (((0, 1), (.62, .9), (1.24, 1), (1.42, .35), (2.1, .9)), ((0, 1), (.8, 1), (.97, .4), (1.6, 1), (2.4, .9), (2.57, .35)))[k]: metti(z, modi((610, 540)[k], FERRO, 1.2) + filtro(rumore(1.2), 400, 4000) * np.exp(-T(1.2) * 90), q, a)
    return filtro(riverbero(z, 2, .7), 200, 2600)
# --- i ruoli
def scalpello(k):
    z = vuoto(2.6)
    for q in ((0, .42, .84), (0, .3, .9, 1.2), (0, .55, .75))[k]: metti(z, modi(rng.uniform(1000, 1160), [(1, 1, 22), (2.76, .7, 30), (5.4, .4, 50)], .5) + filtro(rumore(.5), 1500, 9000) * np.exp(-T(.5) * 70) * .8, q, rng.uniform(.7, 1))
    return riverbero(z, 1.8, .4)
def ali(k):
    z = vuoto(2.6); q = .05
    for i in range((8, 11)[k]): n = int(.13 * SR); metti(z, filtro(rng.normal(size=n), 120, (900, 1300)[k]) * gobba(n, .35, .5), q, (.4 + .6 * np.sin(np.pi * (i + 1) / 12))); q += (.17, .125)[k] * rng.uniform(.93, 1.07)
    return riverbero(z, 1, .25)
def ringhio(k):
    s = (2.3, 1.7, 2.8)[k]; n = int(s * SR); u = np.linspace(0, 1, n); f = (52, 64, 44)[k] * (1 + .25 * np.sin(np.pi * u)) * (1 + .05 * filtro(rng.normal(size=n), .5, 25) * 8); p = fase(f)
    x = sum(np.sin(j * p + j) / j ** .5 for j in range(1, 22)) * (1 + .7 * np.sin(p / 2)) + rng.normal(size=n) * 1.4 * (.5 + .5 * np.sin(p))
    return riverbero((banda(x, 240, 130) + banda(x, 620, 210) * .8 + banda(x, 1500, 500) * .35) * gobba(n, .3, .4), 1.1, .25)
def chiavi(k):
    z = vuoto(2.4)
    for q in np.sort(rng.uniform(0, .9, (9, 14)[k])): metti(z, modi(rng.uniform(2300, 4300), [(1, 1, 16), (1.52, .7, 20), (2.3, .5, 28)], .4), q, rng.uniform(.15, .5))
    for q in (1.15, 1.36): metti(z, modi(300, [(1, 1, 45), (3.1, .8, 60), (7.7, .5, 90)], .2) + filtro(rumore(.2), 500, 5000) * np.exp(-T(.2) * 120), q, 1)
    return riverbero(z, 1.1, .3)
def sfera(k):
    s = 3; t = T(s); f = (523, 440, 587)[k]; y = sum(a * np.sin(2 * np.pi * f * r * t + r) * (1 + .35 * np.sin(2 * np.pi * (.7 + r * .6) * t)) for r, a in ((1, 1), (1.5, .6), (2.01, .5), (3.02, .28), (4.22, .16))) * gobba(len(t), .3, .55)
    for q in rng.uniform(.2, 2.2, 14): metti(y, modi(f * rng.choice([4, 5, 6, 8]), [(1, 1, 7), (2.4, .4, 11)], .6), q, rng.uniform(.08, .3))
    return riverbero(y, 2, .45)
def calderone(k):
    s = 3; z = filtro(rumore(s), 60, 260) * .5
    for q in rng.uniform(0, 2.7, (70, 110, 45)[k]): n = int(rng.uniform(.03, .1) * SR); t = np.arange(n) / SR; f0 = rng.uniform(180, (800, 1100, 560)[k]); metti(z, np.sin(2 * np.pi * (f0 * t + f0 * 4.5 * t ** 2)) * np.exp(-t * 38) * np.minimum(t * 700, 1), q, rng.uniform(.4, 2.2))
    return riverbero(z * gobba(len(z), .1, .3), .9, .22)
def balestra(k):
    z = vuoto(2.6); q = .02
    for i in range((9, 7)[k]): metti(z, modi(900 + 25 * i, [(1, 1, 80), (2.6, .7, 110), (.3, .8, 60)], .15) + filtro(rumore(.15), 1200, 8000) * np.exp(-T(.15) * 200) * .7, q, .8); q += (.12, .17)[k] + .008 * i
    s = .8; g = np.cumsum(70 + 90 * T(s) / s) / SR; corda = banda((np.diff(np.floor(g), prepend=0) > 0) * 1., 640, 120) + banda((np.diff(np.floor(g), prepend=0) > 0) * 1., 1500, 200)
    return riverbero(metti(z, corda / abs(corda).max() * gobba(len(corda), .3, .3), q, .5), 1, .25)
# --- finali
def sonagli(k):
    z = vuoto(3)
    for q in ((0, .18, .36, .72, .9, 1.08, 1.5), (0, .25, .37, .5, .75, .87, 1, 1.4, 1.55))[k]:
        for _ in range(6): metti(z, modi(rng.uniform(3100, 5600), [(1, 1, 13), (1.41, .6, 18), (1.93, .4, 24)], .5), q + rng.uniform(0, .035), rng.uniform(.3, .8))
    return riverbero(z, 1.2, .3)
def ruota(k):
    z = vuoto(3.6); q = .05
    for i in range((9, 12)[k]):
        n = int(.13 * SR); u = np.linspace(0, 1, n); f = (2050, 2400)[k] * (1 + .16 * np.sin(np.pi * u)) * (1 if i % 2 else .86); metti(z, (np.sin(fase(f)) + .4 * np.sin(2 * fase(f))) * gobba(n, .25, .4), q, .5)
        metti(z, modi(420, [(1, 1, 60), (2.2, .5, 80)], .12), q + .1, .6); q += (.36, .27)[k] * (1 - .02 * i)
    return riverbero(z, .8, .2)

# --- gli ululati veri: registrazione del U.S. Fish & Wildlife Service, di pubblico dominio
def converti(da, a): subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(BASE / 'strumenti/converti_audio.ps1'), str(da), str(a)], check=True)
def registrazione():
    with tempfile.TemporaryDirectory() as t:
        converti(BASE / 'musica-originali/ululato.mp3', Path(t) / 'a.wav')
        with wave.open(str(Path(t) / 'a.wav')) as w: x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()).mean(1) / 32768
    return filtro(x, 60, 9000)[::2]  # da 44100 a 22050
ULULATI = [(0, 5.5), (5.6, 5.5), (11.2, 5.5), (17, 5.5), (22, 5.5)]
def ululato(k): q, s = ULULATI[k]; x = LUPI[int(q * SR):int((q + s) * SR)].copy(); n = int(2.2 * SR); x[-n:] *= np.linspace(1, 0, n) ** 1.5; m = int(.12 * SR); x[:m] *= np.linspace(0, 1, m); return x
def lontano(k): return filtro(riverbero(ululato(k + 1), 2.8, 1.1), 150, 1100)

VARIANTI = dict(campana=3, lutto=3, festa=2, rintocco=2, rogo=3, tamburi=4, colpo=3, battito=2, orologio=2, tocco=4, tuono=3, vento=3, civetta=3, ramo=3, porta=3, passi=3, grilli=3, corvo=3, uccelli=3, martello=2,
                scalpello=3, ali=2, ringhio=3, chiavi=2, sfera=3, calderone=3, balestra=2, sonagli=2, ruota=2, ululato=5, lontano=3)
PICCO = dict(grilli=.35, tocco=.6, ramo=.6, uccelli=.5, sonagli=.6, ruota=.5, sfera=.6)
def salva(nome, k):
    x = globals()[nome](k); x = x - x.mean(); x = x / abs(x).max() * PICCO.get(nome, .8); giro = nome == 'grilli'
    if not giro: n = int(.05 * SR); x[-n:] *= np.linspace(1, 0, n)
    return x, giro
def scrivi(a, x):
    with wave.open(str(a), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())

if __name__ == '__main__':
    import livella  # mette ogni suono al volume giusto e ne prepara la versione lontana
    DOVE.mkdir(exist_ok=True); quali = sys.argv[1:] or list(VARIANTI)
    if {'ululato', 'lontano'} & set(quali): LUPI = registrazione()
    with tempfile.TemporaryDirectory() as t:
        for nome in quali:
            for k in range(VARIANTI[nome]): scrivi(Path(t) / f'{nome}-{k + 1}.wav', salva(nome, k)[0])
        livella.suoni(t)
