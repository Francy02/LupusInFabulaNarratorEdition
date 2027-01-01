'use strict'
// Il villaggio: una scena dipinta da codice che cambia ora con la partita. Un trullo per giocatore, una luce per ogni vivo.
const Scena = (() => {
  // cielo dall'alto all'orizzonte, terreno, luce sulle pietre, ombra delle pietre, colline, nuvole, stelle, astro
  const ORE = {
    notte:      { cielo: ['#050b1c', '#0d2147', '#2a4a7c'], suolo: '#0a1222', luce: '#8fa3c4', ombra: '#131d38', colli: '#13264c', nubi: '#7d97c6', stelle: 1, astro: 'luna', y: 17, x: 24 },
    crepuscolo: { cielo: ['#10163a', '#473462', '#d2794f'], suolo: '#0e1427', luce: '#d3a08f', ombra: '#2a2145', colli: '#3a2b55', nubi: '#e49a7a', stelle: .55, astro: 'luna', y: 20, x: 76 },
    alba:       { cielo: ['#26386f', '#a65f7e', '#f8b877'], suolo: '#151a33', luce: '#f3c9a0', ombra: '#4c3a5e', colli: '#6d4a70', nubi: '#ffc4a0', stelle: .12, astro: 'sole', y: 74, x: 70 },
    giorno:     { cielo: ['#2a5c8f', '#6fa6c0', '#f3dcab'], suolo: '#14223a', luce: '#f8ead0', ombra: '#7d7286', colli: '#6c8ba0', nubi: '#fff4e0', stelle: 0, astro: 'sole', y: 26, x: 74 },
    tramonto:   { cielo: ['#2b1a42', '#9c3645', '#f59442'], suolo: '#1c1327', luce: '#f0a873', ombra: '#43233f', colli: '#5c2a48', nubi: '#ff9d6b', stelle: .15, astro: 'sole', y: 70, x: 26 },
    rogo:       { cielo: ['#12070f', '#4f1420', '#d8501f'], suolo: '#180c12', luce: '#e08550', ombra: '#301019', colli: '#3d121d', nubi: '#c2432a', stelle: .3, astro: 'luna rossa', y: 17, x: 24 },
    sangue:     { cielo: ['#0c050d', '#390d1b', '#8f2430'], suolo: '#14090f', luce: '#c27a76', ombra: '#2a0f1c', colli: '#340f1e', nubi: '#a83a42', stelle: .7, astro: 'luna rossa', y: 20, x: 50 },
    follia:     { cielo: ['#170f3c', '#5a2a86', '#f0906a'], suolo: '#150f2b', luce: '#d9a5d0', ombra: '#33205a', colli: '#46267a', nubi: '#d98ad0', stelle: .8, astro: 'luna', y: 20, x: 50 },
    bosco:      { cielo: ['#071d22', '#1f5551', '#e0b35c'], suolo: '#0b1b1f', luce: '#c9c79a', ombra: '#1b3a3c', colli: '#1c4644', nubi: '#a9cfa8', stelle: .7, astro: 'luna', y: 20, x: 50 },
    buio:       { cielo: ['#000', '#000', '#010103'], suolo: '#000', luce: '#000', ombra: '#000', colli: '#000', nubi: '#000', stelle: 0, astro: 'niente', y: 20, x: 24 }
  }
  const ALTO = 640, ORIZZ = 500  // la tela: l'orizzonte del villaggio sta a 500 px, sotto c'è solo terra
  const el = document.getElementById('scena')
  el.innerHTML = '<div class="cielo"></div><div class="mondo"><div class="astro"><canvas width="360" height="360"></canvas></div><canvas class="tela"></canvas><canvas class="tela"></canvas><div class="luci"></div></div><div class="faville"></div>'
  const [cielo, mondo, faville] = el.children, astro = mondo.children[0], tele = [mondo.children[1], mondo.children[2]], luci = mondo.children[3]
  let ora = null, quanti = 0, davanti = 0, largo = 0, posti = []

  const caso = seme => () => (seme = seme * 16807 % 2147483647) / 2147483647
  const rgb = h => { h = h.length === 4 ? h.replace(/[^#]/g, '$&$&') : h; return [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)) }
  const mix = (a, b, t) => { const x = typeof a === 'string' ? rgb(a) : a, y = typeof b === 'string' ? rgb(b) : b; return x.map((v, i) => v + (y[i] - v) * t) }
  const css = (c, a = 1) => { const v = typeof c === 'string' ? rgb(c) : c; return `rgba(${v.map(Math.round)},${a})` }

  // rumore morbido, per nuvole e luna
  function rumore(seme, n) {
    const r = caso(seme), v = Float32Array.from({ length: n * n }, r), s = t => t * t * (3 - 2 * t)
    const a = (x, y) => { const i = Math.floor(x), j = Math.floor(y), u = s(x - i), w = s(y - j), q = (p, o) => v[((o % n + n) % n) * n + (p % n + n) % n]; return (q(i, j) * (1 - u) + q(i + 1, j) * u) * (1 - w) + (q(i, j + 1) * (1 - u) + q(i + 1, j + 1) * u) * w }
    return (x, y, k = 5) => { let t = 0, m = .5, z = 0; for (let i = 0; i < k; i++) { t += a(x, y) * m; z += m; x = x * 2 + 3.7; y = y * 2 + 9.1; m *= .5 } return t / z }
  }
  const nube = rumore(77, 32), mare = rumore(41, 16)
  const telaNuova = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h })

  function luna() {
    const c = astro.firstChild.getContext('2d'), n = 360, im = c.createImageData(n, n), R = 179
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const dx = (x - 180) / R, dy = (y - 180) / R, d = Math.hypot(dx, dy), i = (y * n + x) * 4; if (d > 1.01) continue
      const z = Math.sqrt(Math.max(0, 1 - d * d)), u = dx / (.55 + z * .6), w = dy / (.55 + z * .6)
      const m = Math.max(0, Math.min(1, (mare(u * 1.7 + 5.2, w * 1.7 + 2.1, 5) - .43) * 4.2)), g = mare(u * 9 + 1, w * 9 + 4, 4)
      const l = (.80 + z * .24) * (1 - m * .30) * (.88 + g * .24)
      im.data[i] = 255 * Math.min(1, l * 1.02); im.data[i + 1] = 255 * Math.min(1, l * .93); im.data[i + 2] = 255 * Math.min(1, l * .76); im.data[i + 3] = 255 * Math.min(1, (1.008 - d) * R / 1.6)
    }
    c.putImageData(im, 0, 0)
    c.globalCompositeOperation = 'source-atop'
    const r = caso(9)
    for (let i = 0; i < 26; i++) { const a = r() * 7, d = Math.sqrt(r()) * 158, x = 180 + Math.cos(a) * d, y = 180 + Math.sin(a) * d, q = 2 + r() * r() * 13; c.fillStyle = 'rgba(70,58,44,.17)'; c.beginPath(); c.arc(x, y, q, 0, 7); c.fill(); c.strokeStyle = 'rgba(255,248,220,.34)'; c.lineWidth = 1.2; c.beginPath(); c.arc(x + .8, y + .8, q, .2, 2.6); c.stroke() }
  }

  // ---- il villaggio ----
  // posti dei trulli, dal centro in fuori: [x da -1 a 1, fila (0 davanti), scala]
  const PIANTA = [[-.30, 0, 1], [.34, 0, .94], [.02, 1, 1], [-.72, 0, .86], [.78, 0, .9], [-.50, 1, .96], [.52, 1, 1.02], [-.16, 2, 1], [.24, 2, .94], [-.94, 1, .9], [.93, 1, .9], [-.72, 2, 1], [.70, 2, 1], [-.42, 3, 1], [.44, 3, 1], [.02, 3, 1.05], [-.90, 3, .95], [.92, 3, .95]]
  const FILA = [[92, 0], [68, -34], [50, -60], [36, -80]]  // larghezza e quota di ogni fila

  function pietre(c, r, x0, x1, y, h, luce, ombra, da, passo, arco) {  // un corso di pietre, più chiaro verso la luce
    let x = x0
    while (x < x1 - .5) {
      const w = Math.min(x1 - x, passo * (.65 + r() * .8)), t = (x + w / 2 - x0) / (x1 - x0), u = da < 0 ? t : 1 - t
      const k = Math.min(1, Math.max(0, Math.pow(u, 1.15) * 1.05 + (r() - .5) * .26)), e = arco * (1 - Math.pow(2 * t - 1, 2))
      c.fillStyle = css(mix(luce, ombra, k)); c.fillRect(x, y + e + (r() - .5) * .5, w - .55, h - .5); x += w
    }
  }
  function trullo(c, r, x, base, L, o, lontano, acceso) {
    const luce = mix(o.luce, o.colli, lontano * .55), ombra = mix(o.ombra, o.colli, lontano * .45), da = o.x < 50 ? -1 : 1
    const hm = L * .34, lw = L * .92, cono = L * .86, y0 = base - hm, muro = mix(luce, '#ffffff', .12)
    // muro a calce
    let g = c.createLinearGradient(x - lw / 2, 0, x + lw / 2, 0); const a = da < 0 ? [0, 1] : [1, 0]
    g.addColorStop(a[0], css(muro)); g.addColorStop(.45, css(mix(muro, ombra, .38))); g.addColorStop(a[1], css(ombra))
    c.fillStyle = g; c.beginPath(); c.moveTo(x - lw / 2, y0); c.lineTo(x + lw / 2, y0); c.lineTo(x + lw / 2 + L * .02, base); c.quadraticCurveTo(x, base + L * .07, x - lw / 2 - L * .02, base); c.fill()
    for (let i = 0; i < 16; i++) { c.fillStyle = css(r() > .5 ? luce : ombra, .10); c.fillRect(x - lw / 2 + r() * lw * .9, y0 + r() * hm, 3 + r() * L * .12, 1 + r() * 2) }
    // cono a corsi di chiancarelle
    const n = Math.max(8, Math.round(L / 5.2)), h = cono / n
    for (let i = 0; i < n; i++) {
      const t = i / n, m = L * .56 * (1 - Math.pow(t, .93)) + L * .035
      pietre(c, r, x - m, x + m, y0 - (i + 1) * h + h * .2, h + .7, luce, ombra, da, Math.max(3.4, L * .085), L * .055 * (1 - t))
    }
    c.fillStyle = css(mix('#02040c', ombra, .4), .55); c.beginPath(); c.ellipse(x, y0 + L * .045, L * .47, L * .035, 0, 0, Math.PI); c.fill()  // ombra della gronda
    // pinnacolo
    const py = y0 - cono; c.fillStyle = css(mix(luce, '#fff', .25)); c.fillRect(x - L * .03, py - L * .05, L * .06, L * .09); c.beginPath(); c.arc(x, py - L * .085, L * .048, 0, 7); c.fill()
    c.fillStyle = css(ombra, .5); c.beginPath(); c.arc(x - da * L * .018, py - L * .078, L * .034, 0, 7); c.fill()
    // porta ad arco, spenta: la luce la mette lo strato sopra
    const { x: px, y: py2, w: pw, h: ph } = acceso
    c.fillStyle = css(mix(ombra, '#000', .55)); c.beginPath(); c.moveTo(px - pw / 2, py2 + ph / 2); c.lineTo(px - pw / 2, py2 - ph / 2 + pw / 2); c.arc(px, py2 - ph / 2 + pw / 2, pw / 2, Math.PI, 0); c.lineTo(px + pw / 2, py2 + ph / 2); c.fill()
  }
  // la luce di ogni casa: la porta davanti, dietro una finestrella nel primo punto non coperto dai tetti
  function luce(g, davanti) {
    const { x, base, L } = g, coperto = (px, py, m) => davanti.some(t => { const y0 = t.base - t.L * .34, k = (y0 - py) / (t.L * .86); return py < t.base && Math.abs(px - t.x) < (k < 0 ? t.L * .5 : k > 1.12 ? 0 : t.L * (.56 * (1 - k) + .05)) + m })
    if (!g.fila) return { x: x + g.lato * L * .1, y: base - L * .13, w: L * .2, h: L * .3, L }
    const w = Math.max(6, L * .16), h = w * 1.45
    for (const v of [.17, .26, .44, .56, .68]) for (const u of [0, .1, -.1, .2, -.2, .3, -.3]) {
      const m = v < .34 ? .4 : .56 * (1 - (v - .34) / .86) - .1, px = x + u * L, py = base - v * L
      if (Math.abs(u) <= m && !coperto(px, py + h / 2, w * .7)) return { x: px, y: py, w, h, L }
    }
    return { x, y: base - L * .72, w, h, L }
  }
  function cipresso(c, r, x, base, h, o, lontano) {
    const scuro = mix(mix(o.ombra, '#04120f', .55), o.colli, lontano * .5), chiaro = mix(scuro, o.luce, .30), w = h * .15, da = o.x < 50 ? -1 : 1
    c.fillStyle = css(scuro); c.beginPath(); c.moveTo(x, base - h); c.bezierCurveTo(x + w * .9, base - h * .7, x + w * 1.3, base - h * .2, x + w * .4, base); c.lineTo(x - w * .4, base); c.bezierCurveTo(x - w * 1.3, base - h * .2, x - w * .9, base - h * .7, x, base - h); c.fill()
    for (let i = 0; i < h * .9; i++) { const t = Math.pow(r(), .8), m = w * (.15 + .95 * Math.sin(Math.min(1, t * 1.15) * 2.2)), u = r() * 2 - 1, px = x + u * m, py = base - h * (1 - t) ; c.strokeStyle = css(u * da > .1 ? chiaro : scuro, .5); c.lineWidth = 1; c.beginPath(); c.moveTo(px, py); c.lineTo(px + u * 2, py - 4 - r() * 4); c.stroke() }
  }
  function ulivo(c, r, x, base, s, o) {
    const scuro = mix(o.ombra, '#0b1a1a', .5), chiaro = mix(scuro, o.luce, .42), da = o.x < 50 ? -1 : 1
    c.strokeStyle = css(mix(scuro, '#000', .35)); c.lineCap = 'round'; c.lineWidth = s * .13; c.beginPath(); c.moveTo(x, base); c.quadraticCurveTo(x - s * .12, base - s * .25, x + s * .05, base - s * .5); c.stroke(); c.lineWidth = s * .07; c.beginPath(); c.moveTo(x, base - s * .25); c.quadraticCurveTo(x + s * .2, base - s * .4, x + s * .3, base - s * .55); c.stroke()
    for (let i = 0; i < 150; i++) { const a = r() * 6.3, d = Math.sqrt(r()), px = x + s * .06 + Math.cos(a) * d * s * .56, py = base - s * .72 + Math.sin(a) * d * s * .34, k = Math.cos(a) * da * .5 - Math.sin(a) * .6 + (r() - .5) * .7; c.fillStyle = css(k > .28 ? chiaro : scuro, k > .28 ? .75 : .9); c.beginPath(); c.ellipse(px, py, s * .055, s * .03, r() * 3, 0, 7); c.fill() }
  }

  function dipingi(tela, o, n, dpr = Math.min(2, devicePixelRatio || 1)) {
    const W = largo, c = tela.getContext('2d'), r = caso(4242)
    tela.width = W * dpr; tela.height = ALTO * dpr; tela.style.width = W + 'px'; tela.style.height = ALTO + 'px'
    c.scale(dpr, dpr)
    const cx = W / 2, mezzo = Math.min(W, 620) / 2
    // stelle
    if (o.stelle) for (let i = 0; i < W / 2.6; i++) { const y = Math.pow(r(), 1.3) * (ORIZZ - 130), q = r(), z = q > .965 ? 1.7 : q > .8 ? 1.05 : .65; c.fillStyle = `rgba(255,${238 - r() * 30},${225 - r() * 60},${(.3 + r() * .7) * o.stelle * (1 - y / ORIZZ * .6)})`; const x = r() * W; c.beginPath(); c.arc(x, y, z, 0, 7); c.fill(); if (z > 1.5) { c.fillRect(x - 5, y - .3, 10, .6); c.fillRect(x - .3, y - 5, .6, 10) } }
    // nuvole
    const nw = 200, nh = 150, t = telaNuova(nw, nh), tc = t.getContext('2d'), im = tc.createImageData(nw, nh), col = rgb(o.nubi), ox = o.astro === 'niente' ? 0 : 1
    for (let y = 0; y < nh; y++) for (let x = 0; x < nw; x++) {
      const u = x / nw * 3.1 * Math.min(1.6, W / 420), v = y / nh * 5.4, d = nube(u + 3, v, 5), e = nube(u + 3.10, v + .16, 5), fascia = Math.pow(Math.sin(Math.min(1, y / nh * 1.02) * Math.PI), .8)
      const a = Math.max(0, d - .50) * 4.4 * fascia, l = Math.max(0, Math.min(1, .45 + (d - e) * 7)), i = (y * nw + x) * 4
      const k = mix(mix(o.cielo[1], '#000', .12), col, l); im.data[i] = k[0]; im.data[i + 1] = k[1]; im.data[i + 2] = k[2]; im.data[i + 3] = Math.min(215, a * 255) * ox * (o.stelle > .9 ? .62 : .72)
    }
    tc.putImageData(im, 0, 0); c.imageSmoothingQuality = 'high'; c.drawImage(t, 0, 60, W, ORIZZ - 130)
    // colline lontane con un borgo e le sue lucine
    const colle = (y, amp, f, k, seme) => { c.beginPath(); c.moveTo(0, ALTO); for (let x = 0; x <= W; x += 4) c.lineTo(x, y - Math.sin((x - cx) / f + seme) * amp - Math.sin((x - cx) / f * 2.3 + seme * 2) * amp * .35); c.lineTo(W, ALTO); c.fillStyle = css(k); c.fill() }
    colle(ORIZZ - 122, 13, 120, mix(o.colli, o.cielo[2], .52), 1.2)
    const bx = cx + mezzo * .56
    for (let i = 0; i < 34; i++) { const u = (r() - .5) * 2, x = bx + u * 62, h = 7 + r() * 9, w = 6 + r() * 9, y = ORIZZ - 124 - (1 - u * u) * 24 + r() * 10; c.fillStyle = css(mix(mix(o.colli, o.cielo[2], .34), o.luce, r() * .16)); c.fillRect(x, y, w, h + 26); if (r() > .45) { c.fillStyle = 'rgba(255,196,104,.85)'; c.fillRect(x + w * .4, y + 3, 1.5, 2) } }
    c.fillStyle = css(mix(o.colli, o.cielo[2], .28)); c.fillRect(bx - 5, ORIZZ - 176, 9, 40); c.beginPath(); c.moveTo(bx - 7, ORIZZ - 176); c.lineTo(bx - .5, ORIZZ - 190); c.lineTo(bx + 6, ORIZZ - 176); c.fill(); c.fillStyle = 'rgba(255,205,120,.9)'; c.fillRect(bx - 2, ORIZZ - 170, 3, 5)
    colle(ORIZZ - 98, 11, 90, mix(o.colli, o.cielo[2], .2), 2.6)
    // foschia
    const f = c.createLinearGradient(0, ORIZZ - 170, 0, ORIZZ - 20); f.addColorStop(0, css(o.cielo[2], 0)); f.addColorStop(.6, css(o.cielo[2], .34)); f.addColorStop(1, css(o.cielo[2], 0)); c.fillStyle = f; c.fillRect(0, ORIZZ - 170, W, 150)
    // file di trulli, dalla più lontana
    const geo = PIANTA.slice(0, n).map((p, i) => ({ i, fila: p[1], lato: i % 2 ? .6 : -.6, x: cx + p[0] * mezzo, base: ORIZZ + FILA[p[1]][1] + 6 + (i % 3) * 2, L: FILA[p[1]][0] * p[2] * (mezzo > 230 ? 1.12 : 1) }))
    posti = geo.map(g => luce(g, geo.filter(t => t.fila < g.fila)))
    for (let fila = 3; fila >= 0; fila--) {
      const q = FILA[fila][1], lont = fila / 3
      colle(ORIZZ + q + 7, 5 + fila * 2, 110 - fila * 14, mix(mix(o.suolo, o.colli, .35 + lont * .45), o.luce, .03), fila * 1.7 + .4)
      const alberi = [[[-.98, 74], [.12, 62], [1.02, 80]], [[-.76, 66], [.74, 60], [-.24, 54]], [[-.5, 50], [.47, 44]], [[-.66, 34], [.68, 32], [.22, 28]]][fila]
      for (const [x, h] of alberi) if (fila) cipresso(c, r, cx + x * mezzo, ORIZZ + q + 8, h * 1.12, o, lont)
      for (const g of geo.filter(t => t.fila === fila).sort((a, b) => a.L - b.L)) trullo(c, r, g.x, g.base, g.L, o, lont, posti[g.i])
      if (fila === 1) { ulivo(c, r, cx - mezzo * .16, ORIZZ - 16, 50, o); ulivo(c, r, cx + mezzo * .78, ORIZZ - 18, 46, o) }
    }
    ulivo(c, r, cx - mezzo * 1.0, ORIZZ + 12, 74, o); ulivo(c, r, cx + mezzo * .56, ORIZZ + 14, 50, o)
    // muretto a secco e terra davanti
    for (let i = 0; i < 4; i++) { let x = -6; const y = x => ORIZZ + 14 + i * 6 + Math.pow((x - cx) / W * 2, 2) * -9; while (x < W) { const w = 9 + r() * 15; if (Math.abs(x + w / 2 - cx) > 24) { c.fillStyle = css(mix(mix(o.luce, o.ombra, .45 + r() * .4), o.suolo, .22 + i * .16)); c.beginPath(); c.roundRect(x, y(x) + r() * 1.5, w - 1.3, 5.4, 1.8); c.fill() } x += w } }
    const g = c.createLinearGradient(0, ORIZZ + 14, 0, ORIZZ + 74); g.addColorStop(0, css(o.suolo, 0)); g.addColorStop(.5, css(o.suolo, .82)); g.addColorStop(1, css(o.suolo, 1)); c.fillStyle = g; c.fillRect(0, ORIZZ + 14, W, ALTO)
    // grana leggera, come sulle carte
    c.globalCompositeOperation = 'overlay'; for (let i = 0; i < W * 5; i++) { c.fillStyle = r() > .5 ? 'rgba(255,255,255,.05)' : 'rgba(0,0,0,.07)'; c.fillRect(r() * W, r() * (ORIZZ + 20), 1.4, 1.4) } c.globalCompositeOperation = 'source-over'
  }

  // i paesaggi tornano più volte nella partita e dipingerli è il lavoro più pesante del telefono: si tengono gli ultimi
  const pronti = new Map(), PIENO = 6, nome_ = (nome, n) => [nome, n, largo].join(), stretto = n => Math.max(5, Math.min(18, n))
  function paesaggio(nome, n) {
    const k = nome_(nome, n); let p = pronti.get(k)
    if (p) pronti.delete(k)
    else { const prima = posti, tela = document.createElement('canvas'); dipingi(tela, ORE[nome], n); p = { tela, posti }; posti = prima }
    pronti.set(k, p); if (pronti.size > PIENO) { const [x, y] = pronti.entries().next().value; y.tela.width = y.tela.height = 0; pronti.delete(x) }
    return p
  }
  // si dipinge in anticipo, uno alla volta, quando non succede niente
  let lavoro = 0
  function prepara(nomi, n = 9) {
    clearTimeout(lavoro); n = stretto(n)
    const uno = () => { const q = largo && nomi.find(x => !pronti.has(nome_(x, n))); if (q) { paesaggio(q, n); lavoro = setTimeout(uno, 900) } }
    if (nomi.length) lavoro = setTimeout(uno, 2500)
  }

  function accendi(vivi) {
    if (luci.children.length !== posti.length || luci.dataset.w !== String(largo)) {
      luci.dataset.w = largo; const nati = luci.children.length
      luci.innerHTML = posti.map((p, i) => `<i class="${i >= nati && nati ? 'nata' : ''}" style="left:${p.x}px;top:${p.y}px;--w:${p.w}px;--h:${p.h}px;--l:${p.L}px;--d:${(i * 1.37 % 3).toFixed(2)}s"><b></b></i>`).join('')
    }
    ;[...luci.children].forEach((e, i) => e.classList.toggle('spenta', vivi ? !vivi[i] : false))
  }
  let coda = 0
  // nome dell'ora, vivi: un valore per giocatore, orizzonte: a che altezza dello schermo sta il villaggio
  function mostra(nome, { vivi = null, n = vivi?.length || 9, orizzonte = 300, astro: dove = null } = {}) {
    const o = ORE[nome]; n = stretto(n)
    const schermo = document.documentElement.clientWidth
    document.documentElement.style.setProperty('--suolo', o.suolo)
    o.cielo.forEach((c, i) => cielo.style.setProperty('--c' + (i + 1), c))
    // misure scritte su ogni elemento: con una variabile comune Chrome le aggiorna in ritardo mentre il cielo sfuma
    const cima = `calc(${orizzonte}px + env(safe-area-inset-top,0px))`
    el.style.height = `calc(${cima} + 140px)`; mondo.style.transform = `translateY(calc(${cima} - ${ORIZZ}px))`; cielo.style.setProperty('--cima', cima); astro.style.setProperty('--cima', cima)
    document.querySelector('meta[name=theme-color]')?.setAttribute('content', o.cielo[0])
    el.dataset.ora = nome; astro.className = 'astro ' + o.astro
    // il titolo sta in alto a sinistra: la luna gli lascia sempre il posto
    const w = dove?.w ?? Math.max(44, Math.min(112, orizzonte * .28)), basso = orizzonte < 240 && o.astro !== 'sole', y = basso ? .3 : Math.max(o.y / 100, (62 + w / 2) / orizzonte)
    astro.style.left = (dove?.x ?? (basso ? 74 : o.x)) + '%'; astro.style.setProperty('--y', dove?.y ?? y); astro.style.setProperty('--astro', w + 'px')
    if (nome === 'buio') { ora = nome; return }
    if (nome !== ora || n !== quanti || schermo !== largo) {
      const subito = !ora || ora === 'buio' || schermo !== largo; largo = schermo; quanti = n; ora = nome
      const nuova = tele[1 - davanti], vecchia = tele[davanti], p = paesaggio(nome, n); posti = p.posti; davanti = 1 - davanti
      nuova.width = p.tela.width; nuova.height = p.tela.height; nuova.style.width = p.tela.style.width; nuova.style.height = p.tela.style.height; nuova.getContext('2d').drawImage(p.tela, 0, 0)
      nuova.style.transition = subito ? 'none' : ''; nuova.style.zIndex = 2; vecchia.style.zIndex = 1; nuova.style.opacity = 0; nuova.offsetWidth; nuova.style.opacity = 1
      clearTimeout(coda); coda = setTimeout(() => { vecchia.style.opacity = 0 }, subito ? 0 : 850)
    }
    accendi(vivi)
    const brucia = nome === 'rogo'; if (brucia !== !!faville.children.length) faville.innerHTML = brucia ? Array.from({ length: 22 }, (_, i) => `<i style="left:${(i * 37 + 11) % 100}%;--t:${3 + i * 7 % 5}s;--d:${-(i * 1.7 % 6)}s;--s:${2 + i % 3}px;--v:${(i % 2 ? 1 : -1) * (12 + i * 5 % 40)}px"></i>`).join('') : ''
  }
  // un paesaggio tutto suo, per l'immagine da mandare agli amici
  function quadro(nome, n, W) {
    const era = [largo, posti], tela = telaNuova(1, 1), o = ORE[nome]; largo = W; dipingi(tela, o, stretto(n), 2); const dipinte = posti; [largo, posti] = era
    return { tela, luci: dipinte, cielo: o.cielo, suolo: o.suolo, orizzonte: ORIZZ, alto: ALTO, luna: o.astro.startsWith('luna') && astro.firstChild, rossa: o.astro === 'luna rossa' }
  }
  luna()
  let fermo; addEventListener('resize', () => { clearTimeout(fermo); fermo = setTimeout(() => { if (ora && ora !== 'buio' && document.documentElement.clientWidth !== largo) Scena.rifai?.() }, 200) })
  return { mostra, prepara, quadro }
})()
