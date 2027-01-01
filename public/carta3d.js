'use strict'
// Carte tridimensionali disegnate in WebGL, senza librerie. Una sola tela, spostata sulla carta che si sta guardando.
// La carta è un cartoncino sottile col bordo dorato; la cornice è sbalzata e riflette un cielo con luna e lanterna;
// dietro la cornice la persona e lo sfondo stanno a profondità diverse (vedi strumenti/prepara_3d.py).
const GL3 = (() => {
  const D = 3.7, MX = .64, MY = 1.05, ALTA = 1672 / 941 / 2, SPESSA = .019, SMUSSO = .005, TONDA = .034
  const tela = document.createElement('canvas'); tela.className = 'dipinta'
  let gl = null, faccia, bordo, geo, nTappo, nBordo, aniso, tempi = []
  const PIENA = Math.min(devicePixelRatio || 1, 3), MINIMA = Math.min(PIENA, 1.8); let res = PIENA  // tanti punti quanti ne ha lo schermo
  const VS = `#version 300 es
  layout(location=0) in vec3 p; layout(location=1) in vec3 n; uniform mat3 R; uniform float lato; out vec3 P, N;
  void main(){ P = p; N = n; vec3 w = R*p; gl_Position = vec4(w.x*${D}/${MX}, w.y*${D}/${MY}, 0., ${D}-w.z); }`
  const COMUNE = `#version 300 es
  precision highp float; in vec3 P, N; out vec4 o; uniform mat3 R; uniform vec3 occhio; uniform float ora; mat3 Q;   // Q porta dalla faccia che si guarda al mondo
  const vec3 LUNA = vec3(.40,.62,.675), LANTERNA = vec3(-.70,-.22,.68);
  // il mondo riflesso: cielo blu, orizzonte caldo, luna morbida in alto a destra, lanterna a sinistra e una lama di luce
  vec3 mondo(vec3 r, float ruvido){
    vec3 c = mix(vec3(.15,.09,.05), vec3(.10,.15,.30), smoothstep(-.5,.5,r.y)) + vec3(.60,.43,.24)*exp(-pow((r.y+.12)*3.2,2.))*.8;
    float m = max(dot(r,LUNA),0.), l = max(dot(r,LANTERNA),0.);
    c += vec3(1.,.95,.84)*(pow(m, mix(60.,12.,ruvido))*mix(2.4,1.,ruvido) + pow(m,5.)*.35);
    c += vec3(1.,.72,.38)*(pow(l, mix(40.,9.,ruvido))*mix(1.5,.7,ruvido));
    float lama = r.x*.80 + r.y*.42 + .16;
    return c + vec3(1.,.93,.78)*exp(-lama*lama*mix(160.,40.,ruvido))*.85;
  }
  float caso(vec2 p){ p = fract(p*vec2(123.34,456.21)); p += dot(p,p+45.32); return fract(p.x*p.y); }
  vec3 oroVero(vec3 base, vec3 n, vec3 v, float ruvido){ vec3 r = Q*reflect(-v,n); base = mix(base, dot(base,vec3(.35,.5,.15))*vec3(1.42,1.02,.50), .55); return base*(.42 + 1.25*mondo(r,ruvido)); }
  // vernice lucida su tutta la carta: riflette appena, di più quando la si guarda di taglio
  vec3 vernice(vec3 c, vec3 v, float quanta){ float f = .022 + .6*pow(1.-max(v.z,0.),5.); return c + mondo(Q*vec3(-v.xy,v.z),.12)*f*quanta; }
  `
  const FRONTE = COMUNE + `
  uniform sampler2D cornice, sfondo, figura, mappe; uniform float dietro;
  const float H = ${ALTA}, NITIDO = -.6;
  vec2 uv(vec2 p){ return vec2(p.x+.5, .5-p.y/(2.*H)); }
  float mappa(vec2 q, vec2 riq){ q = clamp(q, vec2(.004), vec2(.996)); return texture(mappe, (q+riq)/vec2(3.,2.)).r; }
  float fondo(float g){ return mix(.130,.008,g); }
  vec3 normale(vec2 q, float forza){ vec2 s = vec2(mappa(q,vec2(1.,0.)), mappa(q,vec2(2.,0.)))-.5; s *= smoothstep(.012,.05,length(s)); return normalize(vec3(-s.x*forza, s.y*forza, 1.)); }
  void main(){
    vec2 p = P.xy; vec3 v = normalize(occhio-P); Q = R;
    if (N.z < 0.) { p.x = -p.x; v.xz = -v.xz; Q = R*mat3(-1.,0.,0., 0.,1.,0., 0.,0.,-1.); }
    vec3 l = LUNA*Q;  // la luna vista dalla carta
    vec2 t = v.xy/max(v.z,.30) + p/${D}; t /= sqrt(1. + dot(t,t)/.30);  // di taglio la profondità smette di crescere: dietro la persona si scopre solo una fascia sottile
      // da fermi, di fronte, la carta è identica all'originale
    vec3 c;
    if (dietro > .5) {
      // il retro: l'oro è in rilievo sopra lo smalto blu, la luna è una sfera
      vec2 q = uv(p), a = uv(p + t*.009); vec4 b = texture(cornice, q); float g0 = mappa(q,vec2(0.)), g = mappa(a,vec2(0.));
      float bordoPerg = smoothstep(.455,.462,max(abs(p.x), abs(p.y)-(H-.5)));
      vec3 blu = mix(b.rgb, vec3(.030,.055,.125), g0*.85*(1.-bordoPerg)); float omb = mappa(uv(p + l.xy*.016),vec2(0.));
      blu *= 1.-.55*omb*(1.-bordoPerg); blu = vernice(blu, v, 1.5);
      vec3 n = normale(a, 2.2), base = texture(cornice, a).rgb;
      vec3 oro = oroVero(base*1.12, n, v, .38);
      c = mix(blu, oro, smoothstep(.15,.6,g)*(1.-bordoPerg)); c = mix(c, b.rgb*(.80+.3*dot(normale(q,1.4),l)), bordoPerg);
      vec2 m = (p - vec2(-.0058,.0480))/.1815; float r2 = dot(m,m);
      if (r2 < 1.) { vec3 s = vec3(m, sqrt(1.-r2)); 
        vec2 mq = uv(p + t*.03*(s.z-1.)); vec3 luna = texture(cornice, mq).rgb; float k = .42 + .85*max(dot(s,normalize(l+vec3(0.,0.,.35))),0.);
        c = mix(c, luna*k + vec3(1.,.93,.75)*pow(max(dot(reflect(-v,s),l),0.),14.)*.18, smoothstep(1.,.95,r2)); }
      o = vec4(c,1.); return;
    }
    vec2 q = uv(p); vec4 f = texture(cornice, q, NITIDO); float oro = mappa(q,vec2(0.)); vec3 n = normale(q, mix(.55, 2.0, smoothstep(.05,.4,oro))), base = f.rgb/max(f.a,.001);
    vec3 carta = base*(.74 + .36*max(dot(n,l),0.)) + base*max(dot(n-vec3(0.,0.,1.),l),0.)*.5;
    vec3 metallo = oroVero(base*1.18, n, v, .42);
    float scaglia = caso(floor(p*230.)); vec3 fn = normalize(n + vec3(caso(floor(p*230.)+7.)-.5, caso(floor(p*230.)+13.)-.5, 0.)*.9);
    metallo += vec3(1.,.88,.6)*step(.90,scaglia)*pow(max(dot(Q*reflect(-v,fn),LUNA),0.),26.)*1.1;   // pagliuzze
    vec3 davanti = vernice(mix(carta, metallo, smoothstep(.08,.55,oro)), v, 1.);
    float cop = f.a; c = davanti*cop;
    if (cop < .995) {
      for (int i=1;i<=6;i++) {   // lo spessore della cornice, visto di sbieco
        float z = .026*float(i)/6.; float a = texture(cornice, uv(p - t*z)).a, piu = max(a-cop,0.);
        c += vec3(.62,.36,.13)*(.62-.42*float(i)/6.)*(.7+.6*max(dot(vec3(normalize(t+1e-4),0.),-l),0.))*piu; cop += piu;
      }
      float zs = .10, zf = .05; vec2 qs = q, qf = q;
      for (int i=0;i<5;i++) { qs = uv(p - t*zs); zs = mix(zs, fondo(mappa(qs,vec2(1.,1.))), .8); qf = uv(p - t*zf); zf = mix(zf, fondo(mappa(qf,vec2(0.,1.))), .8); }
      qs = uv(p - t*zs); qf = uv(p - t*zf);
      vec4 fig = texture(figura, qf, NITIDO); vec2 verso = vec2(l.x,-l.y/(2.*H))/max(l.z,.35);
      vec3 s = texture(sfondo, qs, NITIDO).rgb;
      s *= 1. - .42*textureLod(figura, qs + verso*max(zs-zf,0.)*.8, 4.2).a*smoothstep(.0,.07,zs-.05);   // ombra della persona sullo sfondo
      s *= 1. - .42*textureLod(cornice, qs + verso*zs*.45, 4.2).a;                                       // ombra della cornice
      vec3 u = fig.rgb*(1. - .28*textureLod(cornice, qf + verso*zf*.7, 4.4).a);
      vec3 scena = u + s*(1.-fig.a);
      c += vernice(scena, v, .45)*(1.-cop);
    }
    o = vec4(c,1.);
  }`
  const BORDO = COMUNE + `void main(){ Q = R; vec3 n = normalize(N), v = normalize(occhio-P); float k = P.z*2600., fogli = 1.+.16*sin(k)*clamp(1.6-fwidth(k),0.,1.);   // i fogli del cartoncino, solo se c'è spazio per vederli
    vec3 taglio = oroVero(vec3(.93,.63,.25)*fogli, n, v, .5);
    o = vec4(taglio*(.55+.6*max(dot(n,LUNA*R),0.)) + vec3(.10,.06,.02), 1.); }`

  function compila(fs) {
    const pr = gl.createProgram()
    for (const [t, s] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, fs]]) { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS) && !gl.isContextLost()) throw Error(gl.getShaderInfoLog(h)); gl.attachShader(pr, h) }
    gl.linkProgram(pr); if (!gl.getProgramParameter(pr, gl.LINK_STATUS) && !gl.isContextLost()) throw Error(gl.getProgramInfoLog(pr))
    const u = {}; for (const n of ['R', 'occhio', 'ora', 'dietro', 'cornice', 'sfondo', 'figura', 'mappe']) u[n] = gl.getUniformLocation(pr, n)
    return { pr, u }
  }
  function forma() {
    // contorno arrotondato, due facce e un bordo smussato
    const giro = []; for (const [sx, sy, da] of [[1, 1, 0], [-1, 1, 1], [-1, -1, 2], [1, -1, 3]]) for (let i = 0; i <= 10; i++) { const a = (da + i / 10) * Math.PI / 2, n = [Math.cos(a), Math.sin(a)]; giro.push({ c: [sx * (.5 - TONDA), sy * (ALTA - TONDA)], n }) }
    const punto = (g, r, z, n) => [g.c[0] + g.n[0] * r, g.c[1] + g.n[1] * r, z, ...n], v = [], n = giro.length, z = SPESSA / 2, tri = (...t) => t.forEach(x => v.push(...x))
    for (const s of [1, -1]) for (let i = 0; i < n; i++) { const a = giro[i], b = giro[(i + 1) % n], q = [0, 0, s]; const t = [[0, 0, s * z, ...q], punto(a, TONDA - SMUSSO, s * z, q), punto(b, TONDA - SMUSSO, s * z, q)]; tri(...(s > 0 ? t : [t[0], t[2], t[1]])) }
    nTappo = n * 3
    const anelli = [[TONDA - SMUSSO, z, 0, 1], [TONDA, z - SMUSSO, 1, .25], [TONDA, SMUSSO - z, 1, -.25], [TONDA - SMUSSO, -z, 0, -1]]
    for (let k = 0; k < 3; k++) for (let i = 0; i < n; i++) { const f = (g, [r, zz, nn, nz]) => punto(g, r, zz, [g.n[0] * nn, g.n[1] * nn, nz]), a = giro[i], b = giro[(i + 1) % n], A = f(a, anelli[k]), B = f(b, anelli[k]), C = f(b, anelli[k + 1]), E = f(a, anelli[k + 1]); tri(A, E, C, A, C, B) }
    nBordo = n * 18
    gl.bindVertexArray(gl.createVertexArray()); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(v), gl.STATIC_DRAW)
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12)
  }
  // Le immagini di tutte le carte arrivano appena si apre il sito, una alla volta: qui restano compresse, e si aprono solo quelle che servono
  const riserva = new Map()
  function scarica(nome, calma) {
    let im = riserva.get(nome); if (im) return im
    im = new Image(); if (calma) im.fetchPriority = 'low'
    im.arrivo = new Promise(si => { im.onload = () => si(true); im.onerror = () => { guasto(im.src); riserva.delete(nome); si(false) } })
    const u = immagine(nome); if (lontano(u)) im.crossOrigin = 'anonymous'  // senza, la scheda grafica la rifiuta
    im.src = u; riserva.set(nome, im); return im
  }
  const foto = new Map()  // le ultime carte viste restano in memoria, le altre si liberano
  function prendi(nome) {
    let f = foto.get(nome); if (f) { foto.delete(nome); foto.set(nome, f); return f }
    f = { nome }; foto.set(nome, f)
    const im = scarica(nome)
    im.decode().then(() => {
      if (!gl || foto.get(nome) !== f) return
      const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true)
      const mip = !nome.startsWith('mappe'); gl.texImage2D(gl.TEXTURE_2D, 0, mip ? gl.RGBA : gl.R8, mip ? gl.RGBA : gl.RED, gl.UNSIGNED_BYTE, im)  // le mappe sono in grigio: un quarto della memoria
      if (mip) gl.generateMipmap(gl.TEXTURE_2D)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR)
      if (mip && aniso) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, 8)  // nitida anche di sbieco
      for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE)
      f.t = t; GL3.nuove++
    }).catch(() => { riserva.delete(nome); setTimeout(() => foto.get(nome) === f && foto.delete(nome), 1000) })  // tra un secondo si riprova
    for (const [k, x] of foto) { if (foto.size <= 14) break; if (k.endsWith('retro')) continue; if (x.t) gl.deleteTexture(x.t); foto.delete(k) }
    return f
  }
  function avvia() {
    gl = tela.getContext('webgl2', { alpha: true, antialias: true, depth: false, powerPreference: 'high-performance' }); if (!gl) return false
    try { faccia = compila(FRONTE); bordo = compila(BORDO); forma() } catch (e) { console.error('Carte 3D:', e.message); gl = null; return false }
    aniso = gl.getExtension('EXT_texture_filter_anisotropic'); gl.enable(gl.CULL_FACE); return true
  }
  tela.addEventListener('webglcontextlost', e => { e.preventDefault(); foto.clear() })
  tela.addEventListener('webglcontextrestored', () => { foto.clear(); avvia(); GL3.nuove++ })
  const nomi = c => c === 'retro' ? ['retro', 'mappe-retro'] : ['cornice-' + c, 'sfondo-' + c, 'figura-' + c, 'mappe-' + c]
  return {
    tela, nuove: 0, get attivo() { return gl === null ? (this.provato ??= avvia()) && !!gl : true },
    prepara(c) { if (this.attivo) for (const n of [...nomi('retro'), ...nomi(c)]) prendi(n) },
    pronta(c) { return !gl.isContextLost() && nomi(c).every(n => prendi(n).t) },
    async attendi(c, ms) { for (const fine = performance.now() + ms; this.attivo && !this.pronta(c) && performance.now() < fine;) await new Promise(r => setTimeout(r, 16)) },
    // chi ha acceso il risparmio dati scarica solo le carte che apre
    async riempi(carte) {
      if (navigator.connection?.saveData) return
      for (const n of this.attivo ? [...nomi('retro'), ...carte.flatMap(nomi)] : carte.map(c => 'carta-' + c)) if (!await scarica(n, true).arrivo) await new Promise(r => setTimeout(r, 3000))
    },
    disegna(c, ax, ay, ora) {
      if (gl.isContextLost()) return false
      const fr = Math.PI / 180, cx = Math.cos(ax * fr), sx = Math.sin(ax * fr), cy = Math.cos(ay * fr), sy = Math.sin(ay * fr)
      // stessa convenzione di rotateX(ax) rotateY(ay) in CSS, con y verso l'alto
      const M = [[cy, 0, sy], [-sx * sy, cx, sx * cy], [-cx * sy, -sx, cx * cy]], R = new Float32Array([M[0][0], M[1][0], M[2][0], M[0][1], M[1][1], M[2][1], M[0][2], M[1][2], M[2][2]]), occhio = [M[2][0] * D, M[2][1] * D, M[2][2] * D]
      const w = Math.round(tela.clientWidth * res), h = Math.round(tela.clientHeight * res); if (!w) return false
      if (tela.width !== w || tela.height !== h) { tela.width = w; tela.height = h }
      gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT)
      const usa = p => { gl.useProgram(p.pr); gl.uniformMatrix3fv(p.u.R, false, R); gl.uniform3fv(p.u.occhio, occhio); gl.uniform1f(p.u.ora, ora) }
      const lega = (p, nome, i, f) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, prendi(f).t || null); gl.uniform1i(p.u[nome], i) }
      usa(bordo); gl.drawArrays(gl.TRIANGLES, nTappo * 2, nBordo)
      usa(faccia)
      const davanti = occhio[2] > 0, chi = davanti ? c : 'retro'
      gl.uniform1f(faccia.u.dietro, chi === 'retro' ? 1 : 0)
      if (chi === 'retro') { lega(faccia, 'cornice', 0, 'retro'); lega(faccia, 'mappe', 3, 'mappe-retro') } else nomi(c).forEach((n, i) => lega(faccia, ['cornice', 'sfondo', 'figura', 'mappe'][i], i, n))
      gl.drawArrays(gl.TRIANGLES, davanti ? 0 : nTappo, nTappo)
      return true
    },
    // se il telefono fatica, meno punti ma sempre fluido
    misura(dt) { if (dt > 250) { tempi = []; return } tempi.push(dt); if (tempi.length < 45) return; const m = tempi.sort((a, b) => a - b)[22]; tempi = []; if (m > 26 && res > MINIMA) { res = Math.max(MINIMA, res * .85); this.nuove++ } }
  }
})()

// il retro fa da segnaposto finché le immagini non sono arrivate (e resta l'unica cosa visibile di una carta segreta)
const carta3d = (c, segreta) => `<div class="c3d" data-carta="${c}" ${segreta ? 'data-segreta' : ''}><i class="ombra"></i><div class="corpo"><img class="lato a" src="${immagine('mini-' + c)}" alt=""><img class="lato b" src="${immagine('mini-retro')}" alt=""></div></div>`

class Carta3D {
  static tutte = new Set()
  static monta(dove) {
    for (const c of this.tutte) if (!c.el.isConnected) this.tutte.delete(c)
    for (const el of dove.querySelectorAll('.c3d')) if (!el.c3) this.tutte.add(el.c3 = new Carta3D(el))
    if (!this.tutte.size) return
    this.mostra(performance.now())
    if (!this.gira) { this.gira = true; this.prima = 0; requestAnimationFrame(t => this.giro(t)) }
  }
  static di(dove) { return dove.querySelector('.c3d')?.c3 }
  static giro(t) {
    for (const c of this.tutte) if (!c.el.isConnected) this.tutte.delete(c)
    if (!this.tutte.size) { this.gira = false; return }
    // quando la carta respira soltanto bastano trenta immagini al secondo; appena la si tocca torna la fluidità piena
    const calma = ![...this.tutte].some(c => c.presa || Math.abs(c.vx) + Math.abs(c.vy) > 24)
    if (calma && t - this.prima < 30) return requestAnimationFrame(t => this.giro(t))
    const dt = t - (this.prima || t); this.prima = t
    for (const c of this.tutte) c.passo(t, Math.min(dt, 50) / 1000)
    if (this.mostra(t) && !calma) GL3.misura(dt)
    requestAnimationFrame(t => this.giro(t))
  }
  // disegna l'ultima carta aperta, e solo se qualcosa si è mosso
  static mostra(t) {
    const c = [...this.tutte].at(-1), a = Math.sin(c.x * Math.PI / 180), b = Math.cos(c.y * Math.PI / 180)
    c.ombra.style.transform = `translate(${(Math.sin(c.y * Math.PI / 180) * 4).toFixed(1)}%,${(5 + a * 5).toFixed(1)}%) scale(${(.25 + .75 * Math.abs(b)).toFixed(3)},${(1 - Math.abs(a) * .3).toFixed(3)})`
    const viva = GL3.attivo && GL3.pronta('retro') && (b <= 0 || GL3.pronta(c.carta)), attesa = !viva && c.aspetta(t, 2500)
    c.el.classList.toggle('attesa', attesa)
    if (!viva) {
      c.el.classList.add('sfuma'); if (c.el.classList.contains('viva')) { c.el.classList.remove('viva'); GL3.tela.remove() }
      c.corpo.style.transform = `rotateX(${c.x.toFixed(2)}deg) rotateY(${c.y.toFixed(2)}deg)`; return false
    }
    if (GL3.tela.parentNode !== c.el) { c.el.append(GL3.tela); c.vista = null }
    const v = `${c.x.toFixed(2)} ${c.y.toFixed(2)} ${GL3.nuove}`; if (v === c.vista) return false
    if (!GL3.disegna(c.carta, c.x, c.y, t / 1000)) return false
    c.vista = v; c.el.classList.add('viva'); return true
  }
  constructor(el) {
    this.el = el; this.ombra = el.firstElementChild; this.corpo = el.querySelector('.corpo'); this.carta = el.dataset.carta; this.segreta = 'segreta' in el.dataset
    this.x = 0; this.y = this.base = this.segreta ? 180 : 0; this.vx = this.vy = 0; this.tx = this.ty = 0; this.nata = performance.now()
    GL3.prepara(this.carta); if (!GL3.attivo && this.carta !== 'retro') this.corpo.firstElementChild.src = immagine('carta-' + this.carta)
    if (!this.segreta) {
      if (GL3.attivo && !GL3.pronta(this.carta)) { this.voltata = true; this.y = 180 }
      el.addEventListener('pointerdown', e => { if (this.voltata) return; el.setPointerCapture(e.pointerId); this.presa = [e.clientX, e.clientY]; this.quando = e.timeStamp; this.vx = this.vy = 0 })
      el.addEventListener('pointermove', e => {
        if (!this.presa) return
        const dx = e.clientX - this.presa[0], dy = e.clientY - this.presa[1], dt = Math.max(8, e.timeStamp - this.quando) / 1000; this.presa = [e.clientX, e.clientY]; this.quando = e.timeStamp
        const gy = dx * .55, gx = -dy * .4; this.y += gy; this.x = Math.max(-58, Math.min(58, this.x + gx)); this.vy += (gy / dt - this.vy) * .4; this.vx += (gx / dt - this.vx) * .4
      })
      const via = e => { if (this.presa && e.timeStamp - this.quando > 90) this.vx = this.vy = 0; this.presa = null }
      el.addEventListener('pointerup', e => { via(e); Carta3D.giroscopio() });  // iPhone chiede il permesso solo quando il dito si alza
      el.addEventListener('pointercancel', via)
    }
  }
  scopri(si) { this.base = si ? 0 : 180; this.tx = this.ty = 0; this.da = null }
  muovi(e) { this.da ??= [e.clientX, e.clientY]; const q = (v, m) => Math.max(-m, Math.min(m, v)); this.ty = q((e.clientX - this.da[0]) * .4, 50); this.tx = q(-(e.clientY - this.da[1]) * .3, 38) }
  // vero finché mancano le immagini in rilievo: una carta non pronta resta girata di dorso, mai piatta. Se non arrivano, dopo un po' si fa con quel che c'è
  aspetta(t, ms) {
    if (!GL3.attivo || GL3.pronta('retro') && GL3.pronta(this.carta)) { this.manca = 0; return false }
    this.manca ||= t; return t - this.manca < ms
  }
  // molle smorzate calcolate sul tempo vero: stesso movimento a 60 e a 120 Hz
  passo(t, dt) {
    if (this.presa || !dt) return
    const calmo = matchMedia('(prefers-reduced-motion:reduce)').matches, g = Carta3D.inclina || [0, 0], s = (t - this.nata) / 1000, onda = calmo || this.segreta && this.base === 0 ? 0 : this.segreta ? .45 : 1
    let my, mx, k, c
    if (this.segreta) { my = (this.base || !this.aspetta(t, 6000) ? this.base : 180) + this.ty; mx = this.tx; k = 130; c = 17 }
    else if (this.voltata) { my = 180; mx = 0; k = 34; c = 8.5; if (!this.aspetta(t, 6000)) { this.voltata = false; this.vy = -480; return } }  // eccola: si gira da sola
    else if (Math.abs(this.vy) > 75) { this.y += this.vy * dt; this.x += this.vx * dt; const f = Math.exp(-dt * 2.4); this.vy *= f; this.vx *= f; this.x *= Math.exp(-dt * 3); return }
    else { my = Math.round(this.y / 180) * 180 + g[0]; mx = g[1]; k = 34; c = 8.5 }  // si ferma su una delle due facce e respira piano
    my += onda * Math.sin(s * .9) * 11; mx += onda * Math.sin(s * .63 + 1) * 5
    for (let i = 0; i < 3; i++) { const h = dt / 3; this.vy += ((my - this.y) * k - this.vy * c) * h; this.vx += ((mx - this.x) * k - this.vx * c) * h; this.y += this.vy * h; this.x += this.vx * h }
  }
  static async giroscopio() {
    if (this.gyro || !window.DeviceOrientationEvent) return; this.gyro = true
    try { if (DeviceOrientationEvent.requestPermission && await DeviceOrientationEvent.requestPermission() !== 'granted') return } catch { return }
    let zero = null; const q = (v, m) => Math.max(-m, Math.min(m, v))
    addEventListener('deviceorientation', e => { if (e.gamma == null) return; zero ??= [e.gamma, e.beta]; zero[0] += (e.gamma - zero[0]) * .01; zero[1] += (e.beta - zero[1]) * .01; this.inclina = [q((e.gamma - zero[0]) * 1.1, 32), q(-(e.beta - zero[1]) * .9, 26)] })
  }
}
