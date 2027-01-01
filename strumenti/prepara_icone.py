"""Ridisegna in vettoriale i simboli dei ruoli (public/icone.svg) e prepara i ritratti (public/img/ritratto-*.webp).
Stessi requisiti di prepara_carte.py."""
import cv2, numpy as np
from PIL import Image
from prepara_carte import CARTE, DISEGNATI, ROOT, SRC, TUTTI, disegna, intera, salva, scena, viso

def traccia(grigio, r, soglia=None):
    """Da una sagoma chiara su fondo scuro a un tracciato morbido in un quadrato 100x100."""
    n = grigio.shape[0]; yy, xx = np.mgrid[0:n, 0:n]; dentro = np.hypot(xx - n / 2, yy - n / 2) < n / 2 * r
    g = cv2.GaussianBlur(grigio, (0, 0), n / 230)
    s = soglia or cv2.threshold(g[dentro].reshape(-1, 1), 0, 255, cv2.THRESH_OTSU)[0]
    m = ((g > s) & dentro).astype('uint8')
    cont, ger = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    for c, h in zip(cont, ger[0]):
        if cv2.contourArea(c) < n * n * (.0005 if h[3] < 0 else .00028): continue
        p = c[:, 0].astype(float); k = max(3, int(n / 170)); w = np.hanning(2 * k + 3)[1:-1]; w /= w.sum()
        q = np.stack([np.convolve(np.r_[p[-k:, i], p[:, i], p[:k, i]], w, 'valid') for i in (0, 1)], 1)
        q = cv2.approxPolyDP(q.astype('float32')[:, None], n / 700, True)[:, 0]
        if len(q) < 4: continue
        out.append(q)
    tutti = np.concatenate(out); a, b = tutti.min(0), tutti.max(0); k = 92 / max(b - a); o = 50 - (a + b) / 2 * k
    def via(q):
        q = q * k + o; med = (q + np.roll(q, -1, 0)) / 2
        return f'M{med[-1][0]:.1f} {med[-1][1]:.1f}' + ''.join(f'Q{x:.1f} {y:.1f} {u:.1f} {v:.1f}' for (x, y), (u, v) in zip(q, med)) + 'Z'
    return ''.join(via(q) for q in out)

def icona(ruolo):
    if ruolo in DISEGNATI:
        im = disegna(DISEGNATI[ruolo]('#ffffff', '#000000'), 900).convert('RGBA'); f = Image.new('RGBA', im.size, 'black'); f.alpha_composite(im); return traccia(np.array(f.convert('L')), 1.5, 128)
    z = np.array(Image.open(SRC / f'emblemi/{ruolo}.png').convert('RGB').crop((8, 8, 172, 172)).resize((900, 900), Image.LANCZOS)).astype('float32')
    return traccia((z[..., 0] * .6 + z[..., 1] * .4).clip(0, 255).astype('uint8'), .83)

def ritratti():
    """Il viso, preso dal disegno senza cornice."""
    for n in TUTTI:
        im = Image.fromarray(scena(n)[0]); x, y, r = viso(n); w = r * 2.5; h = w * 1.25; x0, y0 = min(max(x - w / 2, 22), im.width - 22 - w), y - h * .44
        salva(im.crop((round(x0), round(y0), round(x0 + w), round(y0 + h))).resize((400, 500), Image.LANCZOS), 'ritratto-' + n.split('-')[1], 86)

if __name__ == '__main__':
    ruoli = ['lupo', 'gufo', 'contadino', 'massone', 'indemoniato', 'pazzo', 'veggente', 'cacciatore', *DISEGNATI]
    (ROOT / 'public/icone.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg">' + ''.join(f'<symbol id="{r}" viewBox="0 0 100 100"><path fill-rule="evenodd" d="{icona(r)}"/></symbol>' for r in ruoli) + '</svg>', encoding='utf8')
    ritratti()
    # miniature delle carte intere e icona del sito
    for nome in [*CARTE, 'retro']:
        im = Image.open(SRC / 'retro.png').convert('RGB') if nome == 'retro' else intera(nome); salva(im.resize((300, round(300 * im.height / im.width)), Image.LANCZOS), f'mini-{nome}', 80)
    disegna('<defs><linearGradient id="c" x2="0" y2="1"><stop stop-color="#0a1836"/><stop offset="1" stop-color="#28477a"/></linearGradient></defs><rect width="200" height="200" fill="url(#c)"/><circle cx="100" cy="100" r="78" fill="#ffe3a6"/><g fill="#0b1630" transform="translate(30 30) scale(1.4)"><path fill-rule="evenodd" d="' + icona('lupo') + '"/></g>', 192).convert('RGB').save(ROOT / 'public/img/icona.png')
