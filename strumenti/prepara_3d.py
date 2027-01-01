"""Prepara gli strati delle carte tridimensionali (public/carta3d.js): per ogni carta
  sfondo-   la scena senza la persona, ricostruita dietro di lei con pezzi della scena stessa
  figura-   la persona ritagliata
  cornice-  la cornice ritagliata
  mappe-    sei riquadri in scala di grigi: oro, pendenza x, pendenza y / profondità figura, profondità sfondo, vuoto
La profondità la stima Depth Anything V2 Small (Apache 2.0), tutto sul proprio PC:
  pip install pillow numpy opencv-python-headless onnxruntime
  modello: https://huggingface.co/onnx-community/depth-anything-v2-small  (onnx/model.onnx)
  python strumenti/prepara_3d.py percorso/model.onnx [carta ...]"""
import sys
from concurrent.futures import ProcessPoolExecutor
import cv2, numpy as np
from PIL import Image
from prepara_carte import A, CARTE, L, SRC, cornice, lamina, salva, scena, sulla_carta, viso as posto_del_viso
from ricostruisci import ricostruisci

TL, TA = 600, 1066  # riquadri delle mappe
K = L / 600  # le misure qui sotto sono pensate per una carta larga 600
def quad(n): n = round(n * K) | 1; return np.ones((n, n), 'uint8')

def profondita(ses, nome):
    """Da 0 (lontano) a 1 (vicino), sul disegno intero e poi al suo posto sulla carta."""
    im = Image.open(SRC / 'disegni' / f'{nome}.png').convert('RGB'); W, H = round(1008 * im.width / im.height / 14) * 14, 1008
    x = (np.asarray(im.resize((W, H), Image.BICUBIC), 'float32') / 255 - [.485, .456, .406]) / [.229, .224, .225]
    d = ses.run(None, {'pixel_values': x.astype('float32').transpose(2, 0, 1)[None]})[0][0]
    return sulla_carta(nome, cv2.resize(d, im.size, interpolation=cv2.INTER_CUBIC))

def vicino(maschera):
    """Per ogni punto le coordinate del punto più vicino dentro la maschera."""
    _, et = cv2.distanceTransformWithLabels((maschera == 0).astype('uint8'), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(maschera); my, mx = (np.zeros(et.max() + 1, 'int32') for _ in 'xy'); my[et[ys, xs]] = ys; mx[et[ys, xs]] = xs
    return my[et], mx[et]

def riempi(im, buono):
    """Riempie i buchi con i colori intorno, sempre più sfumati verso il centro (piramide)."""
    p = buono.astype('float32')[..., None]; v, k = [im.astype('float32') * p], [p]; giu = lambda x: cv2.resize(x, (max(1, x.shape[1] // 2), max(1, x.shape[0] // 2)), interpolation=cv2.INTER_AREA)
    while min(v[-1].shape[:2]) > 2: v.append(giu(v[-1])); k.append(giu(k[-1])[..., None])
    f = v[-1] / np.maximum(k[-1], 1e-4)
    for a, b in zip(v[-2::-1], k[-2::-1]):
        su = cv2.GaussianBlur(cv2.resize(f, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR), (0, 0), 1.2); b = np.minimum(b, 1); f = a + su * (1 - b)
    return f

def guidato(guida, p, r, eps):
    """Filtro guidato: i bordi della maschera seguono quelli dell'immagine."""
    b = lambda x: cv2.blur(x, (2 * r + 1, 2 * r + 1)); mi, mp = b(guida), b(p)
    k = (b(guida * p) - mi * mp) / (b(guida * guida) - mi * mi + eps); return b(k) * guida + b(mp - k * mi)

def tono(d, viso):
    """Il viso sta sempre alla stessa profondità, poco dietro la cornice; il resto si distribuisce davanti e dietro."""
    return np.where(d < viso, d / viso * .74, .74 + (d - viso) / max(1 - viso, .01) * .26).clip(0, 1)

def pergamena(im):
    """Le zone larghe e chiare sono carta, non oro: gli ornamenti sono sottili."""
    h = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2HSV); tondo = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
    m = ((h[..., 2] > 135) & (h[..., 0] > 5) & (h[..., 0] < 32)).astype('uint8'); m = cv2.copyMakeBorder(m, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=1)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, tondo(13)), cv2.MORPH_OPEN, tondo(35))
    return cv2.GaussianBlur(cv2.dilate(m, tondo(15))[40:-40, 40:-40].astype('float32'), (0, 0), 2)

def rilievo(im, maschera_oro):
    """Pendenze della superficie: l'oro è sbalzato, l'inchiostro è inciso."""
    g = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2GRAY).astype('float32') / 255
    h = cv2.GaussianBlur(g, (0, 0), 1.6) * .7 + cv2.GaussianBlur(maschera_oro, (0, 0), 3) * .9 + cv2.GaussianBlur(g, (0, 0), 5) * .5
    return cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8, cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8

def atlante(nome, *riquadri):
    f = np.zeros((TA * 2, TL * 3), 'uint8')
    for i, r in enumerate(riquadri):
        f[i // 3 * TA:(i // 3 + 1) * TA, i % 3 * TL:(i % 3 + 1) * TL] = (cv2.resize(r.astype('float32'), (TL, TA), interpolation=cv2.INTER_AREA).clip(0, 1) * 255).round()
    salva(Image.fromarray(f), 'mappe-' + nome, 72)
pende = lambda v: .5 + np.tanh(v * 9) * .5


def luci(arte):
    """Luna, lanterne e fiamme si vedono una volta sola: non vanno copiate altrove."""
    h = cv2.cvtColor(arte, cv2.COLOR_RGB2HSV); m = cv2.morphologyEx((h[..., 2] > 205).astype('uint8'), cv2.MORPH_OPEN, quad(3)); n, c, st, _ = cv2.connectedComponentsWithStats(m); out = np.zeros((A, L), 'uint8')
    for i in range(1, n):
        if st[i, 4] > 350: out[c == i] = 1
    return cv2.dilate(out, quad(27)) > 0

def carta(nome, d):
    u8 = lambda v: v.clip(0, 255).astype('uint8'); arte, dentro = scena(nome); fx, fy, fr = posto_del_viso(nome); q = cornice(nome); im = Image.fromarray(arte); im.paste(q, (0, 0), q)
    a, b = np.quantile(d[dentro], (.01, .995)); d = ((d - a) / (b - a)).clip(0, 1)
    X, Y, R = int(fx), int(fy), int(fr * .35); viso = float(np.median(d[Y - R:Y + R, X - R:X + R])); soglia = viso * SOGLIA.get(nome, .72)
    # la persona: tutto ciò che è vicino e attaccato al viso
    m = (d > soglia).astype('uint8'); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, quad(3)); _, comp = cv2.connectedComponents(m); m = (comp == comp[Y, X]).astype('uint8')
    fori, c2, st, _ = cv2.connectedComponentsWithStats(1 - m); ny, nx = vicino(m)
    for i in range(1, fori):
        if st[i, 4] < L * A * .006: m[c2 == i] = 1; d = np.where(c2 == i, d[ny, nx], d)  # un buco piccolo e chiuso (il collo fra i capelli) segue la persona
    g = cv2.cvtColor(arte, cv2.COLOR_RGB2GRAY).astype('float32') / 255
    alfa = guidato(g, m.astype('float32'), round(4 * K), 2e-3); alfa = ((alfa - .22) / .6).clip(0, 1); orlo = cv2.dilate(m, quad(13)); interno = cv2.erode(m, quad(11))
    alfa = np.maximum(alfa * orlo, interno); buco = cv2.dilate((alfa > .03).astype('uint8'), quad(25))
    isole, c3, st, _ = cv2.connectedComponentsWithStats((dentro & (buco == 0)).astype('uint8'))
    for i in range(1, isole):
        if st[i, 4] < L * A * .012: buco[c3 == i] = 1  # ritagli di scena fra i capelli: sporcherebbero lo sfondo
    # lo sfondo dietro la persona: pezzi veri della stessa scena
    ignoto = (buco > 0) | ~dentro; vietato = luci(arte); largo = cv2.dilate(ignoto.astype('uint8'), quad(9)) > 0
    sfo = ricostruisci(arte, ignoto, vietato, riempi(arte, ~largo & ~vietato))
    # ai bordi sfumati della persona si toglie il colore dello sfondo
    sicuro = alfa > .97; ny, nx = vicino(sicuro); puro = cv2.GaussianBlur(arte[ny, nx].astype('float32'), (0, 0), 1.2 * K)
    fig = np.where(sicuro[..., None], arte, puro * (1 - alfa[..., None]) + arte * alfa[..., None])
    ny, nx = vicino(~ignoto); ds = np.where(ignoto, cv2.GaussianBlur(d[ny, nx], (0, 0), 7 * K), cv2.GaussianBlur(d, (0, 0), 1.5 * K)); ds = np.minimum(ds, viso * .6)
    ny, nx = vicino(sicuro); df = cv2.GaussianBlur(d[ny, nx], (0, 0), 3 * K)
    salva(Image.fromarray(u8(sfo)), 'sfondo-' + nome, 88)
    salva(Image.fromarray(np.dstack([u8(fig), u8(alfa * 255)]), 'RGBA'), 'figura-' + nome, 90)
    salva(q, 'cornice-' + nome, 92)
    oro = lamina(im) * (1 - pergamena(im)); px, py = rilievo(im, oro)
    atlante(nome, oro, pende(px), pende(py), tono(df, viso), tono(ds, viso))
    return nome, round(viso, 2)

SOGLIA = {}  # quanto deve essere vicino un punto, rispetto al viso, per far parte della persona

def retro():
    im = Image.open(SRC / 'retro.png').convert('RGB'); oro = lamina(im); y, x = np.mgrid[0:im.height, 0:im.width].astype('float32')
    r = np.hypot(x - 465, y - 791) / 172; oro = np.where(r < 1, .25, oro); px, py = rilievo(im, oro)
    atlante('retro', oro, pende(px), pende(py))

if __name__ == '__main__':
    import onnxruntime as ort
    nomi = sys.argv[2:] or [*CARTE]; ses = ort.InferenceSession(sys.argv[1]); ps = [profondita(ses, n) for n in nomi]; del ses
    with ProcessPoolExecutor(8) as ex: print(*ex.map(carta, nomi, ps))
    retro()
