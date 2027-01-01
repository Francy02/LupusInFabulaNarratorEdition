'use strict'
// L'immagine da mandare agli amici a fine partita: chi ha vinto e chi era chi. La dipinge il telefono, e non passa da nessun server.
const Ricordo = (() => {
  const W = 540, K = 2, LATO = 32  // si disegna largo 540 e si salva al doppio
  const ORA = { buoni: 'alba', lupi: 'sangue', pazzo: 'follia', criceto: 'bosco' }
  const carica = src => new Promise(si => {
    if (!src) return si(null)
    const im = new Image(); if (lontano(src)) im.crossOrigin = 'anonymous'
    im.onload = () => si(im); im.onerror = () => lontano(src) ? carica(qui(src)).then(si) : si(null); im.src = src
  })
  // i simboli dei ruoli sono gli stessi dello schermo: se ne prende il tracciato
  let simboli = null
  async function tracciati() {
    if (simboli) return simboli
    let dove = document; if (ICONE) try { dove = new DOMParser().parseFromString(await (await fetch(ICONE)).text(), 'image/svg+xml') } catch { }
    return simboli = Object.fromEntries([...dove.querySelectorAll('symbol[id]')].filter(s => s.querySelector('path[fill-rule]')).map(s => [s.id, new Path2D(s.querySelector('path').getAttribute('d'))]))
  }
  const COLORI = { lupi: ['#e8604d', '#4a1420'], buoni: ['#ffd58a', '#1d2c50'], solo: ['#d6a8ff', '#33205a'] }

  async function fai(s) {
    const vinti = s.vincitori, tutti = [...s.giocatori].sort((a, b) => vinti.includes(b.id) - vinti.includes(a.id) || b.vivo - a.vivo), su = tutti.filter(x => vinti.includes(x.id)), giu = tutti.filter(x => !vinti.includes(x.id))
    const [facce, segni] = await Promise.all([Promise.all(tutti.map(async x => [x.id, await carica(faccia(x))])).then(Object.fromEntries), tracciati(), ...['700 40px', '400 16px', 'italic 400 20px'].map(f => document.fonts.load(`${f} Libertinus`).catch(() => { }))])
    const grandi = su.length < 5 ? su.length || 1 : su.length < 9 && su.length !== 5 ? 4 : 5, piccoli = giu.length < 11 ? 5 : 6
    const largo = { 1: 132, 2: 126, 3: 118, 4: 98, 5: 80 }[grandi], stretto = piccoli === 5 ? 68 : 58, file = (n, c) => Math.ceil(n / c)
    const alta = (w, grande) => w * 1.25 + (grande ? 56 : 46), CIMA = 332
    const punti = (s.serata || []).filter(r => r.vinte).sort((a, b) => b.vinte - a.vinte).slice(0, 3), piu = Math.max(0, ...(s.serata || []).map(r => r.partite)) > 1 && punti.length
    const A = Math.round(CIMA + file(su.length, grandi) * alta(largo, 1) + (giu.length ? 46 + file(giu.length, piccoli) * alta(stretto) : 0) + (piu ? 62 : 14) + 84)
    const tela = Object.assign(document.createElement('canvas'), { width: W * K, height: A * K }), c = tela.getContext('2d'); c.scale(K, K); c.imageSmoothingQuality = 'high'

    // il cielo, la luna e il villaggio della partita, con una luce accesa per ogni vivo
    const q = Scena.quadro(ORA[s.vince] || 'notte', s.giocatori.length, W), terra = CIMA - 62, cielo = c.createLinearGradient(0, 0, 0, terra); q.cielo.forEach((k, i) => cielo.addColorStop(i / 2, k))
    c.fillStyle = cielo; c.fillRect(0, 0, W, terra + 20); c.fillStyle = q.suolo; c.fillRect(0, terra + 20, W, A)
    if (q.luna) { c.drawImage(q.luna, W - 118, 34, 70, 70); if (q.rossa) { c.globalCompositeOperation = 'multiply'; c.fillStyle = '#e0604a'; c.beginPath(); c.arc(W - 83, 69, 30, 0, 7); c.fill(); c.globalCompositeOperation = 'source-over' } }
    c.drawImage(q.tela, 0, terra - q.orizzonte, W, q.alto)
    q.luci.forEach((p, i) => { if (!s.giocatori[i]?.vivo) return; const x = p.x, y = terra - q.orizzonte + p.y, g = c.createRadialGradient(x, y, 1, x, y, p.h * 2.2); g.addColorStop(0, '#ffb64a90'); g.addColorStop(1, '#ffb64a00'); c.fillStyle = g; c.fillRect(x - p.h * 3, y - p.h * 3, p.h * 6, p.h * 6); c.fillStyle = '#ffd27a'; c.beginPath(); c.roundRect(x - p.w / 2, y - p.h / 2, p.w, p.h, [p.w / 2, p.w / 2, 1, 1]); c.fill() })

    const scrivi = (t, x, y, f, colore, max = W - 2 * LATO) => { c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.fillStyle = colore; let [, peso, px] = f.match(/^(.*?)(\d+)px$/); do c.font = `${peso}${px}px Libertinus,Georgia,serif`; while (c.measureText(t).width > max && --px > 8); c.fillText(t, x, y) }
    const [, sopra, grande] = EPILOGHI[s.vince]
    c.shadowColor = '#05060fcc'; c.shadowBlur = 16; c.shadowOffsetY = 3; scrivi(sopra, W / 2, 78, 'italic 400 24px', '#ffe6bd'); scrivi(grande, W / 2, 134, '700 60px', '#fff0d2'); c.shadowColor = 'transparent'; c.shadowBlur = c.shadowOffsetY = 0

    const riquadro = (x, px, y, w, vinto) => {
      const h = w * 1.25, r = [w * .5, w * .5, w * .14, w * .14], im = facce[x.id]
      c.save(); c.shadowColor = '#000b'; c.shadowBlur = 14; c.shadowOffsetY = 5; c.fillStyle = '#0a1222'; c.beginPath(); c.roundRect(px, y, w, h, r); c.fill(); c.restore()
      c.save(); c.beginPath(); c.roundRect(px, y, w, h, r); c.clip()
      if (im) { const k = Math.max(w / im.naturalWidth, h / im.naturalHeight), a = im.naturalWidth * k, b = im.naturalHeight * k; c.drawImage(im, px + (w - a) / 2, y + (h - b) / 2, a, b) }
      else { c.fillStyle = TINTE[x.tinta] || '#2b4468'; c.fillRect(px, y, w, h); scrivi([...x.nome][0].toUpperCase(), px + w / 2, y + h * .68, `700 ${Math.round(w * .62)}px`, '#fff3d9') }
      if (!x.vivo) { c.globalCompositeOperation = 'saturation'; c.fillStyle = '#000'; c.fillRect(px, y, w, h); c.globalCompositeOperation = 'source-over'; c.fillStyle = '#0a122252'; c.fillRect(px, y, w, h) }
      c.restore(); c.lineWidth = vinto ? 3 : 1.5; c.strokeStyle = vinto ? '#f4b04d' : '#ffe6bd66'; c.beginPath(); c.roundRect(px, y, w, h, r); c.stroke()
      const R = w * .2, sx = px + w - R * .55, sy = y + h - R * .75, [oro, fondo] = COLORI[parte(x.ruolo)]; c.fillStyle = fondo; c.strokeStyle = oro; c.lineWidth = 1.5; c.beginPath(); c.arc(sx, sy, R, 0, 7); c.fill(); c.stroke()
      if (segni[x.ruolo]) { c.save(); c.translate(sx - R * .7, sy - R * .7); c.scale(R * .014, R * .014); c.fillStyle = oro; c.fill(segni[x.ruolo], 'evenodd'); c.restore() }
      const t = vinto ? 20 : 16; scrivi(x.nome, px + w / 2, y + h + t + 2, `700 ${t}px`, '#fff0d2', w + 14); scrivi(RUOLI[x.ruolo].nome, px + w / 2, y + h + t * 1.9, `400 ${vinto ? 15 : 14}px`, oro, w + 14)
    }
    const schiera = (gente, y, colonne, w, vinto) => {
      for (let i = 0; i < gente.length; i += colonne) { const fila = gente.slice(i, i + colonne), passo = Math.min((W - 2 * LATO) / fila.length, w + (colonne > 4 ? 16 : 26)), da = W / 2 - passo * fila.length / 2; fila.forEach((x, k) => riquadro(x, da + passo * (k + .5) - w / 2, y, w, vinto)); y += alta(w, vinto) }
      return y
    }
    const filetto = (t, y) => { c.font = 'italic 400 18px Libertinus,Georgia,serif'; const m = c.measureText(t).width / 2 + 14; c.strokeStyle = '#f4b04d70'; c.lineWidth = 1; for (const d of [-1, 1]) { c.beginPath(); c.moveTo(W / 2 + d * m, y - 5); c.lineTo(W / 2 + d * (W / 2 - LATO - 14), y - 5); c.stroke() } scrivi(t, W / 2, y, 'italic 400 18px', '#ffd58a') }
    let y = su.length ? schiera(su, CIMA, grandi, largo, 1) : CIMA
    if (giu.length) { filetto(su.length ? 'e gli altri erano' : 'chi era chi', y + 20); y = schiera(giu, y + 46, piccoli, stretto) }
    if (piu) { filetto('le vittorie della serata', y + 20); scrivi(punti.map(r => `${s.giocatori.find(x => x.id === r.id).nome} ${r.vinte}`).join('   ·   '), W / 2, y + 48, '700 19px', '#fff0d2'); y += 62 } else y += 14

    // la cornice d'oro e la firma
    c.strokeStyle = '#f4b04d'; c.lineWidth = 2; c.beginPath(); c.roundRect(12, 12, W - 24, A - 24, 20); c.stroke(); c.strokeStyle = '#f4b04d66'; c.lineWidth = 1; c.beginPath(); c.roundRect(17, 17, W - 34, A - 34, 16); c.stroke()
    scrivi('Lupus in Fabula' + (FIRMA.edizione ? ' – ' + FIRMA.edizione : ''), W / 2, y + 30, '700 20px', '#ffe6bd')
    scrivi([new Date().toLocaleDateString('it-IT', { day: 'numeric', month: 'long', year: 'numeric' }), FIRMA.sito].filter(Boolean).join('  ·  '), W / 2, y + 52, '400 15px', '#f8ecd4b3')
    const b = await new Promise(si => tela.toBlob(si, 'image/jpeg', .9)); q.tela.width = tela.width = 0
    return new File([b], 'lupus-in-fabula.jpg', { type: 'image/jpeg' })
  }
  return { fai }
})()
