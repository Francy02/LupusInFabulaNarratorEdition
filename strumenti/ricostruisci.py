"""Ricostruisce una parte coperta di un'immagine con pezzi veri, presi dal resto dell'immagine o da altre immagini
della stessa scena (riempimento dal bordo verso l'interno, poi PatchMatch a più scale). Solo numpy e opencv."""
import cv2, numpy as np
r = 3; oy, ox = (v.ravel() for v in np.mgrid[-r:r + 1, -r:r + 1]); QUADRO = np.ones((2 * r + 1,) * 2, 'uint8')
PESO = np.exp(-(oy ** 2 + ox ** 2) / (2 * (r * .9) ** 2)).astype('float32')

def _dal_bordo(I, noto, da_fare, buono, w1, vicinanza, rng):
    """Alla scala più piccola: uno strato alla volta dal bordo, ogni punto copia il pezzo che meglio continua ciò che già c'è."""
    h, w = buono.shape; F = I.reshape(-1, 3).copy(); by, bx = np.nonzero(buono); passo = oy * w + ox
    if len(by) > 26000: q = rng.choice(len(by), 26000, False); by, bx = by[q], bx[q]
    B = F[(by * w + bx)[:, None] + passo]; B2 = (B ** 2).sum(2).T; B = B.reshape(len(by), -1).T; noto = noto.copy(); ny, nx = np.zeros((h, w), int), np.zeros((h, w), int)
    while True:
        orlo = da_fare & ~noto & (cv2.dilate(noto.astype('uint8'), np.ones((3, 3), 'uint8')) > 0)[:h]; orlo[:r] = orlo[-r:] = False; orlo[:, :r] = False; orlo[:, w1 - r:] = False
        ty, tx = np.nonzero(orlo)
        if not len(ty): break
        P = (ty * w + tx)[:, None] + passo; m = noto.ravel()[P] * PESO; T = F[P]; tot = m.sum(1, keepdims=True)
        d = (m @ B2 - 2 * (T * m[..., None]).reshape(len(ty), -1) @ B + (m * (T ** 2).sum(2)).sum(1, keepdims=True)) / tot
        d += vicinanza * (((by - ty[:, None]) / h) ** 2 * 6 + 2 * ((bx % w1 - tx[:, None]) / w1) ** 2)
        # chi copia lo stesso pezzo del vicino resta coerente: niente mosaico
        k = d.argmin(1); F[ty * w + tx] = F[by[k] * w + bx[k]]; ny[ty, tx], nx[ty, tx] = by[k], bx[k]; noto[ty, tx] = True
    return F.reshape(h, w, 3), (ny, nx)

def _livello(I, fiducia, bersaglio, buono, nnf, giri, rng, vicinanza, w1):
    """Migliora I dove bersaglio è vero. fiducia: quanto conta ogni punto (di meno lontano da ciò che si vede davvero).
    Le immagini sono affiancate, ognuna larga w1: si ricostruisce solo la prima."""
    h, w = buono.shape; da = cv2.dilate(bersaglio.astype('uint8'), QUADRO) > 0; da[:r] = da[-r:] = False; da[:, :r] = da[:, w1 - r:] = False
    ty, tx = np.nonzero(da); by, bx = np.nonzero(buono); idx = np.full((h, w), -1); idx[ty, tx] = np.arange(len(ty))
    sy, sx = nnf[0][ty, tx].clip(0, h - 1), nnf[1][ty, tx].clip(0, w - 1); fuori = ~buono[sy, sx]; c = rng.integers(0, len(by), fuori.sum()); sy[fuori], sx[fuori] = by[c], bx[c]
    passo = oy * w + ox; t0 = ty * w + tx; pf = fiducia.ravel()[t0[:, None] + passo] * PESO; pf /= pf.sum(1, keepdims=True); mia = fiducia[ty, tx]
    for giro in range(giri):
        F = I.reshape(-1, 3); T = F[t0[:, None] + passo]
        def dist(q, y, x):
            e = F[(y * w + x)[:, None] + passo]; e -= T[q]; return np.einsum('nkc,nkc,nk->n', e, e, pf[q]) + vicinanza * (((y - ty[q]) / h) ** 2 * 6 + 2 * ((x % w1 - tx[q]) / w1) ** 2)
        d = dist(slice(None), sy, sx)
        def prova(y, x):
            ok = (y >= 0) & (y < h) & (x >= 0) & (x < w); ok[ok] = buono[y[ok], x[ok]]; ok &= (y != sy) | (x != sx); q = np.nonzero(ok)[0]
            if not len(q): return
            n = dist(q, y[q], x[q]); m = n < d[q]; q = q[m]; sy[q], sx[q], d[q] = y[q], x[q], n[m]
        for k in (4, 2, 1) if giro % 2 else (3, 1, 1):
            for dy, dx in ((k, 0), (-k, 0), (0, k), (0, -k)):
                v = idx[(ty + dy).clip(0, h - 1), (tx + dx).clip(0, w - 1)]; prova(np.where(v >= 0, sy[v] - dy, -1), sx[v] - dx)
        R = h // 3
        while R >= 1: prova(sy + rng.integers(-R, R + 1, len(sy)), sx + rng.integers(-R, R + 1, len(sx))); R //= 4
        s2 = np.quantile(d, .3) + 1e-3; g = ((np.exp(-d / (2 * s2)) + 1e-7) * mia)[:, None] * PESO ** 2; g = g.ravel(); dove = (t0[:, None] + passo).ravel(); col = F[(sy * w + sx)[:, None] + passo].reshape(-1, 3)
        tot = np.bincount(dove, g, h * w); nuovo = np.stack([np.bincount(dove, g * col[:, c], h * w) for c in range(3)], 1) / np.maximum(tot, 1e-20)[:, None]
        I = I.copy(); I[bersaglio] = nuovo.reshape(h, w, 3)[bersaglio]
    nnf = nnf[0].copy(), nnf[1].copy(); nnf[0][ty, tx], nnf[1][ty, tx] = sy, sx
    return I.astype('float32'), nnf

def ricostruisci(im, ignoto, vietato, primo, altre=(), largo=120, scale=(8, 5.6, 4, 2.8, 2), giri=(8, 6, 5, 3, 2), vicinanza=2000, seme=5):
    """im: immagine RGB. ignoto: cosa ricostruire (con cura solo fino a `largo` punti dal bordo). vietato: da dove non copiare.
    primo: riempimento sfumato per ciò che resta. altre: [(immagine, dove è utilizzabile)] della stessa misura."""
    H, W = ignoto.shape; rng = np.random.default_rng(seme); nnf = None; base = np.where(ignoto[..., None], primo, im).astype('float32')
    lontano = cv2.distanceTransform(ignoto.astype('uint8'), cv2.DIST_L2, 5); vicino = ignoto & (lontano < largo); tutte = np.concatenate([im] + [a for a, _ in altre], 1)
    for s, n in zip(scale, giri):
        h, w1 = round(H / s), round(W / s); w = w1 * (1 + len(altre)); riduci = lambda x: cv2.resize(x.astype('float32'), (w1, h), interpolation=cv2.INTER_AREA)
        ig = riduci(ignoto) > .02; usa = [~(ig | (riduci(vietato) > .02))] + [riduci(~b) < .02 for _, b in altre]
        for k, u in enumerate(usa): u = cv2.erode(u.astype('uint8'), QUADRO, borderValue=0) > 0; u[:r] = u[-r:] = False; u[:, :r] = u[:, -r:] = False; usa[k] = u
        buono = np.concatenate(usa, 1); J = riduci(base); fino = (riduci(vicino) > .02) & ig; zero = np.zeros((h, w - w1), bool); piu = lambda m: np.concatenate([m, zero], 1)
        fid = np.concatenate([np.maximum(1.25 ** -(riduci(lontano) / s), 1e-3), np.ones((h, w - w1), 'float32')], 1).astype('float32')
        if nnf is None: I = np.concatenate([J] + [riduci(a) for a, _ in altre], 1); I, nnf = _dal_bordo(I, piu(~ig), piu(fino), buono, w1, vicinanza, rng)
        else:
            ph = nnf[0].shape[0]; yy, xx = np.mgrid[0:h, 0:w1]; py, px = (yy * ph // h).clip(0, ph - 1), (xx * pw // w1).clip(0, pw - 1); ny, nx = nnf[0][py, px], nnf[1][py, px]; z = nx // pw
            my = ((ny - py) * h / ph + yy).round().astype(int).clip(0, h - 1); mx = ((nx % pw - px) * w1 / pw + xx).round().astype(int).clip(0, w1 - 1) + z * w1
            nnf = np.zeros((h, w), int), np.zeros((h, w), int); nnf[0][:, :w1], nnf[1][:, :w1] = my, mx
            J = np.where(ig[..., None], cv2.resize(prima, (w1, h), interpolation=cv2.INTER_LINEAR), J); I = np.concatenate([J] + [riduci(a) for a, _ in altre], 1)
        I, nnf = _livello(I, fid, piu(fino), buono, nnf, n, rng, vicinanza, w1); prima, pw = I[:, :w1], w1
    # a piena risoluzione si copiano i punti originali, uno per uno: la grana resta quella del disegno
    ty, tx = np.nonzero(vicino); male = np.concatenate([ignoto] + [~b for _, b in altre], 1); lenta = np.where(ignoto[..., None], cv2.resize(prima, (W, H), interpolation=cv2.INTER_CUBIC), im).astype('float32')
    qy, qx = (ty * h // H).clip(0, h - 1), (tx * w1 // W).clip(0, w1 - 1); z = nnf[1][qy, qx] // w1
    y = (ty + (nnf[0][qy, qx] - qy) * H / h).round().astype(int).clip(0, H - 1); x = (tx + (nnf[1][qy, qx] % w1 - qx) * W / w1).round().astype(int).clip(0, W - 1) + z * W
    ok = ~male[y, x]; fine = lenta.copy(); fine[ty[ok], tx[ok]] = tutte[y[ok], x[ok]]
    b = lambda v: cv2.GaussianBlur(v, (0, 0), 6); misto = fine - b(fine) + b(lenta)  # colori generali dalla versione mediata, dettagli dalla copia
    f = cv2.GaussianBlur((ignoto & ~vicino).astype('float32'), (0, 0), 14)[..., None]; misto = misto * (1 - f) + primo * f
    return np.where(ignoto[..., None], misto, im).clip(0, 255).astype('uint8')
