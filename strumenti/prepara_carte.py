"""Compone le carte: disegno del personaggio, cornice, stemma del ruolo, nome, titolo e versi.
Serve solo se aggiungi o cambi una carta. Gli originali, pesanti, stanno nella cartella carte/ (fuori dall'archivio):
  carte/disegni/<carta>.png   il personaggio nella sua scena
  carte/cornice.png           la cornice vuota, trasparente dentro la finestra
  carte/emblemi/<ruolo>.png   lo stemma, 180x180
  pip install pillow numpy opencv-python-headless resvg-py fonttools brotli
  python strumenti/prepara_carte.py
poi prepara_3d.py (strati e rilievo delle carte tridimensionali) e prepara_icone.py (miniature, ritratti e simboli).
"""
import io
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2, numpy as np, resvg_py
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

cv2.setNumThreads(1)  # il lavoro è già diviso fra processi
ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / 'carte', ROOT / 'public' / 'img'
L, A = 941, 1672
OUT.mkdir(parents=True, exist_ok=True)

# nome, titolo e versi; poi il disegno (misurato come se fosse largo 500): viso (x, y), raggio del viso sulla carta,
# ingrandimento, punto del disegno che sta al centro, e a che altezza della carta comincia
CARTE = {
    'lupo-aldrico': ('Aldrico', 'Il Lupo', ['Offre da bere a tutto il villaggio', 'e conta chi torna a casa da solo.', 'La luna gli mette appetito.'], (250, 247), 140, 1, 250, 276),
    'lupo-ysolda': ('Ysolda', 'La Lupa', ['Il suo cane, giura, non morde.', 'Di notte si danno il cambio: nessuno', 'ha mai contato le zampe.'], (240, 185), 122, 1, 250, 269),
    'lupo-griselda': ('Griselda', 'La Nonna Lupa', ['Che occhi grandi, che denti forti…', 'Sferruzza sciarpe per tutti:', 'le servono a coprire i morsi.'], (262, 278), 130, 1.2, 268, -20),
    'gufo-prospero': ('Prospero', 'Il Gufo', ['Parla per ore, ma di notte tace.', 'Basta una sua piuma sulla tua porta', 'e perfino la sfera ti accusa.'], (245, 150), 132, 1, 250, 251),
    'strega-malvina': ('Malvina', 'La Strega', ['Legge i cuori come tarocchi', 'e tifa per chi ulula alla luna.', 'Se ti sorride, sei dei buoni.'], (262, 200), 135, 1, 250, 267),
    'indemoniato-fosco': ('Fosco', 'L’Indemoniato', ['Prega con molto fervore, ma nessuno', 'osa chiedergli chi. Il branco non sa', 'di avere un tifoso.'], (215, 180), 126, 1, 250, 263),
    'veggente-selene': ('Selene', 'La Veggente', ['La sfera non mente mai…', 'salvo quando ci si posa un gufo.', 'Chi la ascolta vede l’alba.'], (247, 215), 128, 1, 250, 225),
    'medium-lazzaro': ('Lazzaro', 'Il Medium', ['La sua candela ha sempre ospiti:', 'chi finisce al rogo, la notte dopo,', 'passa a raccontargli tutto.'], (248, 172), 130, 1, 250, 262),
    'cavaliere-baldovino': ('Baldovino', 'Il Cavaliere', ['Ogni notte veglia su una porta,', 'mai la stessa due volte di fila.', 'I lupi ringhiano. Lui russa.'], (245, 160), 126, 1, 250, 235),
    'cacciatore-tancredi': ('Tancredi', 'Il Cacciatore', ['Un solo dardo, una sola occasione.', 'Il cane gli ha già detto chi è stato,', 'ma lui vuole esserne sicuro.'], (235, 170), 128, 1, 250, 243),
    'massone-odilia': ('Odilia', 'La Massona', ['Scolpisce segreti nella pietra', 'e riconosce un fratello al buio.', 'Di uno, almeno, si fida.'], (275, 165), 132, 1, 250, 270),
    'massone-ermete': ('Ermete', 'Il Massone', ['Conosce la stretta di mano giusta,', 'la parola giusta e la taverna giusta.', 'Il resto, dice, è un segreto.'], (245, 168), 132, 1, 250, 238),
    'contadino-bastiano': ('Bastiano', 'Il Contadino', ['Non sa nulla, non ha visto nulla,', 'dormiva. Eppure al voto', 'tutti guardano il suo forcone.'], (238, 260), 145, 1, 250, 245),
    'contadino-ginevra': ('Ginevra', 'La Contadina', ['Porta uova, mele e buone domande.', 'Ha contato gli ululati:', 'uno veniva da casa tua.'], (255, 225), 130, 1, 250, 254),
    'pazzo-zanni': ('Zanni', 'Il Pazzo', ['Vi prega: mandatelo al rogo!', 'Confessa ogni colpa, anche le vostre.', 'Se cedete, ride per ultimo.'], (222, 235), 138, 1, 250, 256),
    'criceto-nocciolo': ('Nocciolo', 'Il Criceto Mannaro', ['Piccolo, tondo e senza padroni.', 'Mentre lupi e villaggio si sbranano,', 'lui gira la ruota e aspetta.'], (247, 285), 175, 1, 250, 261),
}
# senza carta: danno solo la faccia, a chi non si fa la foto
SOLO_FACCIA = {'narratore-anselmo': (None, None, None, (248, 268), 145, 1, 250, 274), 'narratrice-melusina': (None, None, None, (240, 178), 128, 1, 250, 272)}
TUTTI = CARTE | SOLO_FACCIA
EMBLEMA = (470, 1197, 82)
ruolo_di = lambda n: n.split('-')[0]

def font(stile, px):
    f = TTFont(ROOT / 'public/font' / f'libertinus-serif-latin-{stile}.woff2'); f.flavor = None
    b = io.BytesIO(); f.save(b); b.seek(0)
    return ImageFont.truetype(b, px)

ORO, BLU = '#f2b54a', '#0a1428'
def svg_strega(o=ORO, b=BLU):
    return f'''<g fill="{o}" stroke="{b}" stroke-width="3" stroke-linejoin="round">
<path d="M18 146 Q38 126 68 130 L134 130 Q164 126 184 146 Q150 168 100 168 Q50 168 18 146Z"/>
<path d="M62 134 Q76 92 88 60 Q96 34 134 20 Q152 18 156 36 Q144 34 132 44 Q124 54 128 74 Q134 104 142 134 Q100 150 62 134Z"/>
<path d="M66 122 Q100 138 139 121 L142 136 Q100 152 61 136Z" fill="{b}"/>
<rect x="88" y="124" width="26" height="22" rx="3"/><rect x="95" y="130" width="12" height="10" fill="{b}" stroke="none"/>
<g fill="none" stroke-width="2.4" stroke-linecap="round"><path d="M96 66 Q88 92 80 116"/><path d="M108 54 Q100 84 98 120"/><path d="M118 62 Q116 90 120 118"/><path d="M34 146 Q62 156 88 157"/><path d="M118 157 Q146 155 168 146"/></g></g>
<g fill="{o}"><path d="M42 58l4 13 13 4-13 4-4 13-4-13-13-4 13-4z"/><path d="M166 82l3 9 9 3-9 3-3 9-3-9-9-3 9-3z"/></g>'''
def svg_criceto(o=ORO, b=BLU):
    return f'''<g fill="{o}" stroke="{b}" stroke-width="3" stroke-linejoin="round">
<path d="M46 74 Q26 44 46 30 Q70 24 80 52Z"/><path d="M154 74 Q174 44 154 30 Q130 24 120 52Z"/>
<path d="M50 62 Q40 46 50 40 Q62 40 68 54Z" fill="{b}"/><path d="M150 62 Q160 46 150 40 Q138 40 132 54Z" fill="{b}"/>
<path d="M100 42 Q64 42 50 74 Q38 90 26 106 L36 110 L22 128 L36 130 L30 146 L46 146 L48 162 L62 156 Q80 176 100 176 Q120 176 138 156 L152 162 L154 146 L170 146 L164 130 L178 128 L164 110 L174 106 Q162 90 150 74 Q136 42 100 42Z"/>
<path d="M60 84 Q76 82 90 100 Q72 106 60 84Z" fill="{b}"/><path d="M140 84 Q124 82 110 100 Q128 106 140 84Z" fill="{b}"/>
<path d="M92 114 Q100 108 108 114 Q104 124 100 124 Q96 124 92 114Z" fill="{b}"/>
<path d="M66 130 Q84 140 100 128 Q116 140 134 130 Q128 160 100 160 Q72 160 66 130Z" fill="{b}"/>
<path d="M93 133 L107 133 L106 151 L94 151Z" stroke-width="2"/><path d="M100 133V151" stroke-width="2"/>
<path d="M74 136 L84 138 L79 152Z" stroke="none"/><path d="M126 136 L116 138 L121 152Z" stroke="none"/></g>
<g fill="{o}"><circle cx="77" cy="94" r="4"/><circle cx="123" cy="94" r="4"/></g>
<g fill="none" stroke="{b}" stroke-width="2.4" stroke-linecap="round"><path d="M92 50 L88 66"/><path d="M100 48 V68"/><path d="M108 50 L112 66"/><path d="M44 116 L60 120"/><path d="M42 134 L58 134"/><path d="M156 116 L140 120"/><path d="M158 134 L142 134"/></g>'''
def svg_medium(o=ORO, b=BLU):
    raggi = ''.join(f'<path d="M97 {12 if i % 2 else 4} L100 {-8 if i % 2 else -14} L103 {12 if i % 2 else 4}Z" transform="rotate({i * 24 - 108} 100 84)"/>' for i in (0, 1, 2, 3, 6, 7, 8, 9))
    return f'''<g fill="{o}" stroke="{b}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
<g stroke="none">{raggi}</g>
<path d="M104 14 C106 42 140 54 142 94 C143 122 124 138 100 138 C76 138 57 122 58 94 C59 72 72 64 78 46 C84 54 86 60 92 62 C90 44 94 28 104 14Z"/>
<path d="M68 84 C78 78 90 84 93 98 C82 104 70 98 68 84Z" fill="{b}"/><path d="M132 84 C122 78 110 84 107 98 C118 104 130 98 132 84Z" fill="{b}"/>
<path d="M100 108 C92 108 92 127 100 127 C108 127 108 108 100 108Z" fill="{b}"/>
<path d="M80 144 Q100 150 120 144 V184 H80Z"/><path d="M52 182 Q100 174 148 182 Q142 199 100 199 Q58 199 52 182Z"/>
<path d="M148 184 C168 176 170 196 150 192" fill="none" stroke="{o}" stroke-width="5"/></g>
<g fill="none" stroke="{b}" stroke-width="2.8" stroke-linecap="round"><path d="M90 150 V166"/><path d="M99 151 V174"/><path d="M109 150 V160"/><path d="M103 30 Q101 46 110 58"/><path d="M78 62 Q72 72 71 78"/></g>'''
def svg_cavaliere(o=ORO, b=BLU):
    spada = '<path d="M90 56 L100 -6 L110 56 V150 H90Z"/><path d="M100 14 V146" fill="none" stroke-width="2.4"/><path d="M72 148 Q100 139 128 148 L125 159 Q100 151 75 159Z"/><path d="M94 156 H106 V178 H94Z"/><circle cx="100" cy="184" r="8"/>'
    raggi = ''.join(f'<path d="M93 {70 if i % 2 else 68} L100 {58 if i % 2 else 50} L107 {70 if i % 2 else 68}Z" transform="rotate({i * 30} 100 96)"/>' for i in range(12))
    return f'''<g fill="{o}" stroke="{b}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
<g transform="rotate(45 100 100) translate(0 2)">{spada}</g><g transform="rotate(-45 100 100) translate(0 2)">{spada}</g>
<g transform="translate(100 100) scale(.84) translate(-100 -98)"><path d="M46 40 Q74 46 100 32 Q126 46 154 40 V98 Q152 144 100 176 Q48 144 46 98Z" stroke-width="5"/>
<path d="M56 51 Q78 55 100 43 Q122 55 144 51 V98 Q142 136 100 164 Q58 136 56 98Z" fill="none" stroke-width="3"/>
<g fill="{b}" stroke="none">{raggi}<circle cx="100" cy="96" r="24"/></g><circle cx="100" cy="96" r="16" stroke="none"/>
<path d="M70 136 Q85 129 100 138 Q115 129 130 136" fill="none" stroke-width="4"/></g></g>'''
DISEGNATI = {'strega': svg_strega, 'medium': svg_medium, 'criceto': svg_criceto, 'cavaliere': svg_cavaliere}  # gli altri stemmi sono immagini

def disegna(corpo, px):
    s = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="{px}" height="{px}">{corpo}</svg>'
    return Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=s)))).convert('RGBA')

def testo_arcuato(im, testo, cx, y, f, freccia, spazio=2):
    larg = [f.getlength(c) + spazio for c in testo]; tot = sum(larg); x = cx - tot / 2
    for c, w in zip(testo, larg):
        t = (x + w / 2 - cx) / 230
        g = Image.new('RGBA', (160, 160)); ImageDraw.Draw(g).text((80, 80), c, font=f, fill='#0d1826', anchor='mm' if c != ' ' else 'mm')
        # allineamento sulla linea di base
        g = Image.new('RGBA', (160, 160)); ImageDraw.Draw(g).text((80, 105), c, font=f, fill='#0d1826', anchor='ms')
        g = g.rotate(-t * 9, resample=Image.BICUBIC, center=(80, 105))
        im.paste(g, (int(x + w / 2 - 80), int(y + freccia * t * t - 105)), g); x += w


def oro_inciso(im):
    """Un disegno piatto prende la grana e le ombre dell'oro degli altri stemmi."""
    a = np.array(im).astype('float32'); g = a[..., :3].mean(2); al = a[..., 3:] / 255; n = len(a); y, x = np.mgrid[0:n, 0:n]; rng = np.random.default_rng(7)
    grana = cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype('float32'), (0, 0), n / 90) * 2.2 + cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype('float32'), (0, 0), 1) * .6
    pieno = (g > 110).astype('float32'); rilievo = cv2.GaussianBlur(pieno, (0, 0), n / 60); luce = np.roll(rilievo, (2, 2), (0, 1)) - np.roll(rilievo, (-2, -2), (0, 1))
    c = np.array([238, 180, 88]) * (1.06 - .22 * (y / n)[..., None] + .05 * grana[..., None] - .34 * luce[..., None]); a[..., :3] = np.where(pieno[..., None] > 0, c, a[..., :3]); a[..., :3] = a[..., :3].clip(0, 255)
    return Image.fromarray(np.dstack([a[..., :3], al[..., 0] * 255]).astype('uint8'), 'RGBA')

def stemma(c, nome):
    r = ruolo_di(nome); x, y, _ = EMBLEMA
    if r in DISEGNATI:
        ic = oro_inciso(disegna(DISEGNATI[r]('#eeb458', '#0a1222'), 536)).resize((134, 134), Image.LANCZOS); c.paste(ic, (x - 67, y - 67), ic); return
    e = Image.open(SRC / 'emblemi' / f'{r}.png').convert('RGB'); q, p = np.mgrid[0:180, 0:180]; m = np.clip(75 - np.hypot(p - 89.5, q - 89.5), 0, 1); m = Image.fromarray((m * 255).astype('uint8')); c.paste(e, (x - 90, y - 90), m)

def cornice(nome):
    """La cornice della carta con le sue scritte; trasparente dove si vede la scena."""
    titolo_alto, titolo, versi = CARTE[nome][:3]; im = Image.open(SRC / 'cornice.png'); alfa = im.getchannel('A'); c = im.convert('RGB'); stemma(c, nome)
    testo = titolo_alto.upper(); px = 76
    while font('700-normal', px).getlength(testo) + 2 * len(testo) > 400: px -= 2
    testo_arcuato(c, testo, 470, 254, font('700-normal', px), 14)
    d = ImageDraw.Draw(c); px = 72
    while font('700-normal', px).getlength(titolo) > 560: px -= 2
    d.text((470, 1338), titolo, font=font('700-normal', px), fill='#0d1826', anchor='ms')
    px = 37  # in basso la pergamena si stringe fra le due lune
    while any(font('400-italic', px).getlength(v) > m for v, m in zip(versi, (560, 556, 474))): px -= 1
    for i, v in enumerate(versi): d.text((470, 1423 + i * 41), v, font=font('400-italic', px), fill='#0d1826', anchor='ms')
    c.putalpha(alfa); return c

def posa(nome):
    """Come si passa dal disegno alla carta: scala e spostamento."""
    w = Image.open(SRC / 'disegni' / f'{nome}.png').width; zoom, cx, y0 = TUTTI[nome][5:]; k = 901 / w * zoom; return k, L / 2 - cx * w / 500 * k, y0

def sulla_carta(nome, v, fuori=None):
    """Mette il disegno (o la sua profondità) al suo posto sulla carta."""
    k, x0, y0 = posa(nome); M = np.array([[k, 0, x0], [0, k, y0]], 'float32'); n = max(1, round(1 / k)); v = v if n == 1 else cv2.GaussianBlur(v, (0, 0), .35 / k)
    return cv2.warpAffine(v, M, (L, A), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE if fuori is None else cv2.BORDER_CONSTANT, borderValue=0)

def scena(nome):
    a = np.array(Image.open(SRC / 'disegni' / f'{nome}.png').convert('RGB')); return sulla_carta(nome, a), sulla_carta(nome, np.full(a.shape[:2], 255, 'uint8'), 0) > 250

def viso(nome):
    k, x0, y0 = posa(nome); (fx, fy), r = TUTTI[nome][3:5]; w = Image.open(SRC / 'disegni' / f'{nome}.png').width / 500; return fx * w * k + x0, fy * w * k + y0, r

def intera(nome):
    """La carta come si vede da ferma."""
    c = Image.fromarray(scena(nome)[0]); q = cornice(nome); c.paste(q, (0, 0), q); return c

def lamina(im):
    """Quanto è dorato ogni punto: è lì che la carta riflette la luce."""
    h = cv2.cvtColor(np.array(im.convert('RGB')), cv2.COLOR_RGB2HSV).astype('float32')
    m = np.clip((h[..., 2] - 150) / 70, 0, 1) * np.clip((h[..., 1] - 110) / 60, 0, 1) * ((h[..., 0] > 9) & (h[..., 0] < 28))
    return cv2.GaussianBlur(m.astype('float32'), (0, 0), 1)


def salva(im, nome, q=82): im.save(OUT / f'{nome}.webp', quality=q, method=4)

def fai_carta(nome): salva(intera(nome), f'carta-{nome}', 86)

if __name__ == '__main__':
    with ProcessPoolExecutor(6) as ex: list(ex.map(fai_carta, CARTE))
    salva(Image.open(SRC / 'retro.png').convert('RGB').resize((L, A), Image.LANCZOS), 'retro', 88)
