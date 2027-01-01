'use strict'
// I riti della notte: ogni ruolo ha un medaglione vivo, dipinto dal telefono in WebGL. Nessuna immagine da scaricare.
// Tre momenti: attesa, scelta (compare chi si è toccato) ed esito, che parte da capo e racconta com'è andata.
const Rito = (() => {
  const VERTICI = `#version 300 es
  in vec2 a; out vec2 p; void main(){ p = a*1.5; gl_Position = vec4(a,0.,1.); }`
  // p: il medaglione ha raggio 1, la tela arriva a 1,5 per lasciare posto alla luce attorno
  const COMUNE = `#version 300 es
  precision highp float; in vec2 p; out vec4 o;
  uniform float t, sc, sv, es, un, qu, px, orlo; uniform vec2 dv; uniform sampler2D volto;   // tempo, scelta 0-1, secondi dall'esito, esito, branco d'accordo, quanti, un punto
  float caso(vec2 q){ q = fract(q*vec2(123.34,456.21)); q += dot(q,q+45.32); return fract(q.x*q.y); }
  float rum(vec2 q){ vec2 i = floor(q), f = fract(q); f = f*f*(3.-2.*f); return mix(mix(caso(i),caso(i+vec2(1,0)),f.x), mix(caso(i+vec2(0,1)),caso(i+vec2(1,1)),f.x), f.y); }
  float nube(vec2 q){ float v = 0., a = .54; for (int i=0;i<4;i++){ v += a*rum(q); q = mat2(1.6,1.2,-1.2,1.6)*q+3.1; a *= .5; } return v; }
  mat2 gira(float a){ float c = cos(a), s = sin(a); return mat2(c,-s,s,c); }
  float fra(float a, float b, float x){ return smoothstep(a,b,x); }
  float goccia(vec2 q, float k){ return exp(-dot(q,q)*k); }
  // il ritratto non si deforma mai: lo si copre, lo si scopre e gli si cambia la luce
  vec3 viso(vec2 q){ return texture(volto, vec2(.5+.5*q.x, .44-.40*q.y)).rgb; }
  `
  // anello d'oro a sbalzo, uguale per tutti: è la famiglia dei medaglioni delle carte
  const FINE = `
  void main(){
    float r = length(p); vec3 c = scena(p,r); float m = 1.-fra(1.-px,1.+px,r); vec3 col = c*m; float al = m;
    float d = (r-1.03)/.042, h = clamp(d,-1.,1.); vec2 n = p/max(r,.001)*h; float a = atan(p.y,p.x);
    float luce = .5+.5*dot(n,normalize(vec2(-.5,.85)));
    vec3 oro = mix(vec3(.26,.12,.03),vec3(1.,.78,.40),luce) + vec3(1.,.92,.70)*pow(.5+.5*sin(a*2.-t*.35+.8),14.)*.65*(1.-h*h);
    vec3 tinta = colore(); float vivo = max(max(tinta.r,tinta.g),tinta.b); oro = mix(oro, oro*.6+tinta*.5, clamp(vivo,0.,1.)*.6);
    float an = (1.-fra(1.-px/.042,1.+px/.042,abs(d)))*orlo; col = mix(col,oro,an); al = max(al,an);
    float f = (1.-fra(.0,px*1.6,abs(r-1.115)-.004))*.75*orlo; col = mix(col,vec3(.95,.72,.36),f); al = max(al,f);
    float perla = fract(a/6.28318*24.)-.5; float q = length(vec2(perla*6.28318/24.*1.115,r-1.115)); f = (1.-fra(.016-px,.016+px,q))*orlo; col = mix(col,vec3(1.,.84,.52),f); al = max(al,f);
    vec3 g = alone(p,r)*(1.-m)*fra(1.42,1.10,r)*.45; g *= 1.-an*.7; col += g; al = max(al,min(1.,max(max(g.r,g.g),g.b)));
    o = vec4(min(col,vec3(1.)),al);
  }`
  const NEUTRO = `vec3 colore(){ return vec3(0.); }`

  const SCENE = {
    // la sfera: si agita, lampeggia, poi brilla d'oro o si riempie di fumo e braci
    veggente: `
    float fin(){ return fra(1.25,2.0,sv); }
    vec3 colore(){ return fin()*(es>0. ? vec3(1.,.80,.36) : vec3(.95,.16,.08)); }
    vec3 alone(vec2 p, float r){ float su = fra(0.,1.3,sv), k = exp(-(r-1.)*6.5); vec3 b = mix(vec3(.30,.26,.78), colore(), fin()); float raggi = es>0. ? .65+.6*pow(.5+.5*sin(atan(p.y,p.x)*14.+t*.7),2.) : .8;
      return b*k*(.42+.22*sin(t*1.7)+.7*su*(1.-fin())+fin()*.75*raggi); }
    vec3 scena(vec2 p, float r){
      float z = sqrt(max(0.,1.-r*r)), su = fra(0.,1.35,sv), f = fin(), lampo = fra(1.05,1.4,sv)*(1.-fra(1.4,2.3,sv));
      vec2 q = gira(t*.17 + su*su*6. + (1.-r)*(1.1+su*2.4))*p*(1.35-.35*z);
      float n = nube(q*2.1+vec2(t*.05,0.)), m = nube(q*3.1+n*2.-vec2(0.,t*.07));
      vec3 c = mix(vec3(.02,.025,.11), vec3(.27,.13,.55), fra(.28,.85,m));
      c += vec3(.06,.44,.72)*pow(fra(.38,.95,n),2.) + vec3(.80,.36,.90)*pow(fra(.55,1.,m),3.)*.9;
      vec2 g = q*8., id = floor(g); float k = caso(id); c += step(.84,k)*fra(.13,0.,length(fract(g)-.5-(vec2(caso(id+3.),caso(id+7.))-.5)*.6))*(.5+.5*sin(t*2.3+k*40.))*vec3(1.,.95,.85);
      float vela = fra(.30,.74, m + (1.-sc)*.9 + .10*(1.-f) - f*.75 + su*(1.-f)*.45);
      vec3 luce = mix(vec3(.80,.78,1.10), es>0. ? vec3(1.10,1.02,.84) : vec3(.92,.62,.58), f);
      c = mix(c, viso(p/.88)*luce, sc*fra(.98,.62,r)*(1.-vela));
      if (es > 0.) { c = mix(c, c*vec3(1.12,.92,.58), f*fra(.45,.95,r)); float a = atan(p.y,p.x); c += f*vec3(1.,.80,.42)*(pow(.5+.5*sin(a*12.+t*.6+n*3.),3.)*fra(.45,1.,r)*.55 + fra(.62,1.,r)*.30);
        for (int i=0;i<9;i++){ float k = float(i), v = fract(t*.22+caso(vec2(k,2.))); vec2 b = vec2(cos(k*2.4),sin(k*2.4))*(.30+.62*v); c += f*vec3(1.,.90,.62)*goccia(p-b,1400.)*sin(v*3.14)*2.; } }
      else if (es < 0.) { float s = nube(p*2.4+vec2(0.,-t*.32)+n), v = nube(p*4.2-vec2(t*.05,t*.5)); c = mix(c, vec3(.022,.004,.012), f*fra(.34,.90,s+r*.56-.26)); c += f*vec3(1.,.20,.05)*pow(1.-abs(2.*v-1.),9.)*fra(.35,1.,r)*1.1; }
      float fr = pow(1.-z,2.6); c += fr*mix(vec3(.36,.46,1.),colore()+.02,f)*.85;
      c += .35*lampo*(es>0. ? vec3(1.,.90,.66) : vec3(.80,.14,.10))*(1.25-r*.7);
      vec2 w = gira(.55)*(p-vec2(-.44,.53)); c += vec3(.92,.95,1.)*fra(1.,.55,length(w/vec2(.24,.115)))*.42; c += vec3(1.,.60,.24)*goccia(p-vec2(.50,-.56),16.)*(.42+.10*sin(t*9.)*sin(t*5.3)); return c; }`,

    // il calderone visto dall'alto: il cuore si legge nella pozione, che si schiarisce o s'avvelena
    strega: `
    float fin(){ return fra(1.15,2.0,sv); }
    vec3 colore(){ return fin()*(es>0. ? vec3(1.,.74,.34) : vec3(.66,.20,.92)); }
    vec3 alone(vec2 p, float r){ float v = nube(p*2.+vec2(0.,-t*.55)); return mix(vec3(.20,.62,.16),colore(),fin())*exp(-(r-1.)*5.2)*(.30+v*.75+fra(0.,1.2,sv)*.25); }
    vec3 scena(vec2 p, float r){
      float su = fra(0.,1.2,sv), f = fin(), lampo = fra(.95,1.25,sv)*(1.-fra(1.25,2.1,sv));
      vec2 q = gira(-t*.24-su*su*5.-(1.-r)*(1.7+su))*p; float n = nube(q*2.3+t*.03), m = nube(q*3.8+n*2.3+t*.10);
      vec3 a1 = vec3(.012,.07,.03), a2 = vec3(.12,.50,.13), a3 = vec3(.72,1.,.34);
      a1 = mix(a1, es>0. ? vec3(.26,.10,.03) : vec3(.030,.004,.055), f); a2 = mix(a2, es>0. ? vec3(.86,.50,.18) : vec3(.27,.05,.42), f); a3 = mix(a3, es>0. ? vec3(1.,.93,.66) : vec3(.86,.30,.86), f);
      vec3 c = mix(a1,a2,fra(.30,.78,m)); c = mix(c,a3,pow(fra(.55,.98,m),2.)*.8);
      float vela = fra(.34,.76, m*.9 + (1.-sc)*.9 + su*(1.-f)*.5 - f*.42 + .06);
      c = mix(c, viso(p/.88)*mix(vec3(.80,1.04,.78), es>0. ? vec3(1.10,.98,.82) : vec3(.70,.50,.86), f), sc*fra(.96,.58,r)*(1.-vela));
      for (int i=0;i<9;i++){ float k = float(i), v = t*(.26+.12*caso(vec2(k,5.)))+k*.37, giro = floor(v); v = fract(v); vec2 s = vec2(caso(vec2(k,giro)),caso(vec2(giro,k+9.))); float g = 6.283*s.x, rr = .20+.62*sqrt(s.y);
        vec2 d = p-vec2(cos(g),sin(g))*rr; float R = (.035+.085*s.x)*pow(v,.55), l = length(d), vivo = 1.-fra(.86,.94,v); c = mix(c, c*1.25+a3*.10, (1.-fra(R-px,R+px,l))*vivo*.8);
        c += a3*(fra(.020,0.,abs(l-R))*.60*vivo + goccia(d-vec2(-R,R)*.38,2600.)*.9*vivo + fra(.018,0.,abs(l-R-(v-.9)*1.6))*step(.9,v)*(1.-v)*5.); }
      c += vec3(.55,.66,.52)*pow(nube(p*1.8+vec2(t*.05,-t*.22)),2.5)*.30*(1.-f*.6); c += .35*lampo*mix(vec3(.8,.3,1.),vec3(1.,.92,.7),step(0.,es))*(1.-r*.55);
      if (es>0.) for (int i=0;i<7;i++){ float k = float(i), v = fract(t*.3+caso(vec2(k,2.))); c += f*vec3(1.,.95,.75)*goccia(p-vec2(cos(k*2.4),sin(k*2.4))*(.35+.5*caso(vec2(k,3.))),1300.)*sin(v*3.14)*1.8; }
      c *= 1.-.72*fra(.80,1.,r); c += vec3(.35,.38,.42)*fra(.035,0.,abs(r-.955))*(.35+.65*fra(-.4,.9,dot(p,vec2(-.5,.8))))*.6; return c; }`,

    // la candela del medium: dalla nebbia esce il volto di chi è bruciato, che poi si schiarisce o si riempie di brace
    medium: `
    float fin(){ return fra(1.15,2.0,sv); }
    vec3 colore(){ return fin()*(es>0. ? vec3(.46,.80,1.) : vec3(.95,.15,.07)); }
    vec3 alone(vec2 p, float r){ float v = nube(p*2.1+vec2(0.,-t*.5)); return mix(vec3(.14,.34,.60),colore(),fin())*exp(-(r-1.)*5.2)*(.28+v*.8+fra(0.,1.2,sv)*.3); }
    vec3 scena(vec2 p, float r){
      float su = fra(0.,1.25,sv), f = fin(), lampo = fra(1.0,1.3,sv)*(1.-fra(1.3,2.2,sv));
      vec2 q = vec2(p.x*(1.55-.40*p.y)+.20*sin(p.y*3.1+t*.6), p.y*1.15-t*.22-su*su*.8); float n = nube(q*1.9), m = nube(q*3.3+n*2.1+vec2(t*.05,-t*.15));
      vec3 a2 = mix(vec3(.10,.26,.45), es>0. ? vec3(.20,.42,.62) : vec3(.42,.05,.03), f), a3 = mix(vec3(.64,.88,1.), es>0. ? vec3(.86,.97,1.) : vec3(1.,.42,.12), f);
      vec3 c = mix(vec3(.010,.020,.058),a2,fra(.30,.80,m)); c = mix(c,a3,pow(fra(.56,.98,m),2.)*.75);
      float vela = fra(.32,.76, m*.95+(1.-sc)*.9+su*(1.-f)*.40-f*.42+.05); vec3 v = viso(p/.88); float l = dot(v,vec3(.30,.59,.11));
      vec3 spirito = mix(vec3(.02,.06,.15),vec3(.78,.95,1.10),pow(l,.85)), brace = mix(vec3(.10,.01,.02),vec3(1.05,.62,.46),l);
      c = mix(c, mix(spirito, es>0. ? v*vec3(.96,1.02,1.08) : brace, f*.75), sc*fra(.98,.58,r)*(1.-vela));
      if (es < 0.) { float k = nube(p*3.8-vec2(t*.05,t*.55)); c = mix(c, vec3(.05,.004,.010), f*fra(.45,1.,r+k*.25-.12)); c += f*vec3(1.,.24,.05)*pow(1.-abs(2.*k-1.),9.)*fra(.40,1.,r)*1.1; }
      else if (es > 0.) c += f*vec3(.50,.82,1.)*fra(.55,1.,r)*.38;
      for (int i=0;i<8;i++){ float k = float(i), u = fract(t*(.13+.07*caso(vec2(k,4.)))+k*.29); vec2 b = vec2(sin(t*.5+k*2.3)*.18+(caso(vec2(k,8.))-.5)*1.1*u, -.62+1.5*u); c += a3*(goccia(p-b,900.)*1.2+goccia(p-b,60.)*.16)*sin(u*3.14)*(1.-f*fra(1.,.45,r)); }
      vec2 b = p-vec2(.02*sin(t*5.3)*sin(t*2.1),-.72); float fl = length(vec2(b.x*3.2,b.y*(b.y>0. ? 1.05 : 2.8))), tr = .86+.14*sin(t*11.)*sin(t*4.3); vec3 fu = mix(vec3(.42,.74,1.), es>0. ? vec3(.80,.94,1.) : vec3(1.,.36,.10), f);
      c += fu*(fra(.21,.02,fl)*1.3+goccia(b,8.)*.42*tr)+vec3(1.)*fra(.10,.0,fl)*.6; c += .30*lampo*fu*(1.25-r*.7); return c*(1.-.35*fra(.78,1.02,r)); }`,

    // il branco nel buio: un paio d'occhi per lupo, che s'arrossano man mano che si è d'accordo; poi tre artigli di luce
    lupo: `
    vec3 colore(){ return vec3(.92,.16,.07)*max(fra(.85,1.1,sv)*.85, un*.35*sc); }
    vec3 alone(vec2 p, float r){ return vec3(.86,.13,.06)*exp(-(r-1.)*5.5)*(.16+.30*sc+.12*sin(t*1.3)+1.1*fra(.85,1.05,sv)*(1.-.55*fra(1.2,2.6,sv))); }
    vec2 occhi(vec2 q, float s, float apri){ vec2 g = vec2(0.); for (float l=-1.; l<2.; l+=2.) { vec2 e = (q-vec2(l*.62*s*1.7,0.))/s; e = gira(-l*.34)*e; e.y /= max(apri,.05);
        float d = max(length(e-vec2(0.,.62)),length(e+vec2(0.,.62)))-1.18; float dentro = fra(.05,-.05,d), pup = fra(.10,.24,length(e*vec2(1.9,.55))); g.x += dentro*pup*apri; g.y += exp(-max(d,0.)*2.2)*apri; } return g; }
    vec3 scena(vec2 p, float r){
      float n = nube(p*1.8+vec2(t*.07,-t*.03)), m = nube(p*3.0+n*1.7+vec2(-t*.05,t*.02)), buio = fra(.10,.80,sv);
      vec3 c = mix(vec3(.012,.018,.05), vec3(.17,.07,.10), fra(.30,.95,m)); c += vec3(.22,.28,.44)*goccia(p-vec2(.30,.62),3.2)*(.35+.5*n)*(1.-sc);
      float mo = length(p-vec2(.34,.56)); c = mix(c, vec3(.98,.86,.62)*(.72+.35*nube(p*6.)), (1.-fra(.17-px,.17+px,mo))*(1.-sc)*fra(.25,.62,1.-m*.55));
      vec3 f = viso(p/.92)*mix(vec3(.92,.86,.90),vec3(1.02,.70,.62),un); c = mix(c, f, sc*(1.-buio)*fra(1.02,.60,r+(m-.5)*.35)); c *= 1.-.30*sc*fra(-.15,-.95,p.y)*(1.-buio);
      c = mix(c, vec3(.028,.006,.012)+vec3(.20,.02,.02)*pow(m,2.), buio*.94);
      for (int i=0;i<6;i++){ float k = float(i); if (k >= qu) break; float u = qu>1. ? k/(qu-1.)*2.-1. : 0., s = mix(.135, .085, sc)*(qu>3. ? .82 : 1.);
        vec2 qui = mix(vec2(u*.52*min(1.,qu*.42), -.10-.20*cos(u*2.4)+.16*sin(k*2.)), vec2(sin(u*.88)*.80,-cos(u*.88)*.80), sc); qui = mix(qui, vec2(u*.55,-.08-.12*cos(k*2.6)), buio);
        float b = fract(t*.19+caso(vec2(k,4.))), apri = 1.-fra(.0,.012,b)*(1.-fra(.018,.032,b)); vec2 e = occhi(p-qui, s*(1.+.5*buio), apri*mix(1.,.62,un)*(1.-fra(1.0,1.2,sv)));
        vec3 ti = mix(vec3(1.,.70,.20), vec3(1.,.17,.07), max(step(k+.5,un*qu),buio)); c += ti*(e.x*1.25+e.y*.26); }
      float viva = fra(.84,.90,sv), resta = 1.-.62*fra(1.1,2.8,sv);
      if (viva > 0.) for (int i=0;i<3;i++){ float k = float(i)-1.; vec2 q = gira(.62)*p; q.x -= k*.40+.10*q.y*q.y*(k+.4); float fronte = mix(1.2,-1.2,fra(.86+.05*k,1.14+.05*k,sv)), len = .92-.16*abs(k), v = q.y/len;
        float w = .055*sqrt(max(0.,1.-v*v))*(.75+.25*sin(q.y*9.+k)); float taglio = fra(fronte-.10,fronte+.02,q.y)*fra(1.,.80,abs(v)); c = mix(c, vec3(1.,.38,.10), fra(w+px*2.,w*.35,abs(q.x))*taglio*resta); c += vec3(1.,.88,.62)*fra(w*.55,0.,abs(q.x))*taglio*resta*(1.-fra(1.1,2.2,sv)*.6); c += vec3(.95,.13,.04)*exp(-abs(q.x)*8.)*taglio*.50*resta; }
      return c + vec3(1.,.45,.25)*fra(.86,.95,sv)*(1.-fra(.95,1.45,sv))*.12; }`,

    // il gufo: due occhi che seguono la persona scelta; si chiudono, e su di lei resta il marchio
    gufo: `
    vec3 colore(){ return vec3(1.,.55,.10)*fra(1.15,1.5,sv)*.8; }
    vec3 alone(vec2 p, float r){ return vec3(.95,.50,.12)*exp(-(r-1.)*6.)*(.20+.16*sc+.95*fra(1.1,1.35,sv)*(1.-.55*fra(1.5,2.8,sv))); }
    vec3 scena(vec2 p, float r){
      float lato = p.x<0. ? -1. : 1., b = fract(t*.17); vec2 q = p-vec2(lato*.415,.10); float d = length(q), a = atan(q.y,q.x*lato);
      float apri = (1.-fra(0.,.016,b)*(1.-fra(.03,.055,b)))*(1.-fra(0.,.32,sv));
      // piume: raggi attorno agli occhi, a strati
      float str = d*6.5-.35*sin(a*3.), pia = fract(str), fil = .5+.5*sin(a*mix(30.,54.,fra(.3,.9,d))+floor(str)*2.4+rum(p*9.)*2.);
      vec3 c = mix(vec3(.17,.10,.055), vec3(.64,.46,.27), fil*.55+.30*nube(p*5.)); c *= .52+.62*fra(0.,.75,pia); c = mix(c, vec3(.93,.83,.66)*(.60+.40*fil), fra(.74,.36,d)*.72);
      float ciglio = p.y-.10-.30-.42*abs(p.x)+.10*sin(p.x*6.); c = mix(c, vec3(.13,.075,.045)*(.6+.9*fil), fra(-.05,.12,ciglio)); c *= 1.-.65*fra(.62,1.02,r);
      vec2 bk = p-vec2(0.,-.30); float be = max(abs(bk.x)*2.1+bk.y*.55-.13, -bk.y-.27); c = mix(c, mix(vec3(.34,.24,.15),vec3(.96,.80,.52),fra(.09,-.06,bk.x+.03)), fra(.012,-.012,be));
      // iride dorata, pupilla che si allarga quando ha scelto
      float R = .305; vec2 pu = q-dv*vec2(.085,.075); float dp = length(pu), fibre = .5+.5*sin(atan(pu.y,pu.x)*38.+rum(pu*22.)*4.), rp = .125+.050*sc+.010*sin(t*1.1);
      vec3 ir = mix(vec3(1.,.80,.25),vec3(.86,.36,.05),fra(.12,.30,dp))*(.68+.45*fibre*fra(.10,.24,dp)); ir *= 1.-.55*fra(.05,.32,q.y+.08); ir = mix(ir,vec3(.010,.008,.018),fra(rp+px,rp-px*2.,dp)); ir += vec3(1.,.98,.92)*(goccia(q-vec2(-.085,.115),420.)*1.2+goccia(q-vec2(.075,-.09),900.)*.4);
      float palp = q.y-R*(2.*apri-1.)-.12*(1.-q.x*q.x/(R*R))*(1.-apri); vec3 lid = mix(vec3(.30,.19,.11),vec3(.70,.52,.32),fil*.4+.3+q.y)*(.75+.4*fra(R,0.,d));
      vec3 oc = mix(ir, lid, fra(-px,px*2.,palp)); c = mix(c, vec3(.05,.03,.02), fra(R+.045,R+.012,d)); c = mix(c, oc, fra(R+px,R-px,d));
      // il volto e il marchio
      float em = fra(.45,1.05,sv), se = fra(1.05,1.30,sv), g = fra(1.05,1.12,sv)*(1.-fra(1.12,1.9,sv)); vec3 f = viso(p/.92)*mix(vec3(.70,.64,.70),vec3(1.05,.84,.62),se); float bordo = r+(fil-.5)*.10;
      c = mix(c, f, em*fra(.99,.80,bordo)*step(.001,sc)); float ang = atan(p.y,p.x)-t*.25, runa = step(.42,caso(vec2(floor(ang/6.28318*36.),3.)))*fra(.030,.018,abs(r-.875))*step(.16,fract(ang/6.28318*36.)); runa = max(runa, fra(.010+px,.010,abs(r-.925))); runa = max(runa, fra(.007+px,.007,abs(r-.825)));
      float acc = fra(1.05,1.35,sv-.06*sin(ang)); c = mix(c, c*.45, se*fra(.79,.84,r)*.8); c += vec3(1.,.62,.16)*runa*acc*(1.15+.25*sin(t*3.)); c += vec3(1.,.42,.06)*exp(-abs(r-.875)*17.)*acc*.45; return c + vec3(1.,.72,.34)*g*.3*(1.1-r*.6); }`,

    // il cavaliere: abbassa lo scudo su chi sceglie, poi lo rialza davanti a quella porta e il sole d'oro si accende
    cavaliere: `
    vec3 colore(){ return vec3(1.,.78,.38)*fra(.80,1.35,sv)*.75; }
    vec3 alone(vec2 p, float r){ float su = fra(.80,1.35,sv), a = atan(p.y,p.x); return mix(vec3(.26,.40,.80),vec3(1.,.74,.32),su)*exp(-(r-1.)*5.5)*(.26+.08*sin(t*1.4)+su*(.55+.35*pow(.5+.5*sin(a*12.),2.))); }
    float fianco(float y){ float k = clamp((.16-y)/1.00,0.,1.); return .66*sqrt(max(0.,1.-pow(k,2.1))); }   // quanto è largo lo scudo a quell'altezza
    vec3 scena(vec2 p, float r){
      float alza = fra(.10,.80,sv), colpo = fra(.76,.82,sv)*(1.-fra(.82,1.7,sv)), acceso = fra(.80,1.45,sv), fiamma = .82+.10*sin(t*8.1)*sin(t*5.7)+.06*sin(t*13.);
      // il muro di notte, con la luce delle torce
      vec2 m = p*vec2(2.6,4.6); m.x += .5*step(.5,fract(floor(m.y)*.5)); vec2 pietra = abs(fract(m)-.5); float giunto = fra(.44,.5,max(pietra.x,pietra.y)), gr = nube(p*7.)+.35*caso(floor(m));
      vec3 c = mix(vec3(.045,.060,.125), vec3(.17,.19,.29), gr*.75)*(1.-.6*giunto); c += vec3(1.,.52,.16)*(goccia(p-vec2(-.86,.34),3.2)+goccia(p-vec2(.86,.34),3.2))*.55*fiamma;
      c = mix(c, viso(p/.92)*mix(vec3(.86,.90,1.06),vec3(1.08,.95,.78),fiamma*.8), sc*fra(.99,.72,r));
      // lo scudo
      vec2 q = p-vec2(0., -1.22*sc*(1.-alza)-.02+.012*sin(t*1.1)*(1.-alza)); q /= mix(1.,1.16,alza)-.05*colpo;
      float cima = .66-.07*pow(abs(q.x)/.66,2.)+.07*goccia(vec2(q.x,0.),60.), d = max((abs(q.x)-fianco(q.y))*.85, q.y-cima), e = px*1.2;
      c *= 1.-.62*fra(.17,.0,d)*step(0.,d);   // la sua ombra
      float lato = q.x<0. ? -1. : 1., spaz = .5+.5*sin(q.y*190.+nube(q*9.)*7.), lama = q.x*.9+q.y*.55-.10+.55*sin(t*.5), rif = exp(-lama*lama*9.);
      vec3 acc = mix(vec3(.09,.11,.19), vec3(.52,.58,.70), .36+.34*q.y-.22*lato*min(1.,abs(q.x)*9.)+.05*spaz); acc += vec3(.72,.80,.95)*rif*.34; acc *= .86+.24*nube(q*3.+4.); acc += vec3(1.,.55,.20)*fra(.25,.66,abs(q.x))*.20*fiamma;
      acc *= 1.-.35*fra(.014,0.,abs(q.x))*step(.25,length(q-vec2(0.,.10)));   // la costola in mezzo
      // il sole sbalzato
      vec2 w = q-vec2(0.,.10); float ds = length(w), an = atan(w.y,w.x), dente = abs(fract(an/6.28318*12.)-.5)*2., raggio = mix(.24,.44,dente*(.72+.28*step(.5,fract(an/6.28318*6.+.25)))), sole = fra(e*2.,-e*2.,ds-raggio), disco = fra(e,-e,ds-.185), gola = fra(.022,.010,abs(ds-.215));
      float luce = .55+.45*dot(w/max(ds,.001),normalize(vec2(-.5,.85))); vec3 oro = mix(vec3(.36,.18,.04),vec3(1.,.80,.42),luce*.75+.25*dente); oro = mix(oro, mix(vec3(.62,.36,.10),vec3(1.,.88,.56),.5+.9*w.y+.5*rif), disco); oro *= 1.-.55*gola;
      acc *= 1.-.45*fra(.05,0.,ds-raggio)*(1.-sole); acc = mix(acc, oro, max(sole,disco)); acc += vec3(1.,.74,.30)*acceso*(sole*(.20+.16*luce)+goccia(w,5.)*.50*(.88+.12*sin(t*2.2)));
      // bordo d'oro con le borchie
      float bo = fra(-.085-e,-.085+e,d); vec3 og = mix(vec3(.34,.17,.04),vec3(1.,.80,.44),fra(-.085,-.02,d)*fra(.012,-.03,d)+.25*rif); float passo = q.y*7.5, bor = goccia(vec2(d+.045,(fract(passo)-.5)/7.5),2600.)*step(q.y,cima-.10); og = mix(og,vec3(1.,.93,.72),bor); acc = mix(acc,og,bo); acc *= 1.-.55*fra(.014,0.,abs(d+.088));
      c = mix(c, acc, fra(e,-e,d)); c *= 1.-.50*fra(.70,1.02,r);
      float on = fra(.80,1.7,sv); c += vec3(1.,.82,.48)*(fra(.045,0.,abs(r-on*.98))*(1.-on)*step(.80,sv)*.8 + colpo*.22*(1.15-r*.6));
      for (int i=0;i<10;i++){ float k = float(i), v = fract(t*.15+caso(vec2(k,6.))), a = k*2.4+t*.2; c += vec3(1.,.84,.50)*goccia(p-vec2(cos(a),sin(a))*(.35+.55*v),1500.)*sin(v*3.14)*acceso*1.8; } return c; }`,

    // il cacciatore: il bosco, il mirino che si stringe e il dardo che parte quando la figura è già svanita nel buio
    cacciatore: `
    vec3 colore(){ return vec3(.95,.62,.24)*fra(.78,.86,sv)*(1.-.6*fra(.9,2.2,sv))*step(.5,es*es); }
    vec3 alone(vec2 p, float r){ float c = fra(.76,.84,sv)*(1.-fra(.84,1.9,sv))*step(.5,es*es); return vec3(.18,.42,.34)*exp(-(r-1.)*6.)*(.42+.25*sc)+vec3(1.,.66,.28)*c*exp(-(r-1.)*4.)*.95; }
    vec3 scena(vec2 p, float r){
      float spara = step(.5,es*es), S = spara>.5 ? sv : 0., posa = spara<.5 ? fra(0.,1.1,sv) : 0., buio = fra(.05,.55,S), urto = fra(.78,.82,S), n = nube(p*vec2(1.5,2.2)+vec2(t*.05,0.));
      vec3 c = mix(vec3(.018,.055,.075), vec3(.13,.27,.30), fra(-.9,.8,p.y)*.7+n*.3); c += vec3(.55,.66,.62)*goccia(p-vec2(-.34,.50),2.6)*.45; c = mix(c, vec3(.95,.92,.78), (1.-fra(.13-px,.13+px,length(p-vec2(-.34,.50))))*.92);
      for (int s=0;s<3;s++){ float k = float(s), q = p.x*(3.2-k*.8)+k*3.7+.10*sin(p.y*2.+k), id = floor(q), w = .16+.16*caso(vec2(id,k)), tr = fra(w+.03,w,abs(fract(q)-.5)-.02*sin(p.y*7.+id)); float ch = fra(.15,.75,p.y+.35*nube(vec2(p.x*5.,p.y*4.+k*9.))-.12-k*.05);
        c = mix(c, mix(vec3(.055,.125,.135),vec3(.006,.018,.026),k*.5), max(tr,ch*.9)); c += vec3(.14,.24,.24)*fra(.5,.95,nube(p*vec2(1.3,3.)+vec2(t*.06*(k+1.),k*4.)))*.22*fra(.4,-.8,p.y); }
      vec3 f = viso(p/.92)*vec3(.88,.96,.92); c = mix(c, f, sc*(1.-buio)*fra(.99,.66,r)); c = mix(c, vec3(.010,.022,.028)+c*.18, buio*.9*(1.-fra(1.6,2.6,S)*.3));
      // mirino: cerchi e tacche che si chiudono sul bersaglio
      float st = sc*(1.-urto), ri = mix(1.05,.84,st)-.10*fra(.2,.7,S), gi = atan(p.y,p.x)+(1.-st)*1.2+t*.05, vis = max(sc*(1.-urto),0.)*.95; float ce = fra(.012+px,.012-px,abs(r-ri)); ce = max(ce, fra(.007+px,.007-px,abs(r-ri+.09))*step(.25,fract(gi/6.28318*16.))); ce = max(ce, fra(.016,.010,abs(sin(gi*2.))*r*.5)*fra(ri-.22,ri-.20,r)*fra(ri+.01,ri-.01,r)); c = mix(c, vec3(1.,.80,.44), ce*vis);
      // balestra dal basso: l'arco si tende con la scelta
      float te = mix(.10,.27,sc)*(1.-fra(.52,.56,S))*(1.-posa*.35)+.02*sin(t*2.)*sc*(1.-spara), y0 = mix(-.56,-.80,sc*(1.-fra(.9,1.8,S)))-.10*posa-.40*fra(.62,1.0,S)*(1.-fra(1.2,2.0,S)); vec2 q = p-vec2(0.,y0); float arco = q.y+.42*q.x*q.x*(1.+te*1.6)-.06; float inA = step(abs(q.x),.62);
      vec3 legno = mix(vec3(.24,.12,.05),vec3(.78,.50,.24),.5+.5*sin(q.y*60.+q.x*8.)); c = mix(c, legno, fra(.036,.026,abs(arco))*inA); c = mix(c, vec3(1.,.82,.48), fra(.012,.004,abs(arco-.026))*inA*.8);
      float cx = .62, cy = -.42*.3844*(1.+te*1.6)+.06, u = abs(q.x)/cx, corda = q.y-mix(cy-te,cy,u); c = mix(c, vec3(.96,.90,.76), fra(.010+px,.006,abs(corda))*step(u,1.)); c = mix(c, legno*.8, fra(.052,.044,abs(q.x))*fra(.05,.03,q.y));
      // il dardo
      float va = fra(.54,.80,S), py = mix(y0-te+.10,0.,va*va), sca = mix(mix(1.,.78,sc),.34,va), qx = p.x/sca, qy = (p.y-py)/sca; float as = fra(.018,.010,abs(qx))*step(abs(qy-.12),.30), pu = fra(.010,-.004,abs(qx)+(qy-.52)*.42)*step(.40,qy), al = step(abs(qy+.13),.06)*fra(.055,.045,abs(qx)+(qy+.13)*.3); float dar = max(max(as,pu),al)*(1.-urto);
      c = mix(c, mix(vec3(.85,.62,.34),vec3(1.,.96,.86),pu), dar); c += vec3(1.,.84,.52)*exp(-abs(p.x)*26.)*fra(-1.,0.,p.y)*step(p.y,py)*va*(1.-fra(.80,1.15,S))*.9;
      float on = fra(.80,1.7,S), gu = fra(.035,0.,abs(r-on*.95))*(1.-on)*urto; c += vec3(1.,.80,.46)*(gu*.8+goccia(p,16.)*.55*urto*(1.-fra(.80,1.5,S))*2.2);
      if (urto > 0.) for (int i=0;i<12;i++){ float k = float(i), an = k*.55+caso(vec2(k,1.)), v = (S-.80)*(.7+.8*caso(vec2(k,2.))); vec2 b = gira(-an)*p-vec2(v,0.); c += vec3(1.,.72,.34)*fra(.055,0.,abs(b.x))*fra(.012,0.,abs(b.y))*(1.-fra(.4,1.,v))*1.3; }
      return c*(1.-.45*fra(.70,1.02,r)); }`,

    // i massoni: la geometria si traccia da sola e in mezzo appare il compagno
    massone: `
    vec3 colore(){ return vec3(1.,.78,.40)*fra(.9,1.6,sv)*.5; }
    vec3 alone(vec2 p, float r){ return vec3(.90,.66,.30)*exp(-(r-1.)*6.)*(.26+.08*sin(t*1.3)+.5*fra(.8,1.3,sv)*(1.-.4*fra(1.3,2.6,sv))); }
    float linea(vec2 q, vec2 a, vec2 b, float quanto){ vec2 v = b-a, w = q-a; float h = clamp(dot(w,v)/dot(v,v),0.,quanto); return length(w-v*h); }
    vec3 scena(vec2 p, float r){
      float S = sv<0. ? 9. : sv, n = nube(p*2.2+t*.04); vec3 c = mix(vec3(.018,.030,.085), vec3(.075,.125,.270), n*.8+.25*p.y); vec2 gg = abs(fract(p*7.)-.5); c += vec3(.16,.24,.42)*fra(.485,.5,max(gg.x,gg.y))*.35;
      float w = .0065, s = 0., tr = fra(0.,1.1,S)*.999+.001; vec2 q = gira(t*.05)*p; float an = (atan(q.y,q.x)+3.14159)/6.28318;
      s = max(s, fra(w+px,w-px*.5,abs(r-.90))*step(an,tr)); s = max(s, fra(w+px,w-px*.5,abs(r-.62))*step(1.-an,tr)); s = max(s, fra(w*.7+px,w*.4,abs(r-.94))*step(.5,fract(an*48.))*step(an,tr));
      for (int i=0;i<8;i++){ float k = float(i)*.7854; vec2 a = vec2(cos(k),sin(k)); s = max(s, fra(w*.6+px,w*.2,linea(q,a*.62,a*.90,tr))*.55); s = max(s, fra(.026,.018,length(q-a*.90))*fra(.05,.5,S-float(i)*.06)); }
      // squadra e compasso, tracciati a doppia linea come su una tavola da disegno
      float cq = 1., v1 = fra(.10,.70,S)*.999+.001, v2 = fra(.45,1.05,S)*.999+.001;
      for (float l=-1.; l<2.; l+=2.) { cq = min(cq, abs(linea(p,vec2(0.,-.60),vec2(l*.54,-.06),v1)-.034)); cq = min(cq, abs(linea(p,vec2(0.,.60),vec2(l*.42,-.42),v2)-.026)); }
      cq = min(cq, abs(length(p-vec2(0.,.62))-.055)); s = max(s, fra(w+px,w-px*.5,cq)); s = max(s, fra(w*.8+px,w*.3,abs(length(p-vec2(0.,.60))-.62))*step(abs(p.x),.26)*step(p.y,.2)*.6*v2);
      float scorre = .72+.45*pow(.5+.5*sin(an*12.566-t*1.4),6.); c += vec3(1.,.76,.36)*s*scorre + vec3(.95,.55,.18)*goccia(p,2.2)*.20*(.8+.2*sin(t*1.7));
      float f = fra(.95,1.6,S)*sc*step(0.,sv); c = mix(c, viso(p/.62)*vec3(1.04,.97,.86), f*(1.-fra(.60-px,.60+px,r))); c = mix(c, mix(vec3(.40,.20,.05),vec3(1.,.84,.48),.5+.5*dot(p/max(r,.01),vec2(-.5,.8))), fra(.020+px,.020-px,abs(r-.615))*f);
      c += vec3(1.,.90,.66)*fra(.88,1.05,S)*(1.-fra(1.05,1.8,S))*(.40-r*.34); return c*(1.-.35*fra(.8,1.02,r)); }`,

    // la luna: uguale per tutti, quando si gioca tutti insieme e il telefono non deve tradire il ruolo
    luna: NEUTRO + `
    vec3 alone(vec2 p, float r){ return vec3(1.,.86,.58)*exp(-(r-1.)*6.)*(.34+.05*sin(t)+.12*sc); }
    vec3 scena(vec2 p, float r){ float z = sqrt(max(0.,1.-r*r)); vec2 u = p/(.55+z*.6)+vec2(t*.012,0.); float m = fra(.42,.66,nube(u*1.7+vec2(5.2,2.1))), g = nube(u*8.); vec3 c = vec3(1.,.93,.76)*(.62+.42*z)*(1.-m*.34)*(.84+.30*g);
      for (int i=0;i<9;i++){ float k = float(i); vec2 q = u-vec2(caso(vec2(k,1.)),caso(vec2(k,2.)))*2.2+1.1; float R = .05+.11*caso(vec2(k,3.)); float d = length(q)/R; c *= 1.-.16*fra(1.,.8,d); c += vec3(.20,.18,.13)*fra(.14,0.,abs(d-1.))*fra(-.3,.8,dot(q/R,vec2(.6,-.6)))*.9; }
      return mix(c, viso(p/.92)*vec3(1.02,.98,.90), sc*fra(1.0,.66,r+(m-.5)*.12)); }`,

    // chi non ha poteri sogna: il grano, le fiamme, il caleidoscopio, la ruota
    contadino: NEUTRO + `
    vec3 alone(vec2 p, float r){ return vec3(.95,.66,.26)*exp(-(r-1.)*6.)*(.30+.06*sin(t)); }
    vec3 scena(vec2 p, float r){ float n = nube(p*1.6+vec2(t*.03,0.)); vec3 c = mix(vec3(.19,.12,.24),vec3(.022,.045,.13),fra(-.5,.7,p.y)); c += vec3(.90,.46,.18)*exp(-pow((p.y+.18)*3.2,2.))*.55*(.7+.5*n);
      float mo = length(p-vec2(.36,.48)); c = mix(c, vec3(1.,.93,.74)*(.82+.25*nube(p*7.)), 1.-fra(.17-px,.17+px,mo)); c += vec3(1.,.86,.56)*exp(-max(mo-.17,0.)*7.)*.20; vec2 g = p*7.; vec2 id = floor(g); c += step(.86,caso(id))*fra(.07,0.,length(fract(g)-.5))*step(.05,p.y)*.7;
      for (int s=0;s<3;s++){ float k = float(s), den = 13.-k*3.2, x = p.x*den+k*5.3+sin(t*.9+p.x*2.+k)*(p.y+1.)*(.45+.25*k), id2 = floor(x), h = -.40-.20*k+.20*caso(vec2(id2,k))+.03*sin(t+id2), fx = fract(x)-.5; float st = fra(.10,.05,abs(fx))*step(p.y,h); float sp = fra(1.,.75,length(vec2(fx/.34,(p.y-h-.03)/.125)))*(.65+.35*sin((p.y-h)*90.+abs(fx)*14.)); vec3 oro = mix(vec3(.46,.24,.07),vec3(1.,.72,.28),.35+.3*k+.3*fx); c = mix(c, oro*(.42+.26*k), max(st,sp)); c = mix(c, vec3(.045,.028,.035), fra(h-.05,h-.40,p.y)*.75); }
      for (int i=0;i<9;i++){ float k = float(i); vec2 b = vec2(sin(t*.23+k*2.1)*.72,-.18+.32*sin(t*.31+k*1.7)); c += vec3(1.,.88,.36)*(goccia(p-b,900.)*1.5+goccia(p-b,70.)*.22)*pow(.5+.5*sin(t*1.6+k*2.7),3.); } return c*(1.-.4*fra(.72,1.02,r)); }`,
    indemoniato: `
    vec3 colore(){ return vec3(.80,.10,.05)*.4; }
    vec3 alone(vec2 p, float r){ return vec3(.95,.24,.06)*exp(-(r-1.)*5.)*(.30+.35*nube(p*3.-vec2(0.,t*1.1))); }
    vec3 scena(vec2 p, float r){ float n = nube(p*vec2(2.4,1.5)-vec2(0.,t*.75)), m = nube(p*vec2(4.6,2.6)+n*1.4-vec2(0.,t*1.35)), f = m+n*.55-(p.y+.95)*.52-abs(p.x)*.16; vec3 c = vec3(.045,.008,.020)+vec3(.12,.02,.06)*n;
      c = mix(c, vec3(.62,.05,.04), fra(.22,.46,f)); c = mix(c, vec3(1.,.36,.05), fra(.42,.66,f)); c = mix(c, vec3(1.,.86,.40), fra(.62,.90,f)); float b = fract(t*.14), ap = 1.-fra(0.,.02,b)*(1.-fra(.03,.06,b));
      for (float l=-1.; l<2.; l+=2.) { vec2 e = gira(l*.42)*(p-vec2(l*.33,.20))/.23; e.y /= max(ap,.05); float d = max(length(e-vec2(0.,.75)),length(e+vec2(0.,.75)))-1.25; c = mix(c, mix(vec3(1.,.90,.36),vec3(1.,.30,.05),length(e)*.9), fra(.06,-.06,d)*ap); c = mix(c, vec3(.05,0.,.01), fra(.13,.07,abs(e.x-.10*sin(t*.6)))*fra(.0,-.10,d)*ap); c += vec3(1.,.32,.05)*exp(-max(d,0.)*2.6)*.40*ap; }
      return c*(1.-.3*fra(.75,1.02,r)); }`,
    pazzo: `
    vec3 colore(){ return vec3(.62,.34,.86)*.35; }
    vec3 alone(vec2 p, float r){ float a = atan(p.y,p.x); return mix(vec3(.62,.30,.90),vec3(1.,.70,.25),.5+.5*sin(a*8.+t*1.2))*exp(-(r-1.)*6.)*.45; }
    vec3 scena(vec2 p, float r){ float a = atan(p.y,p.x)+t*.10+.22*sin(t*.4), se = 6.28318/10.; a = abs(mod(a,se)-se*.5); vec2 q = vec2(cos(a),sin(a))*r; q = gira(t*.13)*q*3.3+vec2(sin(t*.23)*1.4,t*.21); vec2 d = vec2(q.x+q.y*.6,q.x-q.y*.6), id = floor(d), f = fract(d)-.5; float k = caso(id);
      vec3 c = k<.30 ? vec3(.32,.13,.52) : k<.52 ? vec3(.12,.15,.42) : k<.74 ? vec3(.88,.58,.17) : k<.88 ? vec3(.66,.13,.27) : vec3(.95,.87,.70); float bo = max(abs(f.x),abs(f.y)); c *= .62+.55*(1.-bo*1.6)+.22*f.y; c = mix(c, vec3(1.,.82,.44), fra(.455,.485,bo)*.85); c += vec3(1.,.93,.70)*pow(.5+.5*sin(t*1.9+k*30.),16.)*.4;
      float s = fra(.30+px,.30-px,r); vec3 ce = mix(vec3(.10,.05,.20),vec3(.30,.13,.48),r*2.); c = mix(c, ce, s); c = mix(c, vec3(1.,.80,.42), fra(.016+px,.016-px,abs(r-.30))); return c*(1.-.45*fra(.62,1.02,r)); }`,
    criceto: `
    vec3 colore(){ return vec3(.40,.86,.46)*.22; }
    vec3 alone(vec2 p, float r){ return vec3(.42,.80,.36)*exp(-(r-1.)*6.)*(.34+.10*sin(t*3.)); }
    vec3 scena(vec2 p, float r){ float v = t*.9+.55*sin(t*.5), a = atan(p.y,p.x), n = nube(p*2.+t*.05); vec3 c = mix(vec3(.02,.075,.055),vec3(.10,.27,.17),n); c += vec3(.95,.92,.62)*goccia(p,7.)*.8; float mo = length(p); c = mix(c, vec3(.94,.95,.72)*(.80+.30*nube(p*6.+2.)), 1.-fra(.26-px,.26+px,mo));
      float ra = abs(fract((a+v)/6.28318*14.)-.5)*6.28318/14.*2.*r*.5, rg = fra(.018+px,.018-px,ra)*step(.40,r)*step(r,.88), an = max(fra(.032+px,.032-px,abs(r-.88)), fra(.022+px,.022-px,abs(r-.42))); vec3 oro = mix(vec3(.36,.22,.05),vec3(1.,.86,.46),.5+.5*sin(a*3.+r*20.+1.)); c = mix(c, oro*.85, rg); c = mix(c, oro, an);
      float pal = fra(.05,.03,abs(r-.88))*step(.55,fract((a+v)/6.28318*42.)); c = mix(c, vec3(.55,.34,.12), pal*.7); for (int i=0;i<8;i++){ float k = float(i), u = fract(t*.7+caso(vec2(k,3.))), an2 = -a*0.+k*.8-v*1.2-u*1.1; c += vec3(.86,1.,.46)*goccia(p-vec2(cos(an2),sin(an2))*(.86-.22*u),1100.)*(1.-u)*1.7; } return c*(1.-.35*fra(.78,1.02,r)); }`
  }

  const nodo = document.getElementById('rito'), tela = document.createElement('canvas'); nodo.prepend(tela)
  let gl = null, insieme = null, provato = false, res = 0, colla, vuota, corrente = null, tempi = [], giro = 0, dopo = 0
  const VELOCE = 1.9  // le scene sono scritte su un tempo comodo e recitate a questa velocità: l'esito si legge in un secondo
  const programmi = new Map(), facce = new Map(), fermi = matchMedia('(prefers-reduced-motion:reduce)')
  const st = { ruolo: null, sc: 0, un: 0, dv: [0, 0], sv: -1, volto: null, visto: null, t0: performance.now(), prima: 0 }

  function avvia() {
    if (provato) return !!gl
    provato = true; gl = tela.getContext('webgl2', { alpha: true, antialias: false, depth: false, premultipliedAlpha: true }); if (!gl) return false
    insieme = gl.getExtension('KHR_parallel_shader_compile')
    colla = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, colla); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0)
    vuota = foto(null, null); return true
  }
  // la scena si prepara in anticipo e, dove il telefono lo permette, senza bloccare la pagina
  function programma(r) {
    let q = programmi.get(r); if (q) return q
    const pr = gl.createProgram(), pezzi = [[gl.VERTEX_SHADER, VERTICI], [gl.FRAGMENT_SHADER, COMUNE + SCENE[r] + FINE]].map(([t, s]) => { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); gl.attachShader(pr, h); return h })
    gl.bindAttribLocation(pr, 0, 'a'); gl.linkProgram(pr); q = { pr, pezzi, u: null }; programmi.set(r, q); return q
  }
  function pronto(q, r, subito) {
    if (q.u) return true
    if (!subito && insieme && !gl.getProgramParameter(q.pr, insieme.COMPLETION_STATUS_KHR)) return false
    if (!gl.getProgramParameter(q.pr, gl.LINK_STATUS)) { if (gl.isContextLost()) return false; throw Error(r + ': ' + (q.pezzi.map(h => gl.getShaderInfoLog(h)).join('') || gl.getProgramInfoLog(q.pr))) }
    q.u = {}; for (const n of ['t', 'sc', 'sv', 'es', 'un', 'qu', 'px', 'orlo', 'dv', 'volto']) q.u[n] = gl.getUniformLocation(q.pr, n)
    return true
  }
  function foto(im) {
    const x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
    if (im) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, im); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([20, 24, 50, 255]))
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, im ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR); if (im) gl.generateMipmap(gl.TEXTURE_2D)
    for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE)
    return x
  }
  // la faccia di chi si sceglie; chi non ha un ritratto ha la sua iniziale
  function faccia(x) {
    let f = facce.get(x.id + x.src); if (f) return f
    f = {}; facce.set(x.id + x.src, f)
    if (x.src) { const im = new Image(); if (lontano(x.src)) im.crossOrigin = 'anonymous'; im.src = x.src; im.decode().then(() => { f.im = im; if (gl) f.t = foto(im); vai() }).catch(() => { guasto(x.src); facce.delete(x.id + x.src) }) }
    else {
      const c = document.createElement('canvas'); c.width = 400; c.height = 500; const k = c.getContext('2d'), g = k.createRadialGradient(200, 170, 20, 200, 230, 330); g.addColorStop(0, '#ffe2ae'); g.addColorStop(.35, x.tinta); g.addColorStop(1, '#0b1230')
      k.fillStyle = g; k.fillRect(0, 0, 400, 500); k.fillStyle = '#fff3d9'; k.font = '210px Libertinus,Georgia,serif'; k.textAlign = 'center'; k.textBaseline = 'middle'; k.fillText(x.lettera, 200, 232); f.im = c; f.t = foto(c)
    }
    return f
  }
  function dipingi(ruolo, s, lato) {
    const q = programma(ruolo); pronto(q, ruolo, true); if (tela.width !== lato) tela.width = tela.height = lato
    gl.viewport(0, 0, lato, lato); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.useProgram(q.pr); gl.bindTexture(gl.TEXTURE_2D, s.foto || vuota)
    const u = q.u; gl.uniform1i(u.volto, 0); gl.uniform1f(u.t, s.t); gl.uniform1f(u.sc, s.foto ? s.sc : 0); gl.uniform1f(u.sv, s.sv); gl.uniform1f(u.es, s.es); gl.uniform1f(u.un, s.un); gl.uniform1f(u.qu, s.qu); gl.uniform1f(u.px, 3 / lato * .75); gl.uniform1f(u.orlo, 1); gl.uniform2f(u.dv, ...s.dv)
    gl.drawArrays(gl.TRIANGLES, 0, 3)
  }

  function passo(ora) {
    giro = 0; if (!corrente || !gl || gl.isContextLost()) return
    const c = corrente; try { if (!pronto(programma(c.ruolo), c.ruolo)) { if (c.fase === 'esito' && !c.visto) c.da = ora; giro = requestAnimationFrame(passo); return } } catch (e) { return guasto(e) }
    c.visto = true; const vivace = st.sv >= 0 && st.sv < 3 || Math.abs(st.sc - (c.volto ? 1 : 0)) > .01
    if (!fermi.matches && !vivace && ora - st.prima < 30) { giro = requestAnimationFrame(passo); return }  // quando non succede niente bastano trenta immagini al secondo
    const dt = Math.min(.1, (ora - st.prima) / 1000 || .016); if (st.prima) { tempi.push((ora - st.prima) * (vivace ? 1 : .5)); if (tempi.length > 11) { const m = tempi.sort((a, b) => a - b)[6]; if (m > 25 && res > .9) res = Math.max(.9, res * Math.max(.55, Math.sqrt(17 / m))); tempi = [] } }  // se il telefono fatica, si dipinge più in piccolo
    st.prima = ora
    const verso = (a, b, v) => a + (b - a) * (1 - Math.exp(-dt * v))
    // cambiando persona la scena si richiude un attimo e si riapre sulla nuova
    const f = c.volto && faccia(c.volto), uguale = st.volto === f
    if (!uguale) { if (st.sc < .06 || !st.volto) { st.volto = f || null; st.sc = 0 } else st.sc = verso(st.sc, 0, 28) }
    else if (!f || f.t) st.sc = verso(st.sc, f ? 1 : 0, 11)
    st.un = verso(st.un, c.uniti || 0, 11); st.dv = st.dv.map((v, i) => verso(v, (c.dove || [0, 0])[i], 13))
    st.sv = c.fase === 'esito' ? (ora - c.da) / 1000 * VELOCE : -1
    if (fermi.matches) { st.sc = f?.t ? 1 : 0; st.volto = f || null; if (st.sv >= 0) st.sv = 9 }
    try { dipingi(c.ruolo, { t: (fermi.matches ? 4000 : (ora - st.t0) * 1.25) / 1000, sc: st.sc, sv: st.sv, es: { buono: 1, cattivo: -1, fatto: 1 }[c.esito] || 0, un: st.un, qu: c.quanti || 1, dv: st.dv, foto: st.volto?.t }, Math.round(Math.min(900, c.lato * 1.5 * res))) } catch (e) { return guasto(e) }
    if (!fermi.matches || (f && !f.t)) giro = requestAnimationFrame(passo)
  }
  const guasto = e => { console.error('Riti:', e.message); gl = null; nodo.hidden = true }
  const vai = () => { if (!giro && corrente && !document.hidden) giro = requestAnimationFrame(passo) }
  document.addEventListener('visibilitychange', vai)
  tela.addEventListener('webglcontextlost', e => e.preventDefault())
  tela.addEventListener('webglcontextrestored', () => { programmi.clear(); facce.clear(); st.volto = null; provato = false; avvia(); vai() })

  return {
    SCENE, dipingi, faccia, avvia, tela,
    // appena si conosce il proprio ruolo, così di notte è già tutto pronto
    prepara(...ruoli) { if (avvia()) for (const r of ruoli) if (SCENE[r]) programma(r) },
    get secondi() { return corrente?.fase === 'esito' ? (performance.now() - corrente.da) / 1000 : 0 },
    // la scena sta fuori dalla pagina che si ridisegna: così scorre senza scatti da una schermata all'altra
    mostra(n) {
      const posto = n && document.querySelector('.posto-rito')
      if (!posto || !avvia()) { corrente = null; nodo.hidden = true; st.sc = 0; st.volto = null; st.sv = -1; return }
      if (!res) res = Math.min(devicePixelRatio || 1, 2)
      const prima = corrente, stesso = prima && prima.ruolo === n.ruolo
      const r = posto.getBoundingClientRect(), base = nodo.offsetParent?.getBoundingClientRect() || document.body.getBoundingClientRect()
      corrente = { ...n, lato: r.width, da: stesso && prima.fase === 'esito' && n.fase === 'esito' && prima.chiave === n.chiave ? prima.da : performance.now() - (n.salta || 0) * 1000 }
      if (!stesso) { st.sc = 0; st.volto = null; st.un = 0; st.prima = 0 }
      const mossa = nodo.hidden || !stesso; nodo.hidden = false; if (mossa) nodo.style.transition = 'none'
      nodo.style.width = nodo.style.height = r.width + 'px'; nodo.style.left = r.left - base.left + r.width / 2 + 'px'; nodo.style.top = r.top - base.top + r.height / 2 + 'px'
      if (mossa) { nodo.offsetWidth; nodo.style.transition = '' }
      nodo.className = `r-${n.ruolo} ${n.fase} ${n.esito || ''}`; vai()
    }
  }
})()

// La polvere: piccole figure che volano attorno alla carta mentre la si guarda, diverse per ogni ruolo ma tutte d'oro
// e ugualmente luminose, così chi siede accanto non capisce niente. A fine partita prende i colori di chi ha vinto.
const Polvere = (() => {
  const tela = document.getElementById('polvere'), k = tela.getContext('2d'), fermi = matchMedia('(prefers-reduced-motion:reduce)'), timbri = new Map()
  // disegni in un quadrato da -1 a 1
  const FIGURE = {
    stella: 'M0-1Q.1-.1 1 0Q.1 .1 0 1Q-.1 .1-1 0Q-.1-.1 0-1Z', bolla: 'M.8 0A.8 .8 0 1 1-.8 0A.8 .8 0 1 1 .8 0ZM.62 0A.62 .62 0 1 0-.62 0A.62 .62 0 1 0 .62 0ZM-.1-.5A.12 .12 0 1 1-.34-.5A.12 .12 0 1 1-.1-.5Z',
    occhi: 'M-1-.28Q-.5-.34-.14 .2Q-.72 .34-1-.28ZM1-.28Q.5-.34 .14 .2Q.72 .34 1-.28Z', piuma: 'M0 1Q-.03 .72-.06 .6Q-.46 .3-.34-.3Q-.2-.8 .12-1Q.42-.5 .32 0Q.26 .4 .04 .6Q.03 .75 .04 1Z', scudo: 'M-.72-.78Q0-.6 .72-.78V.02Q.66 .64 0 1Q-.66 .64-.72 .02ZM-.5-.53V.02Q-.46 .48 0 .74Q.46 .48 .5 .02V-.53Q0-.4-.5-.53Z',
    dardo: 'M0-1L.24-.5L.06-.56V.6L.26 .95L0 .8L-.26 .95L-.06 .6V-.56L-.24-.5Z', squadra: 'M0-.9L.95 .75H-.95ZM0-.56L-.68 .59H.68Z', lucciola: 'M.34 0A.34 .34 0 1 1-.34 0A.34 .34 0 1 1 .34 0Z', chicco: 'M0-.95Q.5-.2 .3 .5Q.15 .85 0 .95Q-.15 .85-.3 .5Q-.5-.2 0-.95Z',
    spettro: 'M0-1Q.66-.96 .62-.2V.92L.31 .64L0 .96L-.31 .64L-.62 .92V-.2Q-.66-.96 0-1ZM-.38-.32A.14 .2 0 1 0-.1-.32A.14 .2 0 1 0-.38-.32ZM.1-.32A.14 .2 0 1 0 .38-.32A.14 .2 0 1 0 .1-.32Z', rombo: 'M0-.95L.6 0L0 .95L-.6 0Z', fiamma: 'M0-1Q.1-.5 .44-.1Q.72 .4 .3 .8Q0 1-.3 .8Q-.72 .4-.4-.05Q-.3 .2-.16 .22Q-.3-.4 0-1Z', scintilla: 'M0-1Q.13 0 0 1Q-.13 0 0-1Z'
  }
  // figura, moto, quante, grandezza
  const RUOLI = {
    veggente: ['stella', 'giro', 26, 8], strega: ['bolla', 'sale', 22, 10], lupo: ['occhi', 'spunta', 12, 15], gufo: ['piuma', 'cade', 16, 13], cavaliere: ['scudo', 'cade', 18, 11], cacciatore: ['dardo', 'scatta', 12, 15],
    medium: ['spettro', 'sale', 16, 12], massone: ['squadra', 'spunta', 14, 13], contadino: ['chicco', 'sale', 22, 8], pazzo: ['rombo', 'cade', 24, 8], indemoniato: ['fiamma', 'sale', 24, 10], criceto: ['scintilla', 'giro', 24, 9]
  }
  const ORO = ['#ffd98f', '#ffc562', '#fff0c8']
  const FINALI = {
    buoni: [[...RUOLI.contadino], ['lucciola', 'spunta', 18, 8], ORO], lupi: [['fiamma', 'sale', 30, 8], ['occhi', 'spunta', 9, 15], ['#ff5a2a', '#ff9a3c', '#ffd27a']],
    pazzo: [['rombo', 'cade', 44, 9], ['stella', 'spunta', 14, 9], ['#ffc562', '#c98bff', '#ff6a86', '#fff0d0', '#6d8bff']], criceto: [['scintilla', 'giro', 34, 10], ['stella', 'spunta', 16, 8], ['#c9f5a0', '#ffe08a', '#8fe0a8']]
  }
  function timbro(f, tinta) {
    const nome = f + tinta; let t = timbri.get(nome); if (t) return t
    t = document.createElement('canvas'); t.width = t.height = 96; const c = t.getContext('2d'); c.translate(48, 48); c.scale(30, 30); c.fillStyle = tinta; c.shadowColor = tinta; c.shadowBlur = 16
    const via = new Path2D(FIGURE[f]); c.globalAlpha = .75; c.fill(via, 'evenodd'); c.shadowBlur = 0; c.globalAlpha = 1; c.fill(via, 'evenodd'); timbri.set(nome, t); return t
  }
  let grani = [], giro = 0, prima = 0, forza = 0, meta = 0, chiave = null, basta = 0, W = 0, H = 0, D = 1
  function semina(gruppi, tinte) {
    grani = gruppi.flatMap(([f, moto, n, g]) => Array.from({ length: n = Math.ceil(n / 2) }, (_, i) => ({ t: timbro(f, tinte[i % tinte.length]), moto, g: g * (.65 + Math.random() * .7), a: Math.random(), b: Math.random(), c: Math.random(), v: Math.random(), i, n })))
  }
  function passo(ora) {
    giro = 0; const dt = Math.min(.05, (ora - prima) / 1000 || .016); prima = ora; if (basta && ora > basta) meta = 0
    forza += (meta - forza) * (1 - Math.exp(-dt * (meta ? 9 : 14))); k.setTransform(D, 0, 0, D, 0, 0); k.clearRect(0, 0, W, H)
    if (!meta && forza < .02) { forza = 0; chiave = null; tela.hidden = true; return }
    for (const p of grani) {
      let x, y, r = 0, al = 1; const s = ora / 1000
      if (p.moto === 'giro') { p.v += dt * (.09 + .07 * p.b); const an = p.v * 6.283, q = .40 + .13 * p.a; x = W * (.5 + Math.cos(an) * q * 1.05); y = H * (.34 + Math.sin(an) * q * .72); r = an; al = .55 + .45 * Math.sin(s * 3 + p.c * 9) }
      else if (p.moto === 'spunta') { p.v += dt * (.32 + .20 * p.b); if (p.v > 1) { p.v = 0; p.a = Math.random(); p.c = Math.random() } x = W * (p.i % 2 ? .02 + p.a * .20 : .98 - p.a * .20); y = H * (.08 + p.c * .56); al = Math.min(1, Math.sin(p.v * 3.1416) * 1.7); r = (p.a - .5) * .5 }
      else {
        p.v += dt * ({ sale: .20, cade: .17, scatta: .60 }[p.moto]) * (.7 + .6 * p.b); if (p.v > 1) { p.v -= 1; p.a = Math.random() }
        const giu = p.moto === 'cade', u = giu ? p.v : 1 - p.v; x = W * ((p.i + p.a) / p.n) + Math.sin(s * (1 + p.c) + p.b * 9) * (p.moto === 'scatta' ? 0 : 14); y = H * (-.05 + u * .80); al = Math.min(1, Math.sin(p.v * 3.1416) * 2.2); r = p.moto === 'scatta' ? 0 : giu ? Math.sin(s * (.8 + p.c) + p.a * 9) * 1.1 + p.b * 6 : Math.sin(s * 2 + p.c * 9) * .25
      }
      const g = p.g * 1.6; k.globalAlpha = Math.max(0, al) * forza; k.translate(x, y); k.rotate(r); k.drawImage(p.t, -g, -g, g * 2, g * 2); k.setTransform(D, 0, 0, D, 0, 0)
    }
    if (!document.hidden) giro = requestAnimationFrame(passo)
  }
  const vai = () => { if (!giro && (meta || forza > 0)) { prima = 0; giro = requestAnimationFrame(passo) } }
  document.addEventListener('visibilitychange', vai)
  return {
    // nome: un ruolo (d'oro, finché si tiene la carta) o chi ha vinto (a colori, per qualche secondo)
    mostra(nome, finale) {
      const c = nome && (finale ? 'fine-' : '') + nome, x = finale ? FINALI[nome] : RUOLI[nome]
      if (!x || fermi.matches) { meta = 0; return vai() }
      if (finale && basta && chiave === null && tela.dataset.fatto === c) return   // la festa si vede una volta sola
      if (chiave !== c) { finale ? semina([x[0], x[1]], x[2]) : semina([x], ORO); chiave = c; basta = finale ? performance.now() + 5000 : 0; tela.dataset.fatto = finale ? c : '' }
      if (tela.hidden || innerWidth !== W) { tela.hidden = false; W = tela.clientWidth; H = tela.clientHeight; D = Math.min(devicePixelRatio || 1, 2); tela.width = W * D; tela.height = H * D }
      meta = .6; vai()
    }
  }
})()
