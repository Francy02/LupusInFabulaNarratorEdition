'use strict'
// Il gioco a distanza: si tiene premuto e si parla. La voce va da un telefono all'altro senza passare dal server,
// che li presenta (i «segnali») e dice chi ha la parola. Chi non ce l'ha, di notte o da morto, non si sente nemmeno se bara:
// sono gli altri telefoni a lasciare passare soltanto le voci annunciate dal server
const Radio = (() => {
  const sessione = Math.random().toString(36).slice(2, 10), fili = new Map()  // id del giocatore -> il nostro collegamento con lui
  const barra = document.querySelector('#radio'), tasto = barra.querySelector('button')
  let ponti = null, arrivano = null, mic = null, apre = null, giu = 0, parlo = false, fisso = false, negato = '', voci = [], conta = 0, detto = '', avvisato = false
  const attiva = () => !!S && !!noi.id && S.regole.dove === 'distanza'
  const passa = id => voci.includes(id) && voce.pref.voci !== false
  const altri = () => S.giocatori.filter(x => x.id !== noi.id && x.online)
  const segnala = (a, d) => { if (ws?.readyState === 1) ws.send(JSON.stringify({ t: 'segnale', a, d })) }
  const unaVolta = (chi, che, ms) => new Promise(si => { const fine = () => { clearTimeout(t); chi.removeEventListener(che, prova); si() }, prova = () => { if (chi.iceGatheringState === 'complete') fine() }, t = setTimeout(fine, ms); chi.addEventListener(che, prova); prova() })

  // ---- i collegamenti. Chiama sempre quello dei due con l'id più basso: l'altro si fa vivo con un «ciao»
  function taglia(id) { const f = fili.get(id); if (!f) return; fili.delete(id); clearTimeout(f.t); f.audio?.pause(); if (f.audio) f.audio.srcObject = null; f.pc?.close() }
  function apri(id, prove = 0) {
    taglia(id)
    const pc = new RTCPeerConnection({ iceServers: ponti, bundlePolicy: 'max-bundle' }), f = { pc, prove, altro: null, nato: Date.now(), su: false, k: ++conta }
    fili.set(id, f)
    pc.ontrack = e => {
      f.traccia = e.track; f.traccia.enabled = passa(id)
      f.audio = new Audio(); f.audio.autoplay = true; f.audio.playsInline = true; f.audio.srcObject = new MediaStream([e.track]); f.audio.play().catch(() => { })
    }
    pc.onconnectionstatechange = () => {
      if (fili.get(id) !== f) return
      if (pc.connectionState === 'connected') { clearTimeout(f.t); f.su = true; f.prove = 0 }
      else if (pc.connectionState === 'failed') riprova(id, 300)
      else if (pc.connectionState === 'disconnected') riprova(id, 6000)
      mostra()
    }
    f.t = setTimeout(() => riprova(id, 0), 14000)  // nessuna risposta
    return f
  }
  function riprova(id, fra) {
    const f = fili.get(id); if (!f) return
    clearTimeout(f.t); f.t = setTimeout(() => {
      if (fili.get(id) !== f || f.pc?.connectionState === 'connected') return
      const prove = f.prove + 1, x = attiva() && g(id); taglia(id); if (!x?.online) return
      if (prove === 3 && !avvisato) avvisato = true, avvisa(`La voce non arriva fino a ${x.nome}. Provate con il Wi-Fi.`)
      cerca(id, prove, true)
    }, fra + Math.min(60000, 1500 * 2 ** f.prove) * (fra ? .3 : 1))
  }
  function cerca(id, prove = 0, forza = false) {
    if (noi.id < id) return chiama(id, prove).catch(() => riprova(id, 0))
    const f = { prove, nato: Date.now(), altro: null }; fili.set(id, f); segnala(id, { ciao: sessione, forza }); f.t = setTimeout(() => riprova(id, 0), 14000)
  }
  // solo Opus, e senza mandare niente nei silenzi: pochi kilobit al secondo
  const asciutto = sdp => sdp.replace(/useinbandfec=1/g, 'useinbandfec=1;usedtx=1;maxaveragebitrate=24000')
  function prepara(f, tx) {
    const c = RTCRtpReceiver.getCapabilities?.('audio')?.codecs.filter(c => /opus/i.test(c.mimeType)); try { if (c?.length) tx.setCodecPreferences(c) } catch { }
    tx.direction = 'sendrecv'; f.tx = tx.sender; if (mic) f.tx.replaceTrack(mic).catch(() => { })
  }
  async function descrivi(f, come) {  // gli indirizzi viaggiano tutti insieme, in un messaggio solo
    await f.pc.setLocalDescription(await f.pc[come]()); await unaVolta(f.pc, 'icegatheringstatechange', 2500); return asciutto(f.pc.localDescription.sdp)
  }
  async function chiama(id, prove) {
    await ponte(); if (!attiva()) return
    const f = apri(id, prove); prepara(f, f.pc.addTransceiver('audio', { direction: 'sendrecv' }))
    const o = await descrivi(f, 'createOffer'); if (fili.get(id) === f) segnala(id, { o, s: sessione, k: f.k })
  }
  async function segnale(da, d) {
    if (!attiva() || !g(da)) return
    const f = fili.get(da)
    if (d.ciao && noi.id < da) {
      if (f?.pc && !d.forza && (f.altro === d.ciao && f.su || !f.altro && Date.now() - f.nato < 8000)) return  // lo stiamo già chiamando
      return chiama(da, 0).catch(() => riprova(da, 0))
    }
    if (d.o && noi.id > da) {
      await ponte(); const n = apri(da); n.altro = d.s
      try {
        await n.pc.setRemoteDescription({ type: 'offer', sdp: String(d.o) }); prepara(n, n.pc.getTransceivers()[0])
        const r = await descrivi(n, 'createAnswer'); if (fili.get(da) === n) segnala(da, { r, s: sessione, k: d.k })
      } catch { riprova(da, 0) }
    }
    if (d.r && f?.pc && f.k === d.k && f.pc.signalingState === 'have-local-offer') { f.altro = d.s; f.pc.setRemoteDescription({ type: 'answer', sdp: String(d.r) }).catch(() => riprova(da, 0)) }
  }
  const ponte = () => ponti ? null : new Promise(si => { (arrivano ||= []).push(si); if (arrivano.length === 1) invia({ t: 'ponti' }); setTimeout(si, 5000) })

  // ---- il microfono: si accende al primo tocco, e si spegne di notte e da morti: il telefono torna a suonare bene, e nessuno resta con la spia accesa
  async function accendi() {
    if (mic?.readyState === 'live') return
    if (!navigator.mediaDevices?.getUserMedia) { negato = isSecureContext ? 'Qui il microfono non si può usare' : 'Per parlare serve un sito https'; return }
    try {
      const m = (await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } })).getAudioTracks()[0]
      if (!attiva()) return m.stop()
      negato = ''; mic = m; mic.enabled = false; mic.onended = spegni; voce.sessione()
      for (const f of fili.values()) f.tx?.replaceTrack(mic).catch(() => { })
    } catch (e) { negato = e.name === 'NotAllowedError' ? 'Microfono bloccato: permettilo nel browser' : 'Non trovo il microfono' }
  }
  function spegni() {
    smetti(); if (!mic) return
    mic.onended = null; mic.stop(); mic = null; for (const f of fili.values()) f.tx?.replaceTrack(null).catch(() => { }); voce.sessione()
  }
  async function premi() {
    const io = giu = Date.now()
    if (fisso) return smetti()
    if (mic?.readyState !== 'live') { apre = true; mostra(); await accendi(); apre = false; mostra() }
    if (giu === io && mic && S?.parlo) { parlo = true; clearTimeout(premi.coda); mic.enabled = true; navigator.vibrate?.(15); invia({ t: 'parla', su: true }); voce.livello(); mostra(); premi.max = setTimeout(() => smetti(), 120000) }
  }
  function lascia() {
    const tocco = Date.now() - giu < 350; giu = 0
    if (!parlo || fisso) return
    if (tocco) { fisso = true; mostra() } else smetti()  // un tocco breve lo lascia acceso, fino al prossimo
  }
  function smetti(coda = 250) {  // l'ultima sillaba deve arrivare
    giu = 0; if (!parlo) return
    parlo = fisso = false; clearTimeout(premi.max); voce.livello(); mostra()
    premi.coda = setTimeout(() => { if (mic) mic.enabled = false; if (ws?.readyState === 1) ws.send('{"t":"parla","su":false}') }, coda)
  }

  // ---- che cosa si vede
  function segna() { for (const e of document.querySelectorAll('[data-chi]')) e.classList.toggle('parla', voci.includes(e.dataset.chi)) }
  function mostra() {
    if (barra.hidden) return
    const chi = voci.filter(i => i !== noi.id).map(g).filter(Boolean).map(x => x.nome), collegati = [...fili.values()].filter(f => f.su).length, soli = !altri().length
    const stato = parlo ? 'parlo' : chi.length ? 'ascolto' : '', testo = parlo ? fisso ? 'Ti sentono tutti. Tocca per smettere' : 'Ti sentono tutti' : apre ? 'Permetti il microfono' : chi.length ? (chi.length > 1 ? 'Parlano ' : 'Parla ') + elenca(chi.slice(0, 3)) : negato || (!collegati && !soli ? avvisato ? 'Le voci non si collegano' : 'Collego le voci…' : 'Tieni premuto per parlare')
    if (detto === stato + testo) return; detto = stato + testo
    tasto.className = stato; tasto.querySelector('b').textContent = testo; tasto.setAttribute('aria-pressed', parlo)
  }
  tasto.innerHTML = '<svg class="seg" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.500a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0v-5a3 3 0 0 0-3-3zM5.500 11a6.500 6.500 0 0 0 13 0M12 17.500v3"/></svg><b></b>'
  tasto.addEventListener('pointerdown', e => { if (e.button) return; try { tasto.setPointerCapture(e.pointerId) } catch { } premi() })
  for (const e of ['pointerup', 'pointercancel']) tasto.addEventListener(e, lascia)
  tasto.addEventListener('contextmenu', e => e.preventDefault())
  tasto.addEventListener('keydown', e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); premi() } })
  tasto.addEventListener('keyup', e => { if (e.key === ' ' || e.key === 'Enter') lascia() })
  document.addEventListener('visibilitychange', () => { if (document.hidden) smetti(0) })
  addEventListener('pointerup', () => { for (const f of fili.values()) if (f.audio?.paused) f.audio.play().catch(() => { }) }, true)  // alcuni telefoni vogliono un tocco anche per ascoltare

  return {
    get mic() { return !!mic }, get parlo() { return parlo }, segna, segnale, smetti,
    get stato() { return { voci, collegati: [...fili].map(([i, f]) => [i, f.pc?.connectionState || 'aspetta']) } },
    ponti(v) { ponti = v; setTimeout(() => ponti = null, 4 * 3600e3); for (const si of arrivano || []) si(); arrivano = null },
    parlano(chi = voci) { voci = chi; for (const [i, f] of fili) if (f.traccia) f.traccia.enabled = passa(i); segna(); mostra(); voce.livello() },
    // a ogni stato nuovo: con chi collegarsi, e se il tasto serve adesso
    aggiorna() {
      const su = attiva(), vede = su && !!S.parlo
      if (barra.hidden === vede) { barra.hidden = !vede; document.body.classList.toggle('a-voce', vede); detto = '' }
      if (!su) { spegni(); voci = []; for (const i of [...fili.keys()]) taglia(i); return }
      if (!vede) spegni()
      for (const i of [...fili.keys()]) if (!g(i)) taglia(i)
      for (const x of altri()) if (!fili.has(x.id)) cerca(x.id)
      mostra()
    }
  }
})()
