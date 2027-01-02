'use strict'
const $ = s => document.querySelector(s), app = $('#app')
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`)
let ICONE = document.documentElement.dataset.icone || '/static/icone.svg'
const casa = document.documentElement.dataset, IMG = casa.cartella || '/static/img/', EDIZIONE = casa.img || '?0'  // le impronte le scrive il server: cambiano solo quando cambia un file
const nomeDi = c => { const v = c.split('-')[1]; return v[0].toUpperCase() + v.slice(1) }  // il personaggio di una carta: «lupo-aldrico» è Aldrico
const SALVA = 'lupus-in-fabula'
const FIRMA = { edizione: 'Narrator Edition', sito: location.protocol === 'https:' ? location.host : '' }  // in fondo all'immagine della partita: chi la riceve può provare il gioco
// voci, musica e carte possono arrivare da GitHub Pages (vedi DEPOSITO in server.py). Al primo che non arriva, da lì in poi si chiede tutto al nostro server
const LONTANO = casa.deposito || '', lontano = u => !!LONTANO && u.startsWith(LONTANO)
const qui = u => { if (!lontano(u)) return u; const r = u.slice(LONTANO.length); return (r.startsWith('audio/') ? '/' : '/static/') + r }
const dove = u => dove.rotto ? qui(u) : u
const guasto = u => lontano(u) && (dove.rotto = navigator.onLine !== false, true)
const immagine = n => dove(`${IMG}${n}.webp${EDIZIONE}`)
addEventListener('error', e => { const im = e.target; if (im.tagName !== 'IMG') return; if (guasto(im.src)) im.src = qui(im.src); else if (im.parentNode?.className === 'rit') im.remove() }, true)  // senza la foto resta l'iniziale
let RUOLI = {}, EFFETTI = {}, LONTANI = {}, CADUTE = [], MUSICA = {}, REGOLE = {}, PARTENZE = {}, CARTE = []
let S = null, noi = {}, ws = null, attesa = 0, scarto = 0
let pag = { nome: 'casa' }       // schermate prima di entrare in un villaggio
let sel = null, visto = false, tiene = false, chiedi = false, passo = -1, aperti = {}, scheda = 'gente', cresciuti = [], nuovi = []

// ---------- rete ----------
const memoria = {
  leggi() { try { return JSON.parse(localStorage.getItem(SALVA)) } catch { return null } },
  // la partita cifrata: se il server riparte da zero, gliela restituisce il primo telefono che si ricollega
  copia(v) { try { if (v === undefined) return localStorage.getItem(SALVA + '-copia'); v ? localStorage.setItem(SALVA + '-copia', v) : localStorage.removeItem(SALVA + '-copia') } catch { } },
  scrivi(v) { try { v ? localStorage.setItem(SALVA, JSON.stringify(v)) : localStorage.removeItem(SALVA) } catch { } },
  // come mi chiamo e che faccia ho: la volta dopo non si ricomincia da capo
  io(v) { try { if (v) localStorage.setItem(SALVA + '-io', JSON.stringify(this.mio = v)); return this.mio ??= JSON.parse(localStorage.getItem(SALVA + '-io')) || {} } catch { return this.mio || {} } }
}
const invia = m => { if (ws?.readyState === 1) ws.send(JSON.stringify(m)); else cerca_linea() }
const mossa = m => invia({ ...m, passo: S.passo })
let tentativi = 0, intero = {}

// dopo lo schermo bloccato una linea può sembrare viva ed essere morta, soprattutto su iPhone: la si saggia, e se tace si ricomincia
function saggia(quanto = 6000) {
  const w = ws; if (w?.readyState !== 1) return
  try { w.send('{"t":"ping"}') } catch { }
  clearTimeout(saggia.t); saggia.t = setTimeout(() => { if (ws === w) collega() }, quanto)
}
setInterval(saggia, 25000)  // tiene anche sveglio il server online

function collega(primo) {
  clearTimeout(attesa); clearTimeout(saggia.t); clearTimeout(collega.t); Radio.smetti()
  if (ws) { ws.onclose = ws.onmessage = null; ws.close() }
  const w = ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`)
  linea(false)
  collega.t = setTimeout(() => { if (w.readyState === 0) w.close() }, 9000)
  w.onopen = () => w.send(JSON.stringify({ brevi: true, ...primo || { t: 'torna', ...memoria.leggi(), copia: memoria.copia(), muta: voce.muta } }))
  w.onmessage = e => { clearTimeout(saggia.t); ricevi(JSON.parse(e.data)) }
  w.onclose = () => {
    if (ws !== w) return
    linea(false)
    if (memoria.leggi()) attesa = setTimeout(collega, Math.min(8000, 700 * 1.6 ** tentativi++) + Math.random() * 500)
    else if (primo) avvisa('Il villaggio non risponde. Controlla la connessione e riprova.')
  }
}
function linea(su) {  // l'avviso compare solo se l'interruzione si sente davvero
  clearTimeout(linea.t); const r = $('#rete')
  if (su) { clearTimeout(linea.v); linea.v = null; r.replaceChildren(); tentativi = 0; return }
  if (!S) return
  linea.t = setTimeout(cerca_linea, 1500)
  linea.v ??= setTimeout(() => voce.caduta(), 5000)  // da qui in poi anche il server ferma la partita
}
const cerca_linea = () => { const r = $('#rete'); if (!r.firstChild) r.innerHTML = '<div class="targa cerca"><p><b>Connessione in corso...</b></p></div>' }
const risveglio = () => { if (document.hidden) return; tieniSveglio(); if (memoria.leggi() && S) ws?.readyState === 1 ? saggia(2500) : collega() }
document.addEventListener('visibilitychange', risveglio); addEventListener('pageshow', e => { if (e.persisted) risveglio() }); addEventListener('online', risveglio)

function ricevi(m) {
  if (m.t === 'salva') return memoria.copia(m.copia)
  if (m.t === 'segnale') return Radio.segnale(m.da, m.d)
  if (m.t === 'ponti') return Radio.ponti(m.ponti)
  if (m.t === 'parla') return Radio.parlano(m.chi)
  // dopo il primo stato arrivano solo i cambiamenti: si ricompone qui, e da qui in poi è uno stato come gli altri
  if (m.t === 'cambia') { const { via } = m; m = { t: 'stato', s: { ...intero, ...m.s } }; for (const k of via) delete m.s[k] }
  if (m.t === 'stato') intero = m.s
  if (m.t === 'benvenuto') { noi = m; linea(true); memoria.scrivi({ codice: m.codice, token: m.token }); if (sel && S?.azione?.tipo === 'sbrana') mossa({ t: 'indica', id: sel }); history.replaceState(null, '', '/?v=' + m.codice); tieniSveglio(); if (m.foto_persa || scattata) invia({ t: 'foto', foto: memoria.io().foto }); scattata = false }
  if (m.t === 'errore' || m.t === 'avviso') avvisa(m.testo)
  // nessuno gioca da un pezzo: ci si stacca, e lo schermo può spegnersi. Il villaggio resta qui, e si sveglia con un tocco
  if (m.t === 'dorme') { ws.onclose = null; ws.close(); S = null; noi = {}; linea(true); voce.silenzio(); chiudiCarta(); blocco?.release?.().catch(() => { }); passo = -1; pag = { nome: 'bentornato', dorme: true }; return disegna(true) }
  if (m.t === 'errore' && !S && pag.nome === 'foto' && /nome/i.test(m.testo)) { pag.nome = 'chi'; disegna(true) }  // nel frattempo l'ha preso un altro
  if (m.t === 'fuori') { memoria.scrivi(null); memoria.copia(null); S = null; linea(true); ws.onclose = null; ws.close(); history.replaceState(null, '', '/'); pag = { nome: 'casa' }; passo = -1; if (m.testo) avvisa(m.testo); voce.silenzio(); disegna(true) }
  if (m.t === 'stato') {
    const prima = S; S = m.s; scarto = S.adesso - Date.now() / 1000
    const nuova = S.passo !== passo || prima?.fase !== S.fase
    if (S.compiuto && prima?.occhi === 'aperti' && prima.azione && ultima?.turno === S.turno && FATTO[ultima.tipo] && !S.sospesa) { rituale = ultima; clearTimeout(rituale.t); rituale.t = setTimeout(() => { rituale = null; disegna() }, 2000) }
    else if (S.fase !== 'notte' || S.occhi === 'aperti' || S.sospesa) rituale = null
    if (nuova) { sel = S.indico || null; visto = false; tiene = false; chiedi = false; passo = S.passo; if (!$('#carta-aperta .termina')) chiudiCarta(); if (prima) { scrollTo(0, 0); if (S.fase !== 'notte' && (S.fase !== prima.fase || S.difesa?.chi === S.io.id)) navigator.vibrate?.(60) } }
    if ($('#carta-aperta .termina') && !chiudere()) chiudiCarta()  // intanto è finita da sola, o conduce un altro
    if (S.io.carta && S.io.carta !== prima?.io.carta) GL3.prepara(S.io.carta)  // la mia carta è pronta prima che la giri
    if (S.fase === 'ruoli' && nuova) setTimeout(() => S?.io.ruolo && Rito.prepara(S.io.ruolo, S.regole.notte === 'insieme' ? 'luna' : ''), 1200)
    const m_ = memoria.leggi(), conduco = suona() && S.fase !== 'lobby'; if (m_ && !!m_.conduco !== conduco) memoria.scrivi({ ...m_, conduco })
    if (prima?.fase === 'lobby' && S.fase === 'lobby' && S.regole.dove !== prima.regole.dove) avvisa(lontani() ? 'Ora si gioca a distanza. Il narratore parla da ogni telefono.' : 'Di nuovo nella stessa stanza. Suona solo il telefono di chi conduce.', lontani() ? 'microfono' : 'trullo')
    // nella stessa stanza ogni suono esce da un telefono solo, quello di chi conduce: gli altri restano muti, sempre
    if (S.pausa || !suona()) voce.silenzio()
    else if (prima && (S.narr.n > prima.narr.n || prima.pausa || S.fase === 'notte' && prima.host !== S.host && !lontani())) voce.narra(S)
    else voce.sfondo()
    if (S.sospesa && prima && !prima.sospesa) navigator.vibrate?.([200, 120, 200])  // chi ha gli occhi chiusi non vede che tutto si è fermato
    voce.muta = false; if (suona() && !scorta.size) for (const u of CADUTE) { const p = carica(u); p.then(() => scorta.set(u, p), () => { }) }
    const ora = conteggio(S), poco = conteggio(prima)
    cresciuti = nuova ? [] : Object.keys(ora).filter(i => ora[i] > (poco[i] || 0)); nuovi = nuova ? [] : Object.keys(S.voti || {}).filter(i => !prima?.voti?.[i])
    if (S.fase === 'voto' && S.azione && !prima?.azione) sel = null  // finora stava solo guardando i voti degli altri
    if (S.ultimi?.ora && S.azione && !prima?.ultimi?.ora) navigator.vibrate?.([80, 80, 80])  // hanno votato tutti: adesso tocca a chi è morto per ultimo
    if (cresciuti.length && S.fase === 'voto' && !voce.parla) voce.effetto('tocco', voce.b)
    disegna(nuova)
  }
}
// una riga in alto: la prima frase dice che cosa è successo, il resto che cosa fare
function targa(t, segno, c = '') {
  const k = t.search(/[.!?…] /), a = k < 0 ? t : t.slice(0, k + 1), b = k < 0 ? '' : t.slice(k + 2)
  return `<div class="targa ${c}">${seg(segno)}<p><b>${esc(b ? a : a.replace(/\.$/, ''))}</b>${b ? ' ' + esc(b) : ''}</p></div>`
}
function avvisa(t, segno = /villaggio/i.test(t) ? 'trullo' : 'attento') {
  clearTimeout(avvisa.t); const d = $('#avviso'); d.innerHTML = targa(t, segno)
  avvisa.t = setTimeout(() => { d.firstChild.classList.add('esce'); avvisa.t = setTimeout(() => d.replaceChildren(), 300) }, 1500 + t.length * 32)
}

// lo schermo resta acceso: se si spegnesse, il telefono uscirebbe dalla partita
let blocco = null
async function tieniSveglio() { try { if ((S || noi.codice) && !document.hidden && (!blocco || blocco.released)) blocco = await navigator.wakeLock?.request('screen') } catch { } }

// ---------- voce, effetti e musica: solo sul telefono di chi conduce ----------
// come un sacchetto di biglie: ogni variante si risente solo dopo tutte le altre, e mai due volte di fila
const sacchi = {}, ultime = {}
function pesca(chiave, lista) {
  let s = sacchi[chiave]
  if (!s?.length) { s = sacchi[chiave] = lista.map(x => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map(x => x[1]); if (s.length > 1 && s.at(-1) === ultime[chiave]) s.unshift(s.pop()) }
  return ultime[chiave] = s.pop()
}
// che suono precede ogni frase (più nomi = se ne pesca uno) e quanti secondi resta da solo prima della voce
const SUONI = [
  [/^(prima_notte|notte|notte_tutti)-/, ['ululato', 'ululato', 'ululato', 'tuono', 'vento', 'civetta'], 3], [/^alba_nessuno-/, ['campana', 'uccelli', 'festa'], 1.6], [/^alba_/, ['lutto', 'lutto', 'corvo'], 2],
  [/^eliminato-/, ['rogo'], 1.3], [/^(voto|ballottaggio|dopo_difesa|rivoto)-/, ['tamburi'], 1.6], [/^ultimo_voto-/, ['campana'], 1.4], [/^minuto-/, ['battito', 'orologio'], 1.3], [/^(pari|ancora_pari|verso_ballottaggio)-/, ['colpo'], 1], [/^difesa/, ['rintocco'], 1.2],
  [/^apre_massone-/, ['scalpello'], 1.2], [/^apre_gufo-/, ['ali', 'civetta'], 1.4], [/^apre_(lupo|branco)/, ['ringhio'], 1.6], [/^apre_cavaliere-/, ['passi', 'chiavi'], 1.5], [/^apre_veggente-/, ['sfera'], 1.4], [/^apre_medium-/, ['vento', 'porta'], 1.5], [/^apre_strega-/, ['calderone'], 1.5], [/^apre_cacciatore-/, ['balestra'], 1.2],
  [/^vince_buoni-/, ['festa'], 2], [/^vince_lupi-/, ['ululato'], 3], [/^vince_pazzo-/, ['sonagli'], 1.6], [/^vince_criceto-/, ['ruota'], 1.8], [/^(vince_nessuno|interrotta)-/, ['vento'], 2.2]
]
// rumori lontani che capitano ogni tanto, a caso: non dicono nulla di ciò che accade
const INTORNO = { notte: { da: 9, a: 22, che: ['civetta', 'vento', 'ramo', 'porta', 'passi', 'lontano', 'tuono'] }, giorno: { da: 28, a: 60, che: ['corvo', 'uccelli', 'martello', 'rintocco'] } }
const SCENA = { lobby: 'attesa', spiega: 'attesa', ruoli: 'attesa', notte: 'notte', visioni: 'notte', alba: 'giorno', giorno: 'giorno', voto: 'voto', esito: 'voto', difesa: 'voto', fine: 'finale' }
const MUTO = 'data:audio/wav;base64,' + btoa('RIFF\x44\x03\0\0WAVEfmt \x10\0\0\0\x01\0\x01\0\x40\x1f\0\0\x40\x1f\0\0\x01\0\x08\0data\x20\x03\0\0' + '\x80'.repeat(800))  // un decimo di secondo di silenzio
// voce ed effetti passano dal mixer del browser: su iPhone due file audio normali possono zittirsi a vicenda.
// La musica resta un file: è lunga, e così suona mentre si scarica
const mixer = new AudioContext(), suoni = new Map(), scorta = new Map()  // scorta: ciò che deve suonare anche senza rete
const prendi = async u => { const r = await fetch(u, lontano(u) ? { signal: AbortSignal.timeout(9000) } : {}); if (!r.ok) throw Error(u); return r.arrayBuffer() }
function carica(url) {
  let p = scorta.get(url); if (p) return p
  p = suoni.get(url)
  if (!p) { p = prendi(dove(url)).catch(e => { if (dove.rotto || !guasto(url)) throw e; return prendi(qui(url)) }).then(b => mixer.decodeAudioData(b)); p.catch(() => suoni.delete(url)) }
  suoni.delete(url); suoni.set(url, p); if (suoni.size > 24) suoni.delete(suoni.keys().next().value)
  return p
}
class Canale {
  turno = 0
  async via(url, poi) {  // poi(true) se il suono non si può avere
    this.ferma(); const io = this.turno; let b
    try { b = await carica(url) } catch { if (io === this.turno) poi?.(true); return }
    if (io !== this.turno) return
    const n = this.nodo = mixer.createBufferSource(); n.buffer = b; n.connect(mixer.destination)
    const fine = () => { if (io !== this.turno) return; this.ferma(); poi?.() }
    n.onended = fine; this.t = setTimeout(fine, b.duration * 1000 + 1200)  // se il telefono sospende il mixer, il racconto va avanti lo stesso
    n.start()
  }
  ferma() { this.turno++; clearTimeout(this.t); if (this.nodo) { this.nodo.onended = null; this.nodo.stop(); this.nodo = null } }
}
const voce = {
  a: new Canale(), e: new Canale(), b: new Canale(), m: new Audio(), pronta: false, parla: false, scena: null, punto: {},
  pref: { voce: null, effetti: null, musica: null, vol: .85, ...(() => { try { return JSON.parse(localStorage.getItem(SALVA + '-audio')) } catch { } })() },
  si(cosa) { return !!S && suona() && (this.pref[cosa] ?? true) },
  get attiva() { return ['voce', 'effetti', 'musica'].some(c => this.si(c)) },
  salva() { try { localStorage.setItem(SALVA + '-audio', JSON.stringify(this.pref)) } catch { } },
  // i telefoni permettono l'audio solo dopo un tocco. iPhone lo vuole quando il dito si alza: si riprova finché riesce
  sblocca() {
    this.sessione()
    if (mixer.state !== 'running') mixer.resume().catch(() => { })  // anche dopo una telefonata o lo schermo bloccato
    if (this.pronta) { if (this.scena && this.m.paused) this.livello(); return }
    this.m.onerror = () => { const u = this.m.src; if (guasto(u)) { this.m.src = qui(u); this.m.play().catch(() => { }) } }
    this.m.src = MUTO
    this.m.play().then(() => {
      if (this.pronta) return; this.pronta = true
      if (S) { this.scena = null; this.sfondo() }
    }).catch(() => { })
  },
  // i telefoni degli altri non zittiscono la musica che stanno già ascoltando; quello di chi conduce si sente anche con la levetta del silenzioso
  sessione() { const t = Radio.mic ? 'play-and-record' : this.attiva ? 'playback' : 'ambient'; try { if (navigator.audioSession.type !== t) navigator.audioSession.type = t } catch { } },
  // chi conduce ha perso la linea: è il suo telefono a dirlo, con due frasi tenute da parte. Al ritorno il server riprende da dove si era
  caduta() {
    if (!S || !capo() || ['lobby', 'fine'].includes(S.fase) || S.pausa) return
    const parla = this.si('voce') && CADUTE.length; this.silenzio()
    if (S.fase !== 'notte' || S.regole.notte !== 'occhi') return
    if (parla) { this.muta = true; this.a.via(pesca('caduta', CADUTE)) }
    S = { ...S, sospesa: true, pausa: Date.now() / 1000 + scarto, giocatori: S.giocatori.map(x => x.id === S.io.id ? { ...x, online: false } : x) }; disegna(true)
  },
  zitta() { this.a.ferma(); window.speechSynthesis?.cancel(); clearTimeout(this.t); this.parla = false },
  silenzio() { this.zitta(); this.e.ferma(); this.b.ferma(); this.m.pause(); clearTimeout(this.giro); this.scena = null },
  // i volumi giusti sono già dentro i file (strumenti/livella.py): su iPhone un sito non può cambiarli
  effetto(n, dove = this.e, elenco = EFFETTI) { if (!elenco[n] || !this.si('effetti')) return false; dove.via(pesca((elenco === LONTANI ? 'lontano ' : 'suono ') + n, elenco[n])); return true },
  intorno() {
    clearTimeout(this.giro); const q = S && !S.pausa && INTORNO[S.fase]; if (!q) return
    this.giro = setTimeout(() => { if (!this.parla && !this.e.nodo) this.effetto(pesca('intorno ' + S?.fase, q.che), this.b, LONTANI); this.intorno() }, (q.da + Math.random() * (q.a - q.da)) * 1000)
  },
  sfondo() {  // colonna sonora della scena; di notte, se non c'è musica, si sentono i grilli
    const scena = S && SCENA[S.fase], brani = this.si('musica') && MUSICA[scena] || []
    const grilli = !brani.length && scena === 'notte' && this.si('effetti') && EFFETTI.grilli
    const chiave = !scena || S.pausa ? '' : brani.length ? scena : grilli ? 'grilli' : ''
    this.sessione()
    if (chiave !== this.scena) {
      if (this.brano) this.punto[this.brano] = this.m.currentTime
      this.scena = chiave; this.brano = null
      if (!chiave) this.m.pause()
      else if (grilli) { this.m.src = dove(pesca('grilli', grilli)); this.m.loop = true }
      else this.suona(brani, scena)
      this.intorno()
    }
    if (chiave) this.livello()
  },
  suona(brani, scena) {  // ogni brano riprende da dove era rimasto: le notti non cominciano tutte con le stesse note
    const src = this.brano = pesca('brano ' + scena, brani), da = this.punto[src] || 0, m = this.m
    m.src = dove(src); m.loop = false
    m.onloadedmetadata = () => { if (this.brano === src && da > 3 && da < m.duration - 25) m.currentTime = da }
    m.onended = () => { if (this.brano !== src) return; this.punto[src] = 0; this.suona(brani, scena); m.play().catch(() => { }) }
  },
  livello() {  // dove si può, la musica si abbassa ancora quando parla il narratore; altrove resta sotto la voce da sola
    if (!this.scena) return
    clearInterval(this.f)
    const zitti = lontani() && Radio.stato.voci.length  // qualcuno ha la parola
    if (this.regolabile === false) { if (Radio.parlo) this.m.pause(); else if (this.m.paused) this.m.play().catch(() => { }); return }
    const meta = this.pref.vol * (zitti || Radio.parlo ? .3 : this.parla ? .6 : S?.fase === 'difesa' ? .4 : 1)
    if (this.m.paused) { this.m.volume = 0; this.m.play().catch(() => { }) }
    this.f = setInterval(() => { const d = meta - this.m.volume; if (Math.abs(d) < .02) { this.m.volume = meta; clearInterval(this.f) } else this.m.volume = Math.max(0, Math.min(1, this.m.volume + d * .2)) }, 60)
  },
  narra(s) {
    this.zitta(); this.sfondo()
    const [, quali, prima] = s.narr.voci.map(v => SUONI.find(x => x[0].test(v.file.replace(/^rapida_/, '')))).find(Boolean) || [], passo = s.regole.narratore === 'veloce' ? 500 : 1000
    const suona = quali && this.effetto(pesca('scelta ' + quali, quali))
    if (!this.si('voce')) return
    const registrate = s.narr.voci.filter(v => v.clip), n = s.narr.n
    // una frase non ancora registrata si legge soltanto, senza mescolare voci diverse
    const coda = registrate.length ? registrate : [{ testo: s.narr.voci.map(v => v.testo).join(' ') }]
    registrate.forEach(v => carica(v.clip).catch(() => { }))  // pronte prima che servano: nessun vuoto fra una e l'altra
    const finito = () => { this.parla = false; this.livello() }
    const avanti = () => {
      const v = coda.shift(); if (!v || S?.narr.n !== n) return finito()
      this.parla = true; this.livello()
      if (!v.clip) return this.leggi(v.testo, finito)
      this.a.via(v.clip, manca => { if (manca) this.leggi(v.testo, finito); else this.t = setTimeout(avanti, 350) })
    }
    this.t = setTimeout(avanti, suona ? prima * passo : 200)
  },
  leggi(t, poi) {  // finché non ci sono le registrazioni di ElevenLabs parla la voce del telefono
    if (!window.speechSynthesis) return poi()
    const u = new SpeechSynthesisUtterance(t.replace(/\.\.\./g, ', ')); u.lang = 'it-IT'; u.rate = .88; u.pitch = .7
    const v = speechSynthesis.getVoices().filter(v => v.lang.startsWith('it')); u.voice = v.find(v => /luca|diego|cosimo|giuseppe|male/i.test(v.name)) || v[0] || null
    u.onend = u.onerror = poi; speechSynthesis.speak(u)
  }
}
for (const e of ['pointerup', 'touchend', 'click', 'keydown']) addEventListener(e, () => { voce.sblocca(); tieniSveglio() }, { capture: true, passive: true })
{ const x = new Audio(); x.volume = .5; setTimeout(() => { voce.regolabile = x.volume === .5 }, 120) }  // alcuni iPhone fingono di accettarlo e subito dopo lo rimettono a 1

// ---------- pezzi ----------
const g = id => S.giocatori.find(x => x.id === id)
const capo = () => S.host === S.io.id
const lontani = () => S?.regole.dove === 'distanza', suona = () => capo() || lontani()  // a distanza ogni telefono racconta per sé
const nomi = ids => ids.map(i => esc(g(i).nome)).join(', ')
const pari = n => n === 1 ? '1 voto' : n + ' voti'
const SEGNI = {
  trullo: '<path d="M12 6L4.500 14.500h15zM12 6V4.200M6.500 14.500V20.500h11v-6M10 20.500v-2.300a2 2 0 0 1 4 0v2.300"/><circle cx="12" cy="3" r="1.100"/>', attento: '<path d="M12 4.500v10M12 19.200v.3"/>',
  microfono: '<path d="M12 3.500a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0v-5a3 3 0 0 0-3-3zM5.500 11a6.500 6.500 0 0 0 13 0M12 17.500v3"/>',
  luna: '<path d="M20 14.6A8.6 8.6 0 1 1 9.4 4a7 7 0 0 0 10.6 10.6z"/>', sole: '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M18.5 5.5l-1.7 1.7M7.2 16.8l-1.7 1.7"/>',
  alba: '<path d="M3 18h18M7 18a5 5 0 0 1 10 0M12 5v4M4.8 10.2l1.9 1.9M19.2 10.2l-1.9 1.9"/>', fuoco: '<path d="M12 21c-4 0-6.6-2.7-6.6-6.2 0-3.2 2.2-4.8 3.2-7.4.4 1.4 1.1 2.2 2 2.7C10.4 7 11.6 4.6 14 3c-.2 3 4.6 6 4.6 11.3 0 4-2.7 6.7-6.6 6.7z"/>',
  true: '<path d="M4 9v6h4l5 4V5L8 9zM16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/>', false: '<path d="M4 9v6h4l5 4V5L8 9zM17 9.5l5 5M22 9.5l-5 5"/>',
  uscita: '<path d="M10 4H6.6A1.6 1.6 0 0 0 5 5.6v12.8A1.6 1.6 0 0 0 6.6 20H10M14.5 8l4 4-4 4M18.5 12H9.800"/>',
  indietro: '<path d="M15 5l-7 7 7 7"/>', invita: '<path d="M12 15V4M8 7.5L12 3.5l4 4M6 11H5v9h14v-9h-1"/>', spunta: '<path d="M5 12.5l4.5 4.5L19 7.5"/>', chiudi: '<path d="M6 6l12 12M18 6L6 18"/>',
  occhio: '<path d="M2.5 9.5c3.5 5.3 15.5 5.3 19 0M5.6 12.8l-2 2.7M9.7 14.3l-.9 3.2M14.3 14.3l.9 3.2M18.4 12.8l2 2.7"/>',
  pausa: '<path d="M9 5v14M15 5v14"/>', via: '<path d="M8 5l11 7-11 7z"/>', corona: '<path d="M4.5 18.5h15M4.5 15.5L3 7.5l5 3.5 4-6 4 6 5-3.5-1.5 8z"/>', giu: '<path d="M6 9.5l6 6 6-6"/>',
  macchina: '<path d="M3.500 8.500h4L9 6h6l1.500 2.500h4v10.500h-17z"/><circle cx="12" cy="13.300" r="3.400"/>',
  spirito: '<path d="M6.200 20.500V10.800a5.800 5.800 0 0 1 11.600 0v9.700l-2.900-2.300-2.900 2.300-2.900-2.300z"/><path d="M9.900 10.600v1.300M14.100 10.600v1.300"/>',
  lapide: '<path d="M6.5 20V10.5a5.5 5.5 0 0 1 11 0V20M4 20h16M12 9.5v6M9.8 11.7h4.4"/>'
}
const seg = n => `<svg class="seg" viewBox="0 0 24 24" aria-hidden="true">${SEGNI[n]}</svg>`
const ico = r => `<svg class="ico" viewBox="0 0 100 100" aria-hidden="true"><use href="${ICONE}#${r}"/></svg>`
const parte = r => ({ lupi: 'lupi', buoni: 'buoni' })[RUOLI[r].squadra] || 'solo'
const sigillo = (r, c = '') => `<span class="sig ${parte(r)} ${c}" role="img" aria-label="${RUOLI[r].nome}">${ico(r)}</span>`
// ognuno ha la sua foto, o la faccia che gli ha dato il caso. Finché la foto non arriva si vede l'iniziale su un vetro colorato
const TINTE = ['#a8323c', '#1f7f7c', '#7a45a8', '#c25a26', '#2d63ba', '#3b8db0', '#3f7f42', '#ad7f1f', '#7c882a', '#b23a86', '#8d5b3b', '#5d6f84', '#cf7489', '#4a40a6', '#4aa583', '#6d2b48', '#b99a63', '#27495f']
const ritratto = dentro => `<span class="rit">${dentro}</span>`
const faccia = x => x.foto ? `/foto/${S.codice}/${x.foto}.jpg` : x.volto ? immagine('ritratto-' + x.volto) : ''
const rit = (x, dentro = '') => ritratto((x.volto ? '' : `<i style="--t:${TINTE[x.tinta]}"><b>${esc([...x.nome][0].toUpperCase())}</b></i>`) + (faccia(x) ? `<img src="${faccia(x)}" alt="" decoding="sync">` : '') + dentro)
const sagoma = `<i style="--t:#2b4468"><svg viewBox="0 0 80 100" aria-hidden="true"><circle cx="40" cy="41" r="16"/><path d="M8 101c0-24 14-34 32-34s32 10 32 34z"/></svg></i><span class="corona">${seg('macchina')}</span>`
const conteggio = s => s?.conta || {}  // i voti in piazza
const voti = (id, n) => n ? palline(id) + `<span class="piu ${cresciuti.includes(id) ? 'su' : ''}" aria-label="${pari(n)}">${n}</span>` : ''
// chi l'ha votato: una pallina a testa con la faccia o l'iniziale, appesa lungo la cornice. Si parte dall'alto e si scende dai due lati; se sono tanti si stringono
const palline = id => {
  const v = Object.entries(S.voti || {}).filter(([, b]) => b === id).map(([a]) => a), n = v.length; if (!n) return ''
  const passo = Math.min(.4, 2.1 / n), via = n > 4 ? .1 : 0  // quanto si avanza, in larghezze del ritratto
  return `<span class="palline" aria-hidden="true">${v.map((a, i) => { const [x, y] = cornice((i - (n - 1) / 2) * passo - via); return `<span class="${nuovi.includes(a) ? 'su' : ''}" style="left:${x}%;top:${y}%">${rit(g(a))}</span>` }).join('')}</span>`
}
// un punto sulla cornice ad arco, a tanta strada dalla cima: mezza ellisse e poi giù dritto
const cornice = s => { const giro = .72, t = Math.min(1, Math.abs(s) / giro) * Math.PI / 2, x = Math.sin(t) * 50, y = 40 - Math.cos(t) * 40 + Math.max(0, Math.abs(s) - giro) * 88; return [50 + Math.sign(s) * x, y].map(q => +q.toFixed(1)) }
const persona = (x, o = {}) => `<${o.a ? 'button' : 'div'} class="p ${o.c || ''}" ${o.stile ? `style="${o.stile}"` : ''} ${o.a ? `data-a="${o.a}" data-id="${x.id}"` : ''} ${o.a === 'sel' ? `aria-pressed="${sel === x.id}"` : ''} ${o.fermo ? 'disabled' : ''} ${lontani() ? `data-chi="${x.id}"` : ''}>${rit(x, o.d)}<span class="nome">${o.tu && x.id === S.io.id ? 'Tu' : esc(x.nome)}</span></${o.a ? 'button' : 'div'}>`
const mini = (c, dentro = '') => `<span class="mini"><img src="${immagine('mini-' + c)}" alt="" loading="lazy">${dentro}</span>`
const compagni = () => S.io.compagni?.length ? `<div class="compagni">${S.io.compagni.map(c => persona(g(c.id), { d: sigillo(c.ruolo) })).join('')}</div>` : ''
const suono = () => suona() ? `<button class="tondo" data-a="suono" aria-label="Voce, suoni e musica">${seg(!!voce.attiva)}</button>` : ''
const fregio = segno => `<span class="fregio" aria-hidden="true"><svg viewBox="0 0 92 14"><use href="#ramo"/></svg>${segno ? seg(segno) : '<i></i>'}<svg viewBox="0 0 92 14"><use href="#ramo"/></svg></span>`
const chiudere = () => capo() && !['lobby', 'fine'].includes(S.fase)
const barra = (segno, t, s = '') => `<header class="barra insegna">${chiudere() ? `<button class="tondo esce" data-a="termina" aria-label="Termina la partita">${seg('uscita')}</button>` : ''}<div><small>${s || '&nbsp;'}</small><b>${esc(t)}</b>${fregio(segno)}</div>${suono()}</header>`
// i giorni e le notti si contano come i capitoli di un racconto
const ORDINI = ['prim', 'second', 'terz', 'quart', 'quint', 'sest', 'settim', 'ottav', 'non', 'decim', 'undicesim', 'dodicesim', 'tredicesim', 'quattordicesim', 'quindicesim']
const capitolo = cosa => { const o = ORDINI[S.turno - 1]; return o ? o[0].toUpperCase() + o.slice(1) + (cosa === 'notte' ? 'a ' : 'o ') + cosa : `${cosa === 'notte' ? 'Notte' : 'Giorno'} ${S.turno}` }
// il grande annuncio: lettere che si accendono una a una, con il colore di ciò che è successo
const unaDi = lista => lista[(S.passo * 7 + S.turno * 3) % lista.length]
const scritta = t => { const l = [...t]; return `<h1 class="scritta" style="--l:${Math.max(7, l.length)}" aria-label="${esc(t)}">${l.map((c, i) => `<span aria-hidden="true" style="--k:${i}">${c === ' ' ? '&nbsp;' : esc(c)}</span>`).join('')}</h1>` }
const annuncio = (tono, sopra, grande, sotto, segno, dentro = '') => `<div class="annuncio ${tono}">${dentro}<p class="occhiello">${sopra}</p>${scritta(grande)}${sotto ? `<p class="coda">${sotto}</p>` : ''}${fregio(segno)}</div>`
const barraPrima = (t, dove = 'casa') => `<header class="barra"><button class="tondo" data-a="${dove}" aria-label="Indietro">${seg('indietro')}</button><b>${t}</b></header>`
const bott = (t, a, o = {}) => `<button class="bott ${o.c || ''}" data-a="${a}" ${o.id != null ? `data-id="${esc(o.id)}"` : ''} ${o.fermo ? 'disabled' : ''}>${t}</button>`
const link = (t, a) => `<button class="link" data-a="${a}">${t}</button>`
// in basso c'è sempre la propria carta, da sollevare tenendo premuto, e una sola azione principale
const mia = () => S.io.ruolo ? `<button class="mia" data-tieni="carta" aria-label="Tieni premuto per vedere la tua carta">${mini('retro')}</button>` : ''
const dock = (azione, sotto = '', carta = true) => `<div class="dock"><div class="riga">${carta ? mia() : ''}<div class="fare">${azione}</div></div>${sotto}</div>`
const oltretomba = () => {
  if (S.io.vivo || S.fase === 'fine') return ''
  const r = S.regole, che = r.morti === 'guardano' ? 'Guarda pure, ma non parlare con i vivi' : S.fase === 'difesa' || S.esito?.prossimi ? 'Al ballottaggio votano solo i vivi' : ['alba', 'giorno'].includes(S.fase) ? S.ultimo ? 'Oggi voti dopo tutti gli altri' : 'Oggi voti anche tu' : 'Di giorno voti ancora'
  return `<div class="oltre">${seg('spirito')}<p><b>Sei nell’oltretomba</b>${che}${lontani() ? '<br>Senti tutti, ma nessuno sente te' : ''}</p></div>`
}
const conduce = etichetta => capo() ? bott(etichetta, 'avanti') : g(S.host)?.online ? `<p class="nota">Va avanti ${esc(g(S.host).nome)}, che conduce.</p>` : bott(`Conduci tu: ${esc(g(S.host)?.nome || 'chi conduceva')} è fuori`, 'comando', { c: 'pietra' })
const aspetta = () => {
  if (!g(S.host)?.online && !capo()) return conduce('')
  if (!capo()) return ''
  return chiedi ? `<div class="chiedi"><p>Chi manca salterà il turno.</p><div class="due">${bott('Aspetta', 'annulla', { c: 'pietra' })}${bott('Procedi', 'forza')}</div></div>` : link('Procedi senza chi manca', 'chiedi')
}
const lumini = () => `<div class="lumini" role="img" aria-label="${S.pronti} di ${S.totale} pronti">${Array.from({ length: S.totale }, (_, i) => `<i class="${i < S.pronti ? 'si' : ''}"></i>`).join('')}</div>`

// ogni schermata dice che ora è nel villaggio e a che altezza sta l'orizzonte
let vista = {}
const alto = () => document.documentElement.clientHeight - (document.body.classList.contains('a-voce') ? 73 : 0)  // in fondo c'è il tasto per parlare
const quota = () => `style="--orizzonte:${vista.orizzonte}px"`
const cielo = (ora, quota, min, max, astro) => { vista = { ora, orizzonte: Math.round(Math.max(min, Math.min(max, alto() * quota))), astro }; return vista.orizzonte }

// la piazza: tutti in cerchio come al tavolo, chi guarda sta in basso
// il conto dei posti è lungo e torna sempre uguale: si fa una volta per misura di schermo
function piazza(centro, pezzo, riserva = S.fase === 'voto' ? 154 : S.io.vivo ? 124 : 196) {
  const L = Math.min(document.documentElement.clientWidth, 480) - 20, tutti = S.giocatori, n = tutti.length, da = Math.max(0, tutti.findIndex(x => x.id === S.io.id))
  let A = Math.max(L * .98, Math.min(L * 1.42, alto() - vista.orizzonte - riserva))
  const chiave = `${n} ${L} ${A}`, gia = piazza.misure.get(chiave); let s = gia?.s || 88, c = gia?.c
  // riquadro di ogni persona: ritratto più nome. Cerco la misura più grande in cui nessuno copre un altro né il centro
  const q = n > 13 || A / L < 1.1 ? 1 : 1.25, nome = 21, centro_ = Math.min(186, L * .5, A * .42)
  for (; !gia; s -= 2) {
    const w = s + 8, h = s * q + nome, a = (L - w) / 2, b = (A - h) / 2, giro = []; let tot = 0
    for (let i = 0; i <= 720; i++) { const t = Math.PI / 2 + i * Math.PI / 360, x = Math.cos(t) * a, y = Math.sin(t) * b, p = giro[i - 1]; if (p) tot += Math.max(Math.abs(x - p.x) / w, Math.abs(y - p.y) / h); giro.push({ x, y, d: tot }) }
    c = tutti.map((_, k) => giro.find(p => p.d >= tot * k / n) || giro[0])
    const libero = c.every((p, k) => { const o = c[(k + 1) % n]; return Math.abs(p.x - o.x) >= w - .5 || Math.abs(p.y - o.y) >= h - .5 }) && c.every(p => Math.hypot(Math.max(0, Math.abs(p.x) - s / 2), Math.max(0, Math.abs(p.y) - h / 2)) >= centro_ / 2 + 4)
    if (libero) break
    if (s <= 42) { if (A > L * 1.9) break; A += 24; s = 60 }  // non ci si sta: il cerchio si allunga e la pagina scorre
  }
  if (gia) A = gia.A; else piazza.misure.set(chiave, { s, c, A })
  const posti = c.map((p, k) => pezzo(tutti[(da + k) % n], `left:${(L / 2 + p.x).toFixed(1)}px;top:${(A / 2 + p.y).toFixed(1)}px;--i:${k}`)).join('')
  return `<div class="piazza" style="width:${L}px;height:${Math.round(A)}px;--s:${s}px;--q:${q}"><div class="centro" style="width:${Math.round(Math.max(centro_, L - 2 * s - 26))}px;--c:${Math.round(centro_)}px">${centro}</div>${posti}</div>`
}
piazza.misure = new Map()

// ---------- schermate ----------
const prima = {
  bentornato() {
    cielo('notte', .5, 300, 460, { x: 50, y: .25, w: 120 })
    return `<div class="aria" ${quota()}></div><div class="terra attesa"><h1>${pag.sveglia ? 'Si sta svegliando' : pag.dorme ? 'Il villaggio dorme' : 'Il villaggio ti aspetta'}</h1><p class="nota">${pag.sveglia ? 'Può volerci un minuto. Resta qui: si apre da solo.' : pag.dorme ? 'Era tutto fermo da un po’. È rimasto come l’avevate lasciato.' : 'La partita è salva. Tocca per riprenderla e riaccendere la voce.'}</p></div><div class="dock">${bott(pag.dorme ? 'Sveglia il villaggio' : 'Riprendi la partita', 'riparti', { fermo: pag.sveglia })}</div>`
  },
  casa() {
    cielo('notte', .6, 330, 560, { x: 50, y: .25, w: Math.round(Math.max(110, Math.min(180, alto() * .21))) })
    return `<div class="aria" ${quota()}><h1 class="titolo">Lupus<small>in Fabula</small><em>Narrator Edition</em></h1></div><div class="dock casa">${bott('Crea un villaggio', 'vai-crea')}${bott('Entra con un codice', 'vai-codice', { c: 'pietra' })}<div class="due">${link('Guarda le carte', 'vai-carte')}${link('Privacy e crediti', 'info')}</div></div>`
  },
  carte() {
    cielo('notte', .8, 300, 900, { x: 82, y: .12, w: 64 })
    const c = CARTE[pag.i || 0]
    return `${barraPrima(c.nome)}<div class="mostra"><div class="palco">${carta3d(c.file)}</div></div>
    <div class="striscia">${CARTE.map((x, i) => `<button data-a="carta" data-id="${i}" aria-label="${x.nome}" aria-pressed="${i === (pag.scelta || 0)}">${mini(x.file)}</button>`).join('')}</div>`
  },
  codice() {
    cielo('notte', .32, 190, 280)
    return `${barraPrima('')}<div class="aria" ${quota()}></div><div class="terra"><h1>Quale villaggio?</h1><p class="nota">Scrivi le quattro lettere che vedi sul telefono di chi ti ha invitato.</p>
    <input class="campo codice" id="codice" aria-label="Codice del villaggio" maxlength="4" autocomplete="off" autocapitalize="characters" spellcheck="false" value="${esc(pag.codice || '')}"></div><div class="dock">${bott('Continua', 'cerca')}</div>`
  },
  chi() {
    cielo('crepuscolo', pag.assenti ? .2 : .32, pag.assenti ? 130 : 190, pag.assenti ? 170 : 280)
    if (pag.assenti) return `${barraPrima('Villaggio ' + pag.codice)}<div class="aria" ${quota()}></div><div class="terra"><h1>La partita è già iniziata</h1><p class="nota">Se giocavi e hai perso la connessione, riprendi il tuo posto.</p>
      <div class="pila">${pag.assenti.length ? pag.assenti.map(n => bott('Sono ' + esc(n), 'riprendi', { id: n, c: 'pietra' })).join('') : '<p class="nota">Al momento nessun posto è libero.</p>'}</div></div>`
    return `${barraPrima(pag.codice ? 'Villaggio ' + pag.codice : 'Nuovo villaggio')}<div class="aria" ${quota()}></div><div class="terra"><h1>Chi sei?</h1><p class="nota">Scrivi il nome con cui ti chiamano gli altri.</p>
    <input class="campo" id="nome" aria-label="Il tuo nome" maxlength="14" autocomplete="off" autocapitalize="words" spellcheck="false" enterkeyhint="next" value="${esc(pag.nomeScritto || '')}"></div>
    <div class="dock">${bott('Continua', 'vai-foto')}</div>`
  },
  // la foto la fa la fotocamera del telefono: il sito non chiede nessun permesso
  foto() {
    cielo('crepuscolo', .12, 86, 130)
    return `${barraPrima(pag.codice ? 'Villaggio ' + pag.codice : 'Nuovo villaggio', 'vai-chi')}<div class="aria" ${quota()}></div><div class="terra posa"><h1>${pag.foto ? 'Eccoti, ' + esc(pag.nomeScritto) : 'Mostra la tua faccia'}</h1>
    <p class="nota">La vede soltanto chi è nel villaggio, e sparisce quando chiude.${pag.foto ? '' : ' Se salti, la faccia te la dà il caso.'}</p>
    <button class="specchio" data-a="scatta" aria-label="${pag.foto ? 'Rifai la foto' : 'Scatta una foto'}">${ritratto(pag.foto ? `<img src="${pag.foto}" alt="">` : sagoma)}</button></div>
    <div class="dock">${pag.foto ? bott(pag.codice ? 'Entra nel villaggio' : 'Crea il villaggio', 'entra') + `<div class="due">${link('Rifai la foto', 'scatta')}${link('Togli la foto', 'togli')}</div>` : bott(seg('macchina') + 'Scatta una foto', 'scatta') + link('Salta', 'entra')}</div>`
  }
}

const orario = s => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
const quanti = r => r === 'contadino' ? S.contadini : S.comp[r]
const cartaDi = r => CARTE.find(c => c.ruolo === r)?.file || 'retro'
const GRUPPI = { 'Dove siete': ['dove'], 'Il narratore': ['narratore', 'spiega'], 'La notte': ['notte', 'tempo_ruolo', 'prima_notte'], 'Il voto': ['voto_diretto', 'voti', 'ballottaggio', 'difesa', 'candidati', 'pari_finale'], 'I morti': ['morti', 'ultimo'], 'I ruoli': ['gufo', 'indemoniato', 'strega', 'protegge_se', 'protegge_colpo', 'criceto_lupi', 'criceto_veggente'] }
// tre modi di cominciare senza toccare mazzo e regole; chi non conduce vede solo quale è stato scelto
const SIMBOLO = { prima: 'contadino', classica: 'lupo', esperti: 'medium' }
const partenze = () => {
  const io = capo(), q = S.manuale ? null : S.partenza, r = S.regole
  const che = !q ? 'Il mazzo è fatto a mano, carta per carta.' : q !== 'prima' ? PARTENZE[q].testo : elenca(['Pochi ruoli', r.spiega === 'si' && 'la spiegazione del narratore', r.prima_notte === 'guardano' && 'una prima notte senza morti'].filter(Boolean)) + '.'
  return `<h2>Che partita si gioca?</h2><div class="partenze">${Object.entries(PARTENZE).map(([k, x]) => `<${io ? `button data-a="partenza" data-id="${k}" aria-pressed="${k === q}"` : `div ${k === q ? 'aria-current="true"' : ''}`}>${ico(SIMBOLO[k])}<b>${x.nome}</b></${io ? 'button' : 'div'}>`).join('')}</div><p class="nota">${che}</p>`
}
// la classifica della serata: i tre primati, e sotto tutti quanti
const serata = () => {
  const v = S.serata; if (!v?.length) return ''
  const n = Math.max(...v.map(r => r.partite)), conta = (q, uno, tanti) => `${q} ${q === 1 ? uno : tanti}`
  const primo = (k, segno, t, uno, tanti) => { const m = Math.max(...v.map(r => r[k])), chi = v.filter(r => r[k] === m).map(r => esc(g(r.id).nome)); return `<div>${segno}<small>${t}</small><b>${!m ? 'Nessuno' : chi.length > 2 ? chi.length + ' alla pari' : elenca(chi)}</b><span>${m ? conta(m, uno, tanti) : 'per ora'}</span></div>` }
  return `<h2>La serata</h2><p class="nota">${n === 1 ? 'Una partita finora' : n + ' partite finora'}. La classifica sparisce quando il villaggio chiude.</p>
    <div class="podio">${primo('vinte', seg('corona'), 'Ha vinto di più', 'vittoria', 'vittorie')}${primo('lupi', ico('lupo'), 'Fiuta i lupi', 'voto giusto', 'voti giusti')}${primo('roghi', seg('fuoco'), 'Sempre al rogo', 'volta', 'volte')}</div>
    <details data-id="serata" ${aperti.serata ? 'open' : ''}><summary>Tutta la classifica${seg('giu')}</summary><div class="gruppo tutti">${[...v].sort((a, b) => b.vinte - a.vinte || b.lupi - a.lupi || a.roghi - b.roghi).map(r => `<div>${rit(g(r.id))}<p><b>${esc(g(r.id).nome)}</b>${conta(r.lupi, 'voto giusto', 'voti giusti')}, ${conta(r.roghi, 'rogo', 'roghi')}</p><em>${conta(r.vinte, 'vittoria', 'vittorie')}</em></div>`).join('')}</div></details>`
}
const schede = {
  gente() {
    const io = capo(), posti = Math.max(0, 5 - S.giocatori.length)
    return `<section class="invito"><div class="qr"><img src="/qr/${S.codice}.svg" alt="QR code per entrare"></div><div><p>Inquadra il QR o scrivi il codice</p><b class="cod">${S.codice}</b><button class="bott pietra piccolo" data-a="invita">${seg('invita')}Invia il link</button></div>
      <p class="indirizzo">${esc((noi.indirizzo || '').replace(/^https?:\/\//, '')).replace(/\./g, '<wbr>.')}</p></section>
    ${partenze()}
    <h2>${S.giocatori.length === 1 ? 'Per ora ci sei solo tu' : S.giocatori.length + ' nel villaggio'}</h2>
    <div class="griglia quattro">${S.giocatori.map(x => persona(x, { c: x.online ? '' : 'via', a: x.id === S.io.id ? 'mia-faccia' : io ? 'espelli' : '', d: x.id === S.host ? `<span class="corona" role="img" aria-label="Conduce">${seg('corona')}</span>` : '' })).join('')}${'<div class="p vuoto"><span class="rit"></span><span class="nome">Libero</span></div>'.repeat(posti)}</div>
    <p class="nota">Tocca la tua faccia per cambiarla${io && S.giocatori.length > 1 ? ', o un giocatore per farlo uscire' : ''}.</p>${io ? link(lontani() ? 'Siete nella stessa stanza?' : 'Siete lontani? Giocate a distanza', 'distanza') : ''}${serata()}${link('Lascia il villaggio', 'esci')}`
  },
  mazzo() {
    const io = capo(), conta = (t, v, a, m, p) => `<div class="conta"><span>${t}</span>${io ? `<button data-a="${a}" data-id="-1" aria-label="${m}">−</button>` : ''}<b>${v}</b>${io ? `<button data-a="${a}" data-id="1" aria-label="${p}">+</button>` : ''}</div>`
    return `<div class="gruppo">${conta('Lupi', S.comp.lupo, 'lupi', 'Un lupo in meno', 'Un lupo in più')}${conta('Minuti per discutere', S.minuti, 'minuti', 'Un minuto in meno', 'Un minuto in più')}${S.regole.notte === 'occhi' ? conta('Tempo per ogni ruolo', orario(+S.regole.tempo_ruolo), 'tempo', 'Meno tempo', 'Più tempo') : ''}</div>
    <h2>Le carte in gioco</h2><p class="nota">${io ? (S.manuale ? '' : `È il mazzo «${PARTENZE[S.partenza].nome}» per il vostro numero. `) + 'Tocca una carta per aggiungerla o toglierla: i contadini riempiono i posti liberi.' : `Il mazzo lo prepara ${esc(g(S.host)?.nome || 'chi conduce')}.`}</p>
    <div class="mazzo">${Object.keys(RUOLI).map(r => { const n = quanti(r), a = io && r !== 'contadino' && r !== 'lupo', c = cartaDi(r); return `<${a ? `button data-a="ruolo" data-id="${r}" aria-pressed="${!!n}"` : 'div'} class="${n ? '' : 'no'} ${n > 1 ? 'molte' : ''}">${mini(c, (c === 'retro' ? sigillo(r) : '') + (n > 1 || r === 'contadino' && n ? `<b class="q">${n}</b>` : ''))}<span>${RUOLI[r].nome}</span></${a ? 'button' : 'div'}>` }).join('')}</div>
    ${io && S.manuale ? link(`Torna al mazzo «${PARTENZE[S.partenza].nome}»`, 'consigliata') : ''}`
  },
  regole() {
    const io = capo()
    return `${Object.entries(GRUPPI).map(([t, ks]) => `<h2>${t}</h2><div class="gruppo">${ks.filter(k => REGOLE[k]).map(k => { const r = REGOLE[k]; return `<label class="regola"><span>${r.nome}</span><b>${r.scelte[S.regole[k]]}</b>${io ? `${seg('giu')}<select data-regola="${k}" aria-label="${r.nome}">${Object.entries(r.scelte).map(([v, t]) => `<option value="${v}" ${S.regole[k] === v ? 'selected' : ''}>${t}</option>`).join('')}</select>` : ''}</label>` }).join('')}</div>`).join('')}
    <h2>Cosa fa ogni ruolo</h2><div class="gruppo guida">${Object.keys(RUOLI).map(r => `<div>${sigillo(r)}<p><b>${RUOLI[r].nome}</b>${RUOLI[r].testo}</p></div>`).join('')}</div>`
  }
}
const FARE = { sbrana: 'Sbrana ', marchia: 'Marchia ', scruta: 'Scruta ', leggi: 'Leggi ', proteggi: 'Proteggi ', spara: 'Spara a ', sospetta: 'Sospetta di ' }
const scegliBott = (a, inviata) => inviata ? bott('In attesa del branco', 'conferma', { fermo: true }) : bott(sel ? (FARE[a.tipo] || 'Scegli ') + (sel === S.io.id ? 'te' : esc(g(sel).nome)) : 'Scegli una persona', 'conferma', { fermo: !sel })
// di notte si sceglie in cerchio, come di giorno: in mezzo c'è il medaglione del ruolo, che reagisce a chi si tocca
const branco = () => 1 + (S.io.compagni || []).filter(c => c.ruolo === 'lupo' && g(c.id).vivo).length
const medaglione = x => x && { id: x.id, src: faccia(x), tinta: TINTE[x.tinta], lettera: [...x.nome][0].toUpperCase() }
const POSTO = '<div class="posto-rito"></div>'
// i lupi si vedono il dito a vicenda: sul volto di ogni preda ci sono le facce di chi la sta indicando, ferme quando ha confermato
const indicano = id => { const v = Object.entries(S.indicati || {}).filter(([, b]) => b === id); return v.length ? `<span class="dita" style="--n:${v.length}">${v.map(([l]) => `<span class="${S.branco[l] === id ? 'certo' : ''}">${rit(g(l))}</span>`).join('')}</span>` : '' }
const elenca = v => v.length > 1 ? v.slice(0, -1).join(', ') + ' e ' + v.at(-1) : v[0]
const intesa = () => {
  const per = {}, v = Object.entries(S.indicati), n = branco(); if (n < 2) return 'Stanotte cacci da solo.'
  for (const [l, b] of v) (per[b] ??= []).push(esc(g(l).nome))
  if (!v.length) return sel ? 'Gli altri lupi vedono chi indichi.' : 'Tocca qualcuno: gli altri lupi lo vedono, senza gesti.'
  if (sel && per[sel]?.length === n - 1) return S.scelta === sel ? 'Aspetti che confermino tutti.' : 'Siete d’accordo: confermate.'
  return Object.entries(per).map(([b, l]) => `${elenca(l)} ${l.length > 1 ? 'indicano' : 'indica'} ${esc(g(b).nome)}.`).join(' ')
}
const consegna = a => a.tipo !== 'sbrana' ? a.testo : branco() > 1 ? `<span class="intesa">${intesa()}</span>` : intesa()
const scelta = (a, riserva) => {
  const soci = Object.fromEntries((S.io.compagni || []).map(c => [c.id, c.ruolo])), n = branco()
  vista.rito = { ruolo: S.occhi ? S.io.ruolo : 'luna', fase: sel ? 'scelta' : 'attesa', volto: medaglione(sel && g(sel)), quanti: n, uniti: a.tipo === 'sbrana' && sel ? (1 + Object.values(S.indicati).filter(b => b === sel).length) / n : 0 }
  if (a.tipo === 'sbrana' && n > 1) riserva += 20  // la riga del branco può andare a capo
  return piazza(POSTO, (x, stile) => { const si = a.bersagli.includes(x.id); return persona(x, { stile, tu: 1, a: 'sel', fermo: !si, c: (sel === x.id ? 'scelto ' : '') + (!x.vivo ? 'morto' : !si ? soci[x.id] || x.id === S.io.id ? '' : 'fuori' : x.online ? '' : 'via'), d: (soci[x.id] ? sigillo(soci[x.id]) : '') + (a.tipo === 'sbrana' ? indicano(x.id) : '') }) }, riserva)
}
const nonSparo = () => bott('Non sparo', 'salta', { c: 'pietra piccolo' })
const domanda = (t, s) => `<div class="terra domanda"><h1>${t}</h1><p class="nota">${s}</p></div>`
// com'è andata, subito dopo aver scelto
const FATTO = { sbrana: 'Il branco ha scelto la sua preda.', marchia: 'Il tuo marchio resta qui fino all’alba.', proteggi: 'È al sicuro dietro il tuo scudo, fino all’alba.', spara: 'Il tuo unico colpo è partito.' }
let ultima = null, rituale = null
const scheletro = (titolo, testo, dentro = '') => `<div class="visione tiene"><div class="aria" ${quota()}>${POSTO}</div><div class="segreto"><div class="sotto rivela"><h2>${titolo}</h2><p>${testo}</p>${dentro}</div></div></div>`
const esitoMio = () => {
  const x = rituale.id && g(rituale.id)
  cielo('notte', .62, 330, 620, { x: 50, y: -.5, w: 80 }); vista.rito = { ruolo: S.io.ruolo, fase: 'esito', chiave: 'mio' + S.turno, volto: medaglione(x), esito: x ? 'fatto' : '', quanti: branco(), uniti: 1 }
  return `${barra('luna', RUOLI[S.io.ruolo].nome, capitolo('notte'))}${scheletro(x ? esc(x.nome) : 'Arma carica', x ? FATTO[rituale.tipo] : 'Aspetti una notte migliore.')}`
}
const EPILOGHI = { buoni: ['aurora', 'Vince', 'Il villaggio'], lupi: ['sangue', 'Vincono', 'I lupi'], pazzo: ['follia', 'Vince', 'Il Pazzo'], criceto: ['bosco', 'Vince', 'Il Criceto'], nessuno: ['cenere', 'Non vince', 'Nessuno'], interrotta: ['cenere', 'La partita è stata', 'Interrotta'] }
const fasi = {
  lobby() {
    cielo('crepuscolo', .2, 130, 175)
    return `${barra('', 'Il villaggio', 'Si raduna')}<div class="aria" ${quota()}></div><nav class="schede">${Object.entries({ gente: 'Giocatori', mazzo: 'Mazzo', regole: 'Regole' }).map(([k, t]) => `<button data-a="scheda" data-id="${k}" aria-pressed="${scheda === k}">${t}</button>`).join('')}</nav>
    <div class="terra">${schede[scheda]()}</div>
    <div class="dock">${capo() ? `${S.problema ? `<p class="nota">${S.problema}</p>` : ''}${bott('Inizia la partita', 'inizia', { fermo: S.problema })}` : `<p class="nota">${S.problema && S.giocatori.length < 5 ? S.problema : `Aspettiamo che ${esc(g(S.host)?.nome)} inizi la partita.`}</p>`}</div>`
  },
  spiega() {
    cielo('crepuscolo', .16, 110, 150)
    const r = S.regole, passo = (segno, t, s) => `<div><span class="passo">${seg(segno)}</span><p><b>${t}</b>${s}</p></div>`
    return `${barra('', 'Come si gioca', 'In un minuto')}<div class="aria" ${quota()}></div><div class="terra"><div class="gruppo guida">
      ${passo('occhio', 'La carta', 'Dice chi sei. Guardala da solo, e non mostrarla a nessuno.')}
      ${passo('luna', 'La notte', (r.notte === 'occhi' ? 'Tutti chiudono gli occhi. Chi è chiamato dalla voce li apre, e sceglie sul telefono.' : 'Ognuno sceglie in silenzio sul suo telefono. I lupi cercano una preda.') + (r.prima_notte === 'guardano' ? ' La prima notte non muore nessuno.' : ''))}
      ${passo('sole', 'Il giorno', 'Si scopre chi manca. Poi si parla, si accusa e, se serve, si mente.')}
      ${passo('fuoco', 'Il voto', (r.difesa === 'no' ? 'Uno dei più votati' : 'I più votati si difendono, e uno di loro') + ' finisce al rogo. Chi era davvero, si saprà solo alla fine.')}
      ${passo('corona', 'Chi vince', 'Il villaggio, se brucia tutti i lupi. I lupi, quando sono tanti quanti gli altri.')}</div></div>
    ${dock(conduce('Date le carte'), '', false)}`
  },
  ruoli() {
    if (S.fatto) return attesaHtml('Tieni il viso fermo', 'Gli altri stanno guardando la loro carta.')
    const r = RUOLI[S.io.ruolo]
    cielo('notte', .62, 320, 660, { x: 86, y: .24, w: 64 }); vista.polvere = S.io.ruolo
    return `${barra('', 'La tua carta')}<div class="svela"><div class="aria palco" ${quota()} data-tieni="1" role="button" tabindex="0" aria-label="Tieni premuto per girare la carta">${carta3d(S.io.carta, true)}</div>
    <div class="segreto"><div class="sopra"><h2>Tieni premuta la carta</h2><p class="nota">Si gira solo finché la tocchi. Muovi il dito per osservarla.</p></div><div class="sotto"><h2>${r.nome}</h2><p>${r.testo}</p>${compagni()}</div></div></div>
    ${dock(`<button class="bott" data-a="visto" ${visto ? '' : 'disabled'}>Ho visto la mia carta</button>`, aspetta(), false)}`
  },
  notte() {
    if (rituale) return esitoMio()
    if (S.occhi === 'chiusi' || S.occhi === 'fatto') { vista = { ora: 'buio', orizzonte: 0 }; return `<div class="chiusi">${seg('occhio')}<h1>${S.occhi === 'fatto' ? 'Fatto. Richiudi gli occhi' : 'Chiudi gli occhi'}</h1><p>${S.pausa ? 'La notte è in pausa' : 'Ascolta la voce'}</p></div>${capo() ? `<div class="dock">${link(S.pausa ? 'Riprendi la notte' : 'Metti in pausa', 'pausa')}${link('Termina la partita', 'termina')}</div>` : ''}` }
    if (S.occhi === 'aperti') return aperti_()
    const a = S.azione
    if (!a) return attesaHtml('Il villaggio dorme', 'Tu ormai puoi solo guardare.')
    if (S.fatto) return attesaHtml('Hai scelto', 'La notte non è ancora finita.')
    const inviata = a.tipo === 'sbrana' && S.scelta && S.scelta === sel
    cielo('notte', .13, 100, 112)
    return `${barra('luna', capitolo('notte'), `${S.pronti} di ${S.totale} pronti`)}<div class="aria" ${quota()}></div>${domanda(a.titolo, consegna(a))}${scelta(a, 180 + (a.salta || capo() ? 54 : 0))}
    ${dock(scegliBott(a, inviata), a.salta && !chiedi ? `<div class="conto">${nonSparo()}${aspetta()}</div>` : aspetta())}`
  },
  visioni() {
    const v = S.visione
    if (!v) return attesaHtml('L’ora più buia', 'I vivi leggono il loro destino.')
    if (S.fatto) return attesaHtml('Quasi l’alba', 'Gli altri stanno ancora leggendo.')
    cielo('notte', .6, 320, 620, { x: 50, y: -.5, w: 80 })
    // finché non si tiene premuto è una luna uguale per tutti; sotto il dito diventa il medaglione del ruolo
    vista.rito = { ruolo: 'luna', fase: 'attesa' }; vista.tenuto = { ruolo: S.io.ruolo, fase: v.volto || S.io.ruolo === 'cacciatore' ? 'esito' : 'attesa', chiave: 'v' + S.turno, salta: .5, volto: medaglione(v.volto && g(v.volto)), esito: v.esito || (v.volto ? 'fatto' : ''), quanti: branco(), uniti: 1 }
    return `${barra('luna', capitolo('notte'), 'Solo per te')}<button class="visione" data-tieni="1"><div class="aria" ${quota()}>${POSTO}</div><div class="segreto"><div class="sopra"><h2>Tieni premuta la luna</h2><p class="nota">Leggi e poi rilascia: è un segreto.</p></div><div class="sotto"><h2>${esc(v.titolo)}</h2><p>${esc(v.testo)}</p></div></div></button>
    ${dock(`<button class="bott" data-a="visto" ${visto ? '' : 'disabled'}>Ho letto</button>`, aspetta())}`
  },
  alba() {
    const m = S.morti.map(g)
    cielo('alba', m.length ? .3 : .38, 190, 330)
    const uno = m.length === 1, testa = m.length ? annuncio('luna', unaDi(['Questa notte', 'All’appello manca qualcuno', uno ? 'Una porta resta chiusa' : 'Più porte restano chiuse']), uno ? m[0].nome : ['Due', 'Tre', 'Quattro', 'Cinque'][m.length - 2] + ' vittime', uno ? unaDi(['non ha visto l’alba', 'non risponde più', 'non aprirà più la porta', 'ha lasciato il villaggio']) : 'non hanno visto l’alba', 'lapide', `<div class="caduti">${m.map(x => uno ? `<div class="p">${rit(x)}</div>` : persona(x)).join('')}</div>`)
      : annuncio('aurora', unaDi(['Questa notte', 'La morte ha bussato', 'Contatevi']), unaDi(['Tutti vivi', 'Nessuna vittima']), unaDi(['nessuno manca all’appello', 'e nessuno ha aperto', 'ma non durerà']), 'sole')
    return `${barra('alba', capitolo('giorno'), 'L’alba')}<div class="aria" ${quota()}></div><div class="terra alba">${testa}<p class="narr">${esc(S.narr.testo)}</p>${oltretomba()}</div>
    ${dock(conduce('Prosegui'))}`
  },
  giorno() {
    cielo('giorno', .2, 124, 180)
    const c = capo(), t = c ? 'button' : 'div'
    return `${barra('sole', capitolo('giorno'), `${S.giocatori.filter(x => x.vivo).length} ancora in vita`)}<div class="aria" ${quota()}></div>
    ${piazza(`<${t} class="orol" id="orologio" ${c ? 'data-a="pausa"' : ''}><b>–</b><span>${S.pausa ? c ? 'In pausa. Tocca per ripartire' : 'In pausa' : c ? 'Tocca per fermare' : 'per trovare i lupi'}</span></${t}>`, (x, stile) => persona(x, { stile, tu: 1, c: x.vivo ? x.online ? '' : 'via' : 'morto'}))}
    <div class="terra">${oltretomba()}</div>${dock(c ? `<div class="due">${bott('+1 min', 'piu', { c: 'pietra' })}${bott('Al voto', 'avanti')}</div>` : g(S.host)?.online ? '<p class="nota">Discutete: chi è il lupo?</p>' : conduce(''))}`
  },
  difesa() {
    const d = S.difesa, x = g(d.chi), io = x.id === S.io.id, c = capo(), t = c ? 'button' : 'div', n = d.tutti.length
    cielo('tramonto', .2, 124, 180)
    return `${barra('fuoco', 'L’ultima difesa', `${n - d.dopo.length} di ${n} accusati`)}<div class="aria" ${quota()}></div>
    ${piazza(`<${t} class="orol" id="orologio" ${c ? 'data-a="pausa"' : ''}><b>–</b><span>${S.pausa ? c ? 'In pausa. Tocca per ripartire' : 'In pausa' : io ? 'Tocca a te' : 'Ha la parola ' + esc(x.nome)}</span></${t}>`,
      (y, stile) => persona(y, { stile, tu: 1, c: y.id === x.id ? 'scelto' : !y.vivo ? 'morto' : d.tutti.includes(y.id) ? '' : 'fuori' }))}
    <div class="terra">${oltretomba()}</div>${dock(c ? `<div class="due">${bott('+30 sec', 'piu', { c: 'pietra' })}${bott(d.dopo.length ? io ? 'Ho finito' : 'Il prossimo' : 'Al voto', 'avanti')}</div>` : io ? bott('Ho finito', 'visto') : g(S.host)?.online ? `<p class="nota">${d.dopo.length ? 'Dopo tocca a ' + esc(g(d.dopo[0]).nome) + '.' : 'Ascoltate. Poi si vota.'}</p>` : conduce(''))}`
  },
  voto() {
    const a = S.azione, vota = a && !S.fatto, conta = S.conta || {}, x = sel && (vota || S.voti) && g(sel), chi = id => Object.keys(S.voti || {}).filter(i => S.voti[i] === id && i !== S.io.id).map(i => esc(g(i).nome)), di = id => { const v = chi(id), n = v.length, t = mio ? 'Il tuo voto' + (n ? `, e quell${n > 1 ? 'i' : 'o'} di ` : '') : n ? `Vot${n > 1 ? 'i' : 'o'} di ` : ''; return t && `<span>${t}${n ? elenca(v) : ''}</span>` }, u = S.ultimi, attendo = u && !u.ora && u.chi.includes(S.io.id), mio = !vota && S.conta && S.scelta && (!x || sel === S.scelta) && g(S.scelta), rischio = S.candidati?.includes(S.io.id), n = S.totale - S.pronti
    cielo('tramonto', .2, 124, 180)
    return `${barra('fuoco', S.candidati ? 'Ballottaggio' : 'Il voto', `${S.pronti} di ${S.totale} hanno votato`)}<div class="aria" ${quota()}></div>
    ${piazza(x || mio ? `<div class="accusa ${mio ? 'data' : ''}">${rit(x || mio)}<b>${esc((x || mio).nome)}</b>${di((x || mio).id)}</div>` : vota ? `<h1>Chi va al rogo?</h1><p class="nota">${S.io.vivo ? 'Tocca chi vuoi accusare' : u?.ora ? 'Gli altri hanno votato: tocca a te' : 'Il tuo voto conta anche dall’oltretomba'}</p>` : `<h1>${attendo ? 'Voterai per ultimo' : a ? S.scelta ? 'Hai votato' : 'Turno saltato' : rischio ? 'Decidono gli altri' : 'Votano i vivi'}</h1><p class="nota">${attendo ? 'Aspetta che abbiano votato tutti' : rischio && !a ? 'Sei al ballottaggio: non puoi votare' : S.conta ? 'Guarda i voti che arrivano' : 'I voti si scoprono tutti insieme'}</p>`,
      (x, stile) => { const si = a ? a.bersagli.includes(x.id) : S.candidati?.includes(x.id) ?? x.vivo; return persona(x, { stile, tu: 1, a: vota || S.voti && conta[x.id] ? 'sel' : '', fermo: vota && !si, c: (sel === x.id && (vota || S.voti) || x === mio ? 'scelto ' : '') + (x.vivo ? si || conta[x.id] || !S.candidati && x.id === S.io.id ? '' : 'fuori' : 'morto'), d: voti(x.id, conta[x.id]) }) })}
    ${dock(vota ? bott(x ? 'Vota ' + esc(x.nome) : 'Scegli una persona', 'conferma', { fermo: !x }) : `<p class="nota">${u?.ora ? `Ora ${u.chi.length > 1 ? 'votano' : 'vota'} ${elenca(u.chi.map(i => esc(g(i).nome)))}, dall’oltretomba.` : n === 1 ? 'Manca un voto.' : `Mancano ${n} voti.`}${Object.keys(S.voti || {}).length ? '<br>Tocca un volto per i nomi.' : ''}</p>`, aspetta())}`
  },
  esito() {
    const e = S.esito, per = Object.entries(e.conta).sort((a, b) => b[1] - a[1]), max = per[0]?.[1] || 1, x = e.eliminato && g(e.eliminato), f = (e.prossimi || []).map(g); let i = 0
    cielo(x ? 'rogo' : 'tramonto', .27, 150, 230)
    const testa = x ? annuncio('brace', unaDi(['La piazza ha deciso', 'Il villaggio ha parlato', 'La sentenza è scritta', 'Non c’è più appello', 'Così hanno voluto i più']), x.nome, unaDi(['finisce al rogo', 'va incontro alle fiamme', 'sale sul rogo', 'non vedrà la prossima luna']), 'fuoco', `<div class="pira"><canvas class="falo"></canvas>${rit(x)}</div>`)
      : f.length ? annuncio('sfida', e.ballottaggio ? unaDi(['Nessuno cede', 'La piazza è spaccata']) : unaDi(['Il villaggio esita', 'Un nome solo non basta', 'Nessuno la passa liscia']), e.ballottaggio ? 'Ancora parità' : 'Ballottaggio', e.ballottaggio ? 'si vota di nuovo, finché qualcuno cambia idea' : 'uno solo di loro andrà al rogo', 'fuoco', `<div class="sfidanti">${f.map(y => persona(y)).join('')}</div>`)
        : annuncio('cenere', unaDi(['Nessun accordo', 'La legna resta fredda']), 'Rogo spento', 'oggi non brucia nessuno', 'luna')
    const righe = per.map(([id, n]) => `<div class="urna ${id === e.eliminato || e.prossimi?.includes(id) ? 'su' : ''}" style="--q:${n / max}">${rit(g(id))}<div><b>${esc(g(id).nome)}</b><div class="votanti">${Object.entries(e.voti).filter(([, b]) => b === id).map(([v]) => `<span style="--i:${i++}">${rit(g(v))}</span>`).join('')}</div></div><span class="n" aria-label="${pari(n)}">${n}</span></div>`).join('')
    if (S.regole.voti === 'anonimi') i = per.length
    if (S.regole.voto_diretto === 'si') i = 0  // il conto lo avete già visto: la sentenza arriva subito
    return `${barra('fuoco', e.ballottaggio ? 'Ballottaggio' : 'Lo spoglio', capitolo('giorno'))}<div class="aria" ${quota()}></div><div class="terra"><div class="sentenza" style="--i:${i}">${testa}</div><div class="urne">${righe || '<p class="nota">Nessuno ha votato.</p>'}</div>${oltretomba()}</div>
    ${dock(conduce(e.prossimi ? e.ballottaggio ? 'Si rivota' : S.regole.difesa === 'no' ? 'Al ballottaggio' : 'Sentiamo la difesa' : 'Prosegui'))}`
  },
  fine() {
    const T = EPILOGHI[S.vince], tronca = S.vince === 'interrotta'
    const w = S.vincitori.map(g).sort((a, b) => b.vivo - a.vivo), n = w.length, ord = [...S.giocatori].sort((a, b) => S.vincitori.includes(b.id) - S.vincitori.includes(a.id))
    cielo({ buoni: 'alba', lupi: 'sangue', pazzo: 'follia', criceto: 'bosco' }[S.vince] || 'notte', .27, 180, 260)
    const gente = n ? `<div class="trionfo" style="--per:${n > 10 ? 6 : n > 4 ? 5 : n}">${w.map((x, i) => `<div class="p ${x.vivo ? '' : 'caduto'}" style="--i:${i}">${rit(x, sigillo(x.ruolo))}<span class="nome">${esc(x.nome)}</span><small>${RUOLI[x.ruolo].nome}</small></div>`).join('')}</div>` : ''
    return `${barra('', 'Epilogo', tronca ? 'Senza finale' : S.turno === 1 ? 'Dopo una notte' : `Dopo ${S.turno} notti`)}<div class="aria" ${quota()}></div>
    <div class="terra fine">${annuncio(T[0], T[1], T[2], tronca ? 'nessuno vince, nessuno perde' : w.some(x => x.vivo) && w.some(x => !x.vivo) ? 'in grigio, chi non ha visto la vittoria' : '', tronca ? 'lapide' : 'corona', gente)}<p class="narr">${esc(S.narr.testo)}</p>
    ${tronca ? '' : bott(seg('invita') + 'Manda il finale agli amici', 'ricordo', { c: 'pietra' })}
    <h2>Chi era chi</h2><div class="gruppo tutti">${ord.map(x => `<div class="${S.vincitori.includes(x.id) ? 'vinto' : ''}">${rit(x)}<p><b>${esc(x.nome)}</b>${RUOLI[x.ruolo].nome}</p>${S.vincitori.includes(x.id) ? `<em>${seg('corona')}Vince</em>` : ''}${sigillo(x.ruolo)}</div>`).join('')}</div>
    ${S.premi.length ? `<h2>Menzioni</h2><div class="gruppo tutti">${S.premi.map(p => `<div>${rit(g(p.id))}<p><b>${p.titolo}: ${esc(g(p.id).nome)}</b>${p.testo}</p></div>`).join('')}</div>` : ''}
    ${serata()}
    ${S.cronaca.length ? `<details data-id="cronaca" ${aperti.cronaca ? 'open' : ''}><summary>La cronaca della partita${seg('giu')}</summary><div class="cron">${S.cronaca.map(cronaca).join('')}</div></details>` : ''}</div>
    <div class="dock">${capo() ? bott(tronca ? 'Torna al villaggio' : 'Rivincita', 'rivincita') : g(S.host)?.online ? `<p class="nota">${esc(g(S.host).nome)} può far partire ${tronca ? 'un’altra partita' : 'la rivincita'}.</p>` : conduce('')}</div>`
  }
}
// chi conduceva è caduto, oppure il server è ripartito: tutto si ferma finché non ci si ritrova
const ferma = () => {
  const c = g(S.host), manca = S.giocatori.filter(x => !x.online)
  cielo('notte', .34, 200, 300)
  return `${barra('luna', 'Tutto si ferma', capitolo(S.fase === 'notte' ? 'notte' : 'giorno'))}<div class="aria" ${quota()}></div><div class="terra attesa ferma"><div class="p ${c.online ? '' : 'via'}">${rit(c)}</div>
    <h1>${c.online ? 'Ci stiamo ritrovando' : c.id === S.io.id ? 'Ti stiamo aspettando' : `Aspettiamo ${esc(c.nome)}`}</h1><p class="nota">${c.online ? manca.length ? `Manca ancora ${manca.map(x => esc(x.nome)).join(', ')}.` : 'Si riparte.' : c.id === S.io.id ? 'Hai perso la connessione.' : 'Ha perso la connessione.'} La partita è salva: si riprende da qui.</p></div>
    ${dock(capo() ? c.online ? bott('Riprendi subito', 'pausa') : '' : c.online ? '' : bott('Conduci tu al suo posto', 'comando', { c: 'pietra' }), '', false)}`
}
// notte a occhi chiusi: il telefono si accende solo per chi è stato chiamato dalla voce
function aperti_() {
  const a = S.azione, v = S.visione, nome = RUOLI[S.io.ruolo].nome, conto = `<div class="conto"><span id="conto"></span>${v ? '' : bott('+1 min', 'piu', { c: 'pietra piccolo' })}</div>`
  if (v) {
    const lupi = S.io.ruolo === 'lupo'
    cielo('notte', lupi ? .5 : .62, 300, 620, { x: 50, y: -.5, w: 80 }); vista.rito = { ruolo: S.io.ruolo, fase: lupi ? 'attesa' : 'esito', chiave: 'v' + S.turno, volto: lupi ? null : medaglione(v.volto && g(v.volto)), esito: v.esito || (v.volto ? 'fatto' : ''), quanti: branco() }
    return `${barra('luna', nome, capitolo('notte'))}${scheletro(esc(v.titolo), esc(v.testo), lupi ? compagni() : '')}${dock(`<button class="bott" data-a="visto">Richiudo gli occhi</button>`, conto, false)}`
  }
  const inviata = a.tipo === 'sbrana' && S.scelta && S.scelta === sel
  cielo('notte', .13, 100, 112)
  return `${barra('luna', nome, capitolo('notte'))}<div class="aria" ${quota()}></div>${domanda(a.titolo, consegna(a))}${scelta(a, a.salta ? 230 : 222)}
  ${dock(scegliBott(a, inviata), a.salta ? conto.replace(/<\/div>$/, nonSparo() + '</div>') : conto, false)}`
}
function cronaca(e) {
  if (e.tipo === 'notte') return `<h3>${seg('luna')}Notte ${e.turno}</h3>${e.eventi.map(v => `<p>${sigillo(v.ruolo)}<span>${esc(v.testo)}</span></p>`).join('')}<p>${seg('lapide')}<b>${e.morti.length ? (e.morti.length > 1 ? 'Muoiono ' : 'Muore ') + nomi(e.morti) : 'Non muore nessuno'}.</b></p>`
  const per = {}; for (const [a, b] of Object.entries(e.voti)) (per[b] ??= []).push(a)
  return `<h3>${seg('sole')}Giorno ${e.turno}${e.ballottaggio ? ', ballottaggio' : ''}</h3>${Object.entries(per).map(([b, v]) => `<p><i></i><span>${nomi(v)} contro ${esc(g(b).nome)}</span></p>`).join('')}<p>${seg('fuoco')}<b>${e.eliminato ? esc(g(e.eliminato).nome) + ' va al rogo' : 'Nessuno va al rogo'}.</b></p>`
}
const attesaHtml = (t, s) => {
  cielo('notte', .54, 300, 480)
  return `${barra('luna', S.turno ? capitolo('notte') : 'La tua carta')}<div class="aria" ${quota()}></div><div class="terra attesa"><h1>${t}</h1><p class="nota">${s}</p>${lumini()}${oltretomba()}</div>${dock('', aspetta(), S.fase !== 'ruoli')}`
}

function disegna(nuova) {
  Radio.aggiorna()
  const sosta = !!S?.sospesa && !!S.pausa, buio = !!S && !sosta && !rituale && ['chiusi', 'fatto'].includes(S.occhi), html = S ? sosta ? ferma() : fasi[S.fase]() : prima[pag.nome]()
  if (tiene) { disegna.dopo = true; return }  // mai cambiare schermo sotto il dito
  if (html === disegna.html && !(nuova && !buio && !rituale)) return rito()
  disegna.html = html
  document.body.classList.toggle('buio', buio)
  const fuoco = document.activeElement?.id, y = scrollY, riga = $('.striscia')?.scrollLeft
  app.className = S ? S.fase : pag.nome; if (nuova) { app.offsetWidth; app.classList.add('nuova') }
  app.innerHTML = html
  // un trullo per giocatore: la luce si accende quando arriva e si spegne quando muore
  const gente = S?.giocatori, appena = nuova && S?.fase === 'alba' ? S.morti : []
  const mostra = chi => Scena.mostra(vista.ora, { ...vista, n: S ? S.fase === 'lobby' ? Math.max(10, gente.length) : gente.length : 10, vivi: S ? gente.map(x => S.fase === 'lobby' ? x.online : x.vivo || chi.includes(x.id)) : null })
  mostra(appena); clearTimeout(disegna.spegni)
  Scena.prepara({ buio: ['notte', 'alba', 'giorno'], giorno: ['tramonto', 'rogo'], tramonto: ['rogo'] }[vista.ora] || [], gente?.length)
  if (appena.length) disegna.spegni = setTimeout(() => S?.fase === 'alba' && mostra([]), 1600)
  for (const c of app.querySelectorAll('.falo')) falo(c)
  if (fuoco && $('#' + fuoco)) { const c = $('#' + fuoco); c.focus(); c.setSelectionRange?.(99, 99) }
  if (riga) $('.striscia')?.scrollTo(riga, 0)
  if (!nuova) scrollTo(0, y)
  Carta3D.monta(app); rito(); Radio.segna()
  orologio()
}
// il medaglione sta dove la schermata gli ha lasciato il posto, e guarda verso la persona scelta
function rito() {
  if (S?.fase === 'fine') Polvere.mostra(S.vince, true); else if (tiene !== 1) Polvere.mostra(null)
  const r = vista.rito, posto = $('.posto-rito'), s = $('.piazza .scelto'); if (!r || !posto) return Rito.mostra(null)
  if (s) { const a = posto.getBoundingClientRect(), b = s.getBoundingClientRect(), x = b.left + b.width / 2 - a.left - a.width / 2, y = a.top + a.height / 2 - b.top - b.height / 2, d = Math.hypot(x, y) || 1; r.dove = [x / d, y / d] }
  Rito.mostra(r); app.style.setProperty('--fa', r.fase === 'esito' ? Math.round(Rito.secondi * 1000) + 'ms' : '.65s')
}
// le fiamme dietro il ritratto di chi va al rogo: rumore che scorre verso l'alto, tagliato a lingue
function falo(c) {
  const L = c.width = 84, A = c.height = 84, x = c.getContext('2d'), im = x.createImageData(L, A), N = 32, R = Float32Array.from({ length: N * N }, Math.random)
  const tappe = [[0, 60, 6, 8, 0], [.18, 128, 20, 10, .5], [.42, 230, 74, 18, .86], [.7, 255, 156, 42, .95], [1, 255, 232, 158, 1]]
  const tinta = Array.from({ length: 64 }, (_, i) => { const v = i / 63; let k = 1; while (k < 4 && v > tappe[k][0]) k++; const a = tappe[k - 1], b = tappe[k], t = (v - a[0]) / (b[0] - a[0]); return [1, 2, 3, 4].map(q => a[q] + (b[q] - a[q]) * t) })
  const m = t => t * t * (3 - 2 * t), rumore = (u, w) => { const a = Math.floor(u), b = Math.floor(w), p = m(u - a), q = m(w - b), v = (i, j) => R[(j & N - 1) * N + (i & N - 1)]; return (v(a, b) * (1 - p) + v(a + 1, b) * p) * (1 - q) + (v(a, b + 1) * (1 - p) + v(a + 1, b + 1) * p) * q }
  const ardi = t => {
    for (let y = 0, k = 0; y < A; y++) for (let i = 0; i < L; i++, k += 4) {
      const h = 1 - y / A, u = Math.abs(i / (L - 1) * 2 - 1), piega = (rumore(i * .06, y * .05 + t * .0016) - .5) * 9 * h
      const f = rumore((i + piega) * .13, y * .055 + t * .0042) * .62 + rumore((i + piega) * .3 + 9, y * .12 + t * .0075) * .38
      const q = tinta[Math.max(0, Math.min(63, Math.floor((1.02 - h * 1.12 - u ** 3 * 1.35 + (f - .5) * (.7 + h * 1.5)) * 63)))]
      im.data[k] = q[0]; im.data[k + 1] = q[1]; im.data[k + 2] = q[2]; im.data[k + 3] = q[3] * 255
    }
    x.putImageData(im, 0, 0)
  }
  let ultimo = 0; ardi(0)
  const passo = t => { if (!c.isConnected || fermi.matches) return; if (t - ultimo > 38) { ultimo = t; ardi(t) } requestAnimationFrame(passo) }
  requestAnimationFrame(passo)
}
const fermi = matchMedia('(prefers-reduced-motion:reduce)')
Scena.rifai = () => { disegna.html = null; disegna() }
function orologio() {
  const k = $('#conto')
  if (k && S?.scadenza) { const r = Math.max(0, Math.ceil(S.scadenza - (S.pausa || Date.now() / 1000 + scarto))); k.textContent = `Ancora ${orario(r)}`; k.classList.toggle('poco', r <= 20) }
  const o = $('#orologio'); if (!o || !S?.scadenza) return
  const d = S.difesa, r = Math.min(d ? d.durata : 1 / 0, Math.max(0, Math.ceil(S.scadenza - (S.pausa || Date.now() / 1000 + scarto))))  // mentre la voce annuncia, il tempo di chi si difende sta fermo
  o.firstChild.textContent = `${Math.floor(r / 60)}:${String(r % 60).padStart(2, '0')}`
  orologio.max = orologio.chi === S.passo ? Math.max(orologio.max, r) : r; orologio.chi = S.passo
  o.style.setProperty('--p', r / Math.max(orologio.max, 1)); o.classList.toggle('poco', r <= (d ? 10 : 60))
}
setInterval(orologio, 500)

// ---------- tieni premuto ----------
function apriCarta() {
  const c = $('#carta-aperta')
  c.className = 'intero'
  c.innerHTML = `<div class="palco">${carta3d(S.io.carta, true)}</div><div><h2>${RUOLI[S.io.ruolo].nome}</h2><p>${RUOLI[S.io.ruolo].testo}</p>${compagni()}</div>`
  c.hidden = false
  Carta3D.monta(c); Carta3D.di(c)?.scopri(true)
}
const foglio = html => { const c = $('#carta-aperta'); c.className = 'foglio'; c.innerHTML = html; c.hidden = false }
const chiudiCarta = () => { const c = $('#carta-aperta'); c.hidden = true; c.innerHTML = ''; const b = $('[data-a=suono]'); if (b) b.innerHTML = seg(!!voce.attiva) }
app.addEventListener('pointerdown', e => {
  const t = e.target.closest('[data-tieni]'); if (!t || !S) return
  if (t.dataset.tieni !== '1') { apriCarta(); tiene = 2; lascia.da = Date.now(); return }
  tiene = 1; app.classList.add('tiene'); Carta3D.di(t)?.scopri(true); if (vista.tenuto) Rito.mostra(vista.tenuto)
  if (vista.polvere) Polvere.mostra(vista.polvere)
})
addEventListener('pointermove', e => { if (tiene) Carta3D.di(tiene === 1 ? app : $('#carta-aperta'))?.muovi(e) })
function lascia() {
  if (!tiene) return
  const era = tiene; tiene = false; app.classList.remove('tiene'); era === 2 ? (chiudiCarta(), Date.now() - lascia.da < 260 && avvisa('Tieni premuto per vederla.', 'occhio')) : Carta3D.di(app)?.scopri(false)
  if (era === 1 && vista.tenuto) Rito.mostra(vista.rito)
  if (vista.polvere) Polvere.mostra(null)
  if (era === 1 && !visto) { visto = true; const b = $('[data-a=visto]'); if (b) b.disabled = false; disegna.html = disegna.html?.replace('data-a="visto" disabled', 'data-a="visto" ') }
  if (disegna.dopo) { disegna.dopo = false; disegna() }
}
for (const e of ['pointerup', 'pointercancel', 'blur']) addEventListener(e, lascia)
addEventListener('contextmenu', e => { if (e.target.closest('[data-tieni],.c3d,img') && !e.target.closest('.quadro')) e.preventDefault() })
addEventListener('keydown', e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat && document.activeElement?.dataset?.tieni) { e.preventDefault(); document.activeElement.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })) } })
addEventListener('keyup', e => { if (e.key === ' ' || e.key === 'Enter') lascia() })

// ---------- tocchi ----------
async function cerca(codice) {
  codice = codice.toUpperCase().trim()
  if (codice.length !== 4) return avvisa('Il codice ha quattro lettere. Lo vede chi ha creato il villaggio.')
  try {
    const r = await (await fetch('/api/stanza/' + encodeURIComponent(codice))).json()
    if (r.errore) avvisa(r.errore)
    else if (!r.esiste) { avvisa(`Nessun villaggio ${codice}. Controlla le lettere.`); pag = { nome: 'codice', codice, errato: true } }
    else pag = { nome: 'chi', codice, presi: r.nomi, assenti: r.iniziata ? r.assenti : null, ...ricordo() }
  } catch { avvisa('Il villaggio non risponde. Controlla la connessione e riprova.') }
  disegna(true); if (pag.errato) { pag.errato = false; const c = $('#codice'); c.classList.add('errato'); c.oninput = () => c.classList.remove('errato') }
}
const ricordo = () => { const { nome, foto } = memoria.io(); return { nomeScritto: nome, foto } }
// la foto si rimpicciolisce qui, nella forma dei ritratti: al server arriva solo il riquadro con il viso, senza data né luogo
let scattata = false
async function inquadra(file) {
  const im = new Image(), u = URL.createObjectURL(file)
  try {
    await new Promise((si, no) => { im.onload = si; im.onerror = no; im.src = u })
    const L = im.naturalWidth, A = im.naturalHeight, h = Math.min(A, L * 1.25) * .88, w = h * .8, c = Object.assign(document.createElement('canvas'), { width: 320, height: 400 })
    c.getContext('2d').drawImage(im, (L - w) / 2, Math.max(0, Math.min(A - h, A * (A > L ? .45 : .5) - h / 2)), w, h, 0, 0, 320, 400)
    // WebP pesa un terzo in meno, ma Safari non lo sa scrivere e risponde con un PNG
    for (const q of [.8, .65, .45]) { const w = c.toDataURL('image/webp', q), d = w.startsWith('data:image/webp') ? w : c.toDataURL('image/jpeg', q); if (d.length < 60000) return d }
  } finally { URL.revokeObjectURL(u) }
  throw Error('foto')
}
$('#scatto').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return
  let foto; try { foto = await inquadra(f) } catch { return avvisa('Questa foto non si apre. Scattane un’altra.') }
  if (!S) { if (pag.nome === 'foto') { pag.foto = foto; disegna() } return }
  memoria.io({ ...memoria.io(), foto }); chiudiCarta()
  if (ws?.readyState === 1) invia({ t: 'foto', foto }); else scattata = true  // mentre la fotocamera era aperta può essere caduta la linea: parte al ritorno
})
const quadro = { file: null, url: '', va: () => { try { return !!navigator.canShare?.({ files: [new File(['x'], 'x.jpg', { type: 'image/jpeg' })] }) } catch { return false } } }
const fai = {
  distanza() { invia({ t: 'regola', chiave: 'dove', valore: lontani() ? 'insieme' : 'distanza' }) },
  'chiudi-carta'() { chiudiCarta() },
  riparti() { collega(); setTimeout(() => { if (!S && pag.nome === 'bentornato') { pag.sveglia = true; disegna() } }, 2500) },
  casa() { pag = { nome: 'casa' }; history.replaceState(null, '', '/'); disegna(true) },
  'vai-crea'() { pag = { nome: 'chi', ...ricordo() }; disegna(true); scrollTo(0, 0) },
  'vai-codice'() { pag = { nome: 'codice' }; disegna(true); $('#codice').focus() },
  cerca() { cerca($('#codice').value) },
  'vai-chi'() { pag.nome = 'chi'; disegna(true) },
  'vai-foto'() {
    const nome = (pag.nomeScritto || '').trim().replace(/\s+/g, ' ')
    if (!nome) { avvisa('Scrivi il tuo nome.'); return $('#nome').focus() }
    if (pag.presi?.some(n => n.toLowerCase() === nome.toLowerCase())) { avvisa('Questo nome è già preso. Scegline un altro.'); return $('#nome').focus() }
    pag.nomeScritto = nome; pag.nome = 'foto'; disegna(true); scrollTo(0, 0)
  },
  scatta() { const i = $('#scatto'); i.value = ''; i.click() },
  togli() { if (!S) { pag.foto = null; return disegna() } memoria.io({ ...memoria.io(), foto: null }); invia({ t: 'foto' }); chiudiCarta() },
  'mia-faccia'() {
    const x = g(S.io.id)
    foglio(`<div class="pannello"><h2>La tua faccia</h2><div class="specchio">${rit(x)}</div><div class="due">${bott(x.foto ? 'Togli la foto' : 'Lascia così', x.foto ? 'togli' : 'resta', { c: 'pietra' })}${bott(x.foto ? 'Rifai la foto' : 'Scatta una foto', 'scatta')}</div></div>`)
  },
  entra() {
    const nome = pag.nomeScritto, foto = pag.foto || null
    memoria.io({ nome, foto }); collega({ t: pag.codice ? 'entra' : 'crea', codice: pag.codice, nome, foto })
  },
  info() {
    foglio(`<div class="pannello info"><h2>Privacy e crediti</h2><p><b>Nomi e foto restano nel villaggio.</b> Li vede solo chi ha il codice. Stanno nella memoria del server, mai su disco, e si cancellano quando il villaggio chiude: al più tardi sei ore dopo l’ultima mossa. Fotografa solo te, o chi è d’accordo.</p>
      <p><b>Sul tuo telefono</b> restano il nome, la foto e una copia cifrata della partita, così la volta dopo non ricominci da capo.</p>${link('Cancellali da questo telefono', 'scorda')}
      <p><b>Se giocate a distanza</b> la voce va direttamente da un telefono all’altro, cifrata, e nessuno la registra. Per trovarsi i telefoni si scambiano l’indirizzo IP, con l’aiuto di Cloudflare: gioca a distanza solo con chi conosci.</p>
      <p><b>Niente iscrizione, pubblicità, cookie o statistiche.</b>${LONTANO ? ' Il gioco è ospitato da Render; voci, musica e carte arrivano da GitHub. Come per ogni sito, vedono l’indirizzo IP di chi si collega.' : ''} Per difendersi dagli abusi il server ricorda, al massimo per un giorno, quanti dati ha mandato a ogni indirizzo.</p>
      <p>Lupus in Fabula – Narrator Edition è di Francy02. Musiche di pubblico dominio, personaggi inventati: <a href="https://github.com/Francy02/LupusInFabulaNarratorEdition" target="_blank" rel="noopener">il progetto e tutti i crediti</a>.</p>${bott('Chiudi', 'resta')}</div>`)
  },
  scorda() { for (const k of ['', '-io', '-copia', '-audio']) try { localStorage.removeItem(SALVA + k) } catch { } memoria.mio = {}; chiudiCarta(); avvisa('Cancellato. Su questo telefono non resta niente.', 'spunta') },
  'vai-carte'() { pag = { nome: 'carte', i: 0 }; disegna(true) },
  // la carta di prima resta finché la nuova non è pronta
  async carta(i) {
    const p = pag; p.scelta = +i
    for (const b of app.querySelectorAll('.striscia button')) b.setAttribute('aria-pressed', b.dataset.id === i)
    $(`.striscia [data-id="${i}"]`).scrollIntoView({ inline: 'center', block: 'nearest' })
    await GL3.attendi(CARTE[i].file, 600)
    if (pag === p && p.scelta === +i) { p.i = +i; disegna() }
  },
  scheda(k) { scheda = k; disegna(); scrollTo(0, 0) },
  async invita() {
    const url = `${noi.indirizzo || location.origin}/?v=${S.codice}`
    try { if (navigator.share) await navigator.share({ title: 'Lupus in Fabula', text: `Entra nel villaggio ${S.codice}`, url }); else { await navigator.clipboard.writeText(url); avvisa('Link copiato.', 'spunta') } }
    catch (e) { if (e.name !== 'AbortError') avvisa('Il link non si è copiato. Usa il QR o il codice.') }
  },
  riprendi(n) { collega({ t: 'entra', codice: pag.codice, nome: n }) },
  partenza(quale) { invia({ t: 'partenza', quale }) },
  // l'immagine si prepara qui e si condivide con un secondo tocco: così si vede prima che cosa si manda, e l'iPhone lo permette
  async ricordo() {
    foglio(`<div class="pannello ricordo"><h2>Il ricordo della partita</h2><div class="quadro"><p class="nota">Un attimo, la sto dipingendo.</p></div><p class="nota">La prepara il tuo telefono: finché non la mandi tu, non la vede nessuno.</p><div class="due">${bott('Chiudi', 'resta', { c: 'pietra' })}${bott(quadro.va() ? 'Condividi' : 'Salva', 'manda', { fermo: true })}</div></div>`)
    try {
      quadro.file = await Ricordo.fai(S); URL.revokeObjectURL(quadro.url); quadro.url = URL.createObjectURL(quadro.file)
      const q = $('.quadro'); if (q) { q.innerHTML = `<img src="${quadro.url}" alt="Chi ha vinto e chi era chi">`; $('[data-a=manda]').disabled = false }
    } catch (e) { console.error('Ricordo:', e); if ($('.quadro')) { chiudiCarta(); avvisa('L’immagine non si è formata. Riprova.') } }
  },
  async manda() {
    if (quadro.va()) try { return await navigator.share({ files: [quadro.file] }) } catch (e) { if (e.name === 'AbortError') return }
    Object.assign(document.createElement('a'), { href: quadro.url, download: quadro.file.name }).click(); avvisa('Immagine salvata. Se non la trovi, tienila premuta e salvala da lì.', 'spunta')
  },
  espelli(id) { if (confirm(`Far uscire ${g(id).nome} dal villaggio?`)) invia({ t: 'espelli', id }) },
  ruolo(id) { invia({ t: 'comp', ruolo: id, delta: S.comp[id] ? -1 : 1 }) },
  lupi(d) { invia({ t: 'comp', ruolo: 'lupo', delta: +d }) },
  tempo(d) { const t = Object.keys(REGOLE.tempo_ruolo.scelte).map(Number).sort((a, b) => a - b), v = t[t.indexOf(+S.regole.tempo_ruolo) + +d]; if (v) invia({ t: 'regola', chiave: 'tempo_ruolo', valore: String(v) }) },
  minuti(d) { invia({ t: 'minuti', delta: +d }) },
  esci() { invia({ t: 'esci' }) },
  // due conferme, con i pulsanti in posti diversi: chi tocca due volte di fila per sbaglio non chiude niente
  termina() { foglio(`<div class="pannello termina"><h2>Terminare la partita?</h2><p class="nota">Finisce adesso, per tutti. Nessuno vince e si scoprono i ruoli.</p><div class="due">${bott('Continua', 'resta')}${bott('Termina', 'termina2', { c: 'pietra' })}</div></div>`) },
  termina2() { foglio(`<div class="pannello termina"><h2>Vuoi chiuderla davvero?</h2><p class="nota">Non si torna indietro: questa partita non si potrà riprendere.</p>${bott('Sì, termina per tutti', 'termina3', { c: 'sangue' })}${bott('No, continuiamo', 'resta')}</div>`) },
  termina3() { chiudiCarta(); invia({ t: 'termina' }) },
  resta() { chiudiCarta() },
  sel(id) { sel = sel === id ? null : id; if (S.azione?.tipo === 'sbrana' && branco() > 1) mossa({ t: 'indica', id: sel }); disegna() },
  conferma() { if (sel) { ultima = { turno: S.turno, tipo: S.azione?.tipo, id: sel }; mossa({ t: 'scegli', id: sel }) } },
  salta() { ultima = { turno: S.turno, tipo: S.azione?.tipo, id: null }; mossa({ t: 'scegli', id: null }) },
  visto() { mossa({ t: 'visto' }) },
  avanti() { mossa({ t: 'avanti' }) },
  forza() { chiedi = false; mossa({ t: 'forza' }) },
  chiedi() { chiedi = true; disegna() },
  annulla() { chiedi = false; disegna() },
  suono() {
    const o = $('#carta-aperta'), v = voce, riga = (k, t) => `<label class="int"><span>${t}</span><input type="checkbox" data-suono="${k}" ${v.si(k) ? 'checked' : ''}></label>`
    o.className = 'foglio'
    o.innerHTML = `<div class="pannello"><h2>Voce, suoni e musica</h2><p class="nota">${lontani() ? 'Giocate a distanza: ogni telefono ha il suo suono. Se siete in due nella stessa stanza, lasciane acceso uno solo.' : 'Escono solo da questo telefono, perché conduci tu. Alza il volume, oppure collega una cassa.'}</p><div class="gruppo">${riga('voce', 'Voce narrante')}${riga('effetti', 'Effetti sonori')}${riga('musica', 'Musica')}${lontani() ? riga('voci', 'Voci degli altri') : ''}
      <label class="int"><span>Volume della musica</span><input type="range" min="0" max="1" step=".05" value="${v.pref.vol}" data-suono="vol"></label></div>${v.regolabile === false ? '<p class="nota">Su questo telefono il volume si cambia con i tasti: musica e voce sono già in equilibrio.</p>' : ''}<p class="crediti">Musiche di Saint-Saëns, Grieg, Satie, Chopin e Dvořák. Philadelphia Orchestra (1925), United States Marine Band, Musopen (musopen.org), La Pianista, Aya Higuchi, Paul Pitman. Lupi: U.S. Fish &amp; Wildlife Service.</p><button class="bott" data-a="chiudi-carta">Fatto</button></div>`
    o.hidden = false
  }
}
document.addEventListener('touchstart', () => { }, { passive: true })  // senza, su iPhone i pulsanti non mostrano di essere premuti
const tocco = e => {
  const b = e.target.closest('[data-a]'); if (!b || b.disabled) return
  const f = fai[b.dataset.a]; f ? f(b.dataset.id) : invia({ t: b.dataset.a })
}
app.addEventListener('click', tocco); $('#carta-aperta').addEventListener('click', tocco)
$('#carta-aperta').addEventListener('click', e => { if (e.target.id === 'carta-aperta' && e.target.className === 'foglio') chiudiCarta() })
$('#carta-aperta').addEventListener('input', e => {
  const k = e.target.dataset.suono; if (!k) return
  voce.pref[k] = k === 'vol' ? +e.target.value : e.target.checked; voce.salva()
  if (k === 'voce' && !voce.pref.voce) voce.zitta()
  if (k === 'effetti' && !voce.pref.effetti) voce.e.ferma(), voce.b.ferma()
  if (k === 'voci') return Radio.parlano()
  if (k !== 'vol') voce.scena = null, voce.m.pause()
  voce.sfondo()
})
app.addEventListener('change', e => { if (e.target.dataset.regola) invia({ t: 'regola', chiave: e.target.dataset.regola, valore: e.target.value }) })
app.addEventListener('input', e => { if (e.target.id === 'nome') pag.nomeScritto = e.target.value; if (e.target.id === 'codice') pag.codice = e.target.value })
app.addEventListener('keydown', e => { if (e.key === 'Enter') { if (e.target.id === 'codice') fai.cerca(); if (e.target.id === 'nome') fai['vai-foto']() } })
app.addEventListener('toggle', e => { if (e.target.dataset?.id) aperti[e.target.dataset.id] = e.target.open }, true)

// ---------- avvio ----------
// i simboli dei ruoli, presi da GitHub, si copiano nella pagina: un <use> non può pescare da un altro sito. Se non arrivano restano quelli del nostro server
async function disegni() {
  if (!casa.disegni) return
  try { const r = await fetch(casa.disegni, { integrity: casa.firma, signal: AbortSignal.timeout(8000) }); if (!r.ok) return; document.body.insertAdjacentHTML('beforeend', (await r.text()).replace('<svg', '<svg width="0" height="0" style="position:absolute" aria-hidden="true"')); ICONE = '' } catch { }
}
; (async () => {
  try { const r = await (await fetch(casa.ruoli || '/api/ruoli')).json(); await disegni(); RUOLI = r.ruoli; EFFETTI = r.effetti; LONTANI = r.lontani; CADUTE = r.cadute; MUSICA = r.musica; REGOLE = r.regole; PARTENZE = r.partenze; CARTE = r.carte.map(c => ({ ...c, nome: nomeDi(c.file) })) } catch { return avvisa('Il villaggio non risponde. Ricarica la pagina tra qualche secondo.') }
  const v = (new URLSearchParams(location.search).get('v') || '').toUpperCase(), m = memoria.leggi()
  if (m && (!v || v === m.codice)) { pag = m.conduco ? { nome: 'bentornato' } : pag; disegna(true); if (!m.conduco) collega() }  // a chi conduce serve un tocco: senza, la voce resterebbe muta
  else if (v.length === 4) cerca(v)  // un indirizzo copiato a metà porta alla prima schermata
  else disegna(true)
  // appena la prima schermata è a posto arrivano tutte le carte, così si aprono già in rilievo
  setTimeout(() => { GL3.prepara(pag.nome === 'casa' && !S ? CARTE[0].file : 'retro'); GL3.riempi(CARTE.map(c => c.file)) }, 900)
})()
