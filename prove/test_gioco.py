import json, random, re, sys, unittest
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace
sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
from gioco import *

class Ora:
    t = 1000.0
    def __call__(self): return self.t

def crea(*ruoli, **regole):
    p = Partita('TEST', random.Random(1), dict(notte='insieme', ballottaggio='parita', difesa='no') | regole, Ora())
    for i in range(len(ruoli)): p.entra(f'G{i}', None)
    p.comp = {r: 0 for r in SPECIALI} | dict(Counter(r for r in ruoli if r != 'contadino'))
    p.inizia()
    for g, r in zip(p.giocatori, ruoli): g.ruolo = r
    for g in p.giocatori: p.visto(g)
    return p, p.giocatori

def notte(p, scelte=None):
    """scelte: {attore: bersaglio}; gli altri fanno la prima mossa innocua."""
    scelte = scelte or {}
    for g in list(p.vivi()):
        if p.fase != 'notte': break
        a = p.azione(g)
        b = scelte[g].id if scelte.get(g) else None if a['salta'] else a['bersagli'][0]
        p.scegli(g, b)
    assert p.fase == 'visioni', p.fase

def alba(p):
    for g in p.vivi(): p.visto(g)
    assert p.fase == 'alba'

def vota(p, voti):
    p.avanti(); assert p.fase == 'giorno'
    p.avanti(); assert p.fase == 'voto'
    primo = Counter(voti.values()).most_common(1)[0][0]  # i morti si accodano alla maggioranza
    for g in in_ordine(p, p.votanti()): p.scegli(g, (voti.get(g) or primo).id)

def in_ordine(p, chi):
    """Chi è morto per ultimo vota dopo tutti gli altri."""
    return sorted(chi, key=lambda g: g in p.ultimi_al_voto())

def scorri(p, fermo=lambda: False):
    """Fa passare il tempo della notte finché qualcuno deve agire o la notte finisce."""
    for _ in range(2000):
        if p.fase != 'notte' or p.attesi() or fermo(): return
        p.ora.t += .5; p.tempo()
    raise AssertionError('notte bloccata')

class Regole(unittest.TestCase):
    def test_lupi_sbranano_anche_la_prima_notte(self):
        p, g = crea('lupo', *['contadino'] * 5)
        notte(p, {g[0]: g[3]})
        self.assertTrue(g[3].vivo, 'la morte non si deve sapere prima dell’alba')
        alba(p); self.assertFalse(g[3].vivo); self.assertEqual(p.vista(g[1])['morti'], [g[3].id])

    def test_branco_deve_concordare(self):
        p, g = crea('lupo', 'lupo', *['contadino'] * 5)
        for x in g[2:]: p.scegli(x, g[0].id)
        p.scegli(g[0], g[2].id); p.scegli(g[1], g[3].id)
        self.assertEqual(p.fase, 'notte'); self.assertEqual(p.vista(g[0])['branco'], {g[1].id: g[3].id})
        self.assertNotIn('branco', p.vista(g[2]))
        p.scegli(g[1], g[2].id); self.assertEqual(p.fase, 'visioni')

    def test_i_lupi_si_vedono_il_dito(self):
        p, g = crea('lupo', 'lupo', 'lupo', *['contadino'] * 5); a, b, c = g[:3]
        self.assertTrue(p.indica(a, g[3].id)); v = p.vista(b); self.assertEqual((v['indicati'], v['branco'], v['indico']), ({a.id: g[3].id}, {}, None)); self.assertEqual(p.vista(a)['indico'], g[3].id); self.assertEqual(p.vista(a)['indicati'], {})
        for x in g[3:]: self.assertFalse({'indicati', 'indico', 'branco'} & set(p.vista(x)))
        for no in (b.id, 'boh', a.id): self.assertFalse(p.indica(a, no))
        self.assertFalse(p.indica(g[4], g[3].id)); self.assertEqual(p.indicati, {a.id: g[3].id})
        # confermare vale anche come indicare; chi dopo cambia idea ritira la conferma
        p.scegli(a, g[3].id); p.scegli(b, g[3].id); self.assertEqual(p.vista(c)['branco'], {a.id: g[3].id, b.id: g[3].id})
        self.assertTrue(p.indica(a, g[4].id)); self.assertEqual(p.vista(c)['branco'], {b.id: g[3].id}); p.scegli(c, g[3].id); self.assertNotIn(c.id, p.fatti)
        self.assertTrue(p.indica(a, None)); self.assertNotIn(a.id, p.vista(c)['indicati']); p.scegli(a, g[3].id); self.assertEqual({a.id, b.id, c.id} & p.fatti, {a.id, b.id, c.id})
        self.assertFalse(p.indica(a, g[4].id)); self.assertEqual(p.scelte[a.id][1], g[3].id)  # deciso: un tocco in ritardo non cambia più niente
        p, g = crea('lupo', 'lupo', *['contadino'] * 5); p.indica(g[0], g[3].id); notte(p, {g[0]: g[4], g[1]: g[4]}); alba(p); self.assertFalse(p.indica(g[0], g[3].id)); vota(p, {g[0]: g[2], g[2]: g[0]}) if p.fase == 'voto' else None
        self.assertNotIn('indicati', p.vista(g[0]))

    def test_protezione_e_divieto_di_ripetere(self):
        p, g = crea('lupo', 'cavaliere', *['contadino'] * 5)
        notte(p, {g[0]: g[2], g[1]: g[2]}); alba(p)
        self.assertTrue(g[2].vivo)
        vota(p, {x: g[3] if x is not g[3] else g[4] for x in g}); p.avanti()
        self.assertNotIn(g[2].id, p.azione(g[1])['bersagli']); self.assertIn(g[1].id, p.azione(g[1])['bersagli'])
        with self.assertRaises(Errore): p.scegli(g[1], g[2].id)
        notte(p, {g[0]: g[1], g[1]: g[1]}); alba(p); self.assertTrue(g[1].vivo)
        vota(p, {x: g[4] if x is not g[4] else g[5] for x in p.vivi()})
        p.avanti() if p.fase == 'esito' and not p.fine else None
        if p.fase == 'notte': self.assertIn(g[2].id, p.azione(g[1])['bersagli'])

    def test_veggente_gufo(self):
        atteso = dict(lupo='cattivo', gufo='cattivo', strega='cattivo', indemoniato='buono', pazzo='buono', massone='buono', criceto='buono')
        ruoli = ['veggente', 'lupo', 'gufo', 'strega', 'indemoniato', 'pazzo', 'massone', 'massone', 'criceto', 'contadino', 'contadino']
        for r, e in atteso.items():
            p, g = crea(*ruoli); notte(p, {g[0]: g[ruoli.index(r)], g[2]: g[9]})
            self.assertEqual(p.vista(g[0])['visione']['esito'], e, r)
        p, g = crea(*ruoli); notte(p, {g[0]: g[9], g[2]: g[9]})
        self.assertEqual(p.vista(g[0])['visione']['esito'], 'cattivo')

    def test_strega(self):
        ruoli = ['strega', 'lupo', 'pazzo', 'criceto', 'veggente', 'contadino', 'contadino']
        for i, e in ((1, 'cattivo'), (2, 'cattivo'), (3, 'cattivo'), (4, 'buono'), (5, 'buono')):
            p, g = crea(*ruoli); notte(p, {g[0]: g[i], g[4]: g[5]})
            self.assertEqual(p.vista(g[0])['visione']['esito'], e)

    def test_criceto_immune_ma_muore_se_scrutato(self):
        p, g = crea('lupo', 'criceto', 'veggente', *['contadino'] * 4)
        notte(p, {g[0]: g[1], g[2]: g[3]}); alba(p); self.assertTrue(g[1].vivo)
        p, g = crea('lupo', 'criceto', 'veggente', *['contadino'] * 4)
        notte(p, {g[0]: g[3], g[2]: g[1]}); alba(p)
        self.assertEqual({x.id for x in g if not x.vivo}, {g[1].id, g[3].id})

    def test_criceto_ruba_la_vittoria(self):
        for eliminato in ('buoni', 'lupi'):
            p, g = crea('lupo', 'criceto', *['contadino'] * 3)
            if eliminato == 'buoni':
                notte(p, {g[0]: g[2]}); alba(p); vota(p, {x: g[0] if x is not g[0] else g[1] for x in p.vivi()})
            else:
                notte(p, {g[0]: g[2]}); alba(p); vota(p, {x: g[3] if x is not g[3] else g[4] for x in p.vivi()})
                p.avanti(); notte(p, {g[0]: g[4]}); alba(p)
            p.avanti(); self.assertEqual((p.fase, p.fine), ('fine', 'criceto'))
            self.assertEqual(p.vista(g[2])['vincitori'], [g[1].id])

    def test_pazzo(self):
        p, g = crea('lupo', 'pazzo', *['contadino'] * 5)
        notte(p, {g[0]: g[2]}); alba(p); vota(p, {x: g[1] if x is not g[1] else g[0] for x in p.vivi()})
        p.avanti(); self.assertEqual(p.fine, 'pazzo'); self.assertEqual(p.vista(g[0])['vincitori'], [g[1].id])
        p, g = crea('lupo', 'pazzo', *['contadino'] * 5)
        notte(p, {g[0]: g[1]}); alba(p); self.assertIsNone(p.fine)

    def test_cacciatore_un_colpo(self):
        p, g = crea('lupo', 'cacciatore', *['contadino'] * 6)
        self.assertTrue(p.azione(g[1])['salta']); notte(p, {g[0]: g[2]}); alba(p); self.assertTrue(g[1].colpo)
        vota(p, {x: g[3] if x is not g[3] else g[4] for x in p.vivi()}); p.avanti()
        notte(p, {g[0]: g[4], g[1]: g[5]}); alba(p); self.assertFalse(g[5].vivo); self.assertFalse(g[4].vivo)
        vota(p, {x: g[1] if x is g[0] else g[0] for x in p.vivi()}); p.avanti()
        self.assertEqual(p.fine, 'buoni'); self.assertFalse(g[1].colpo)

    def test_cacciatore_senza_colpo_sospetta(self):
        p, g = crea('lupo', 'cacciatore', *['contadino'] * 5); g[1].colpo = False
        self.assertEqual(p.azione(g[1])['tipo'], 'sospetta')

    def test_cacciatore_uccide_ultimo_lupo(self):
        p, g = crea('lupo', 'cacciatore', *['contadino'] * 5)
        notte(p, {g[0]: g[1], g[1]: g[0]}); alba(p); p.avanti(); self.assertEqual(p.fine, 'buoni')

    def test_vittoria_lupi_e_alleati(self):
        p, g = crea('lupo', 'indemoniato', 'gufo', 'strega', 'contadino', 'contadino')
        for x in (g[2], g[3], g[4]): x.vivo = False
        notte(p, {g[0]: g[5]}); alba(p); p.avanti()
        self.assertEqual(p.fine, 'lupi'); self.assertEqual(set(p.vista(g[5])['vincitori']), {x.id for x in g[:4]})

    def _al_voto(self, n=7, **regole):
        p, g = crea('lupo', *['contadino'] * (n - 1), **regole)
        notte(p, {g[0]: g[-1]}); alba(p); p.avanti(); p.avanti()
        return p, g

    def _voti(self, p, coppie):
        per = dict(coppie)
        for a in in_ordine(p, per): p.scegli(a, per[a].id)

    def test_tre_voti_e_due_a_pari_vanno_in_tre(self):
        for regola in ('sempre', 'parita'):
            p, g = self._al_voto(8, morti='guardano', ballottaggio=regola)
            self._voti(p, [(g[1], g[0]), (g[2], g[0]), (g[3], g[0]), (g[0], g[1]), (g[4], g[1]), (g[5], g[2]), (g[6], g[2])])
            self.assertEqual(set(p.esito['prossimi']), {g[0].id, g[1].id, g[2].id}); self.assertIsNone(p.esito['eliminato'])

    def test_regole_di_partenza_della_compagnia(self):
        self.assertEqual(Partita('X').regole, dict(dove='insieme', narratore='lungo', spiega='no',
            notte='occhi', tempo_ruolo='180', prima_notte='uccidono', voto_diretto='si', voti='palesi', ballottaggio='sempre', difesa='30', candidati='fermi', pari_finale='rivota', morti='votano', ultimo='dopo', gufo='ignora',
            indemoniato='buono', strega='cattivo', protegge_se='si', protegge_colpo='no', criceto_lupi='immune', criceto_veggente='muore'))

    def test_senza_parita_elimina_subito_o_sempre_ballottaggio(self):
        for regola, atteso in (('parita', None), ('sempre', 2)):
            p, g = self._al_voto(7, morti='guardano', ballottaggio=regola)
            self._voti(p, [(g[1], g[2]), (g[3], g[2]), (g[4], g[2]), (g[2], g[3]), (g[5], g[3]), (g[0], g[4])])
            self.assertEqual(p.esito['prossimi'] and len(p.esito['prossimi']), atteso); self.assertEqual(p.esito['eliminato'], None if atteso else g[2].id)

    def test_morti_votano_ma_non_al_ballottaggio_e_si_rivota(self):
        p, g = self._al_voto(7, candidati='votano')
        self.assertFalse(g[6].vivo); self.assertIn(g[6], p.attesi()); self.assertNotIn(g[6].id, p.azione(g[0])['bersagli'])
        self._voti(p, [(g[0], g[1]), (g[2], g[1]), (g[3], g[1]), (g[1], g[0]), (g[4], g[0]), (g[5], g[0])])
        self.assertEqual(p.fase, 'voto', 'manca il voto del morto'); p.scegli(g[6], g[2].id)
        for giro in range(3):
            self.assertEqual(set(p.esito['prossimi']), {g[0].id, g[1].id}); p.avanti()
            self.assertNotIn(g[6], p.attesi()); self.assertIsNone(p.azione(g[6])); self.assertEqual(p.azione(g[0])['bersagli'], [g[1].id])
            self._voti(p, [(x, g[1] if x in (g[0], g[2], g[3]) else g[0]) for x in p.vivi()])
        p.avanti(); self._voti(p, [(x, g[1] if x is not g[1] else g[0]) for x in p.vivi()])
        self.assertEqual(p.esito['eliminato'], g[1].id)

    def test_chi_e_morto_per_ultimo_vota_per_ultimo(self):
        detta = lambda p: p.narr['voci'][-1]['file'].rsplit('-', 1)[0]
        def fino_al_voto(p, *morti): notte(p, dict(morti)); alba(p); p.avanti(); p.avanti(); self.assertEqual(p.fase, 'voto')
        p, g = crea('lupo', *['contadino'] * 8); fino_al_voto(p, (g[0], g[8])); ultimo = g[8]; passo = p.passo
        self.assertEqual(p.vista(g[1])['ultimi'], dict(chi=[ultimo.id], ora=False)); self.assertEqual(p.vista(g[1])['totale'], 9)
        for x in g[:8]:
            self.assertIsNone(p.azione(ultimo)); self.assertRaises(Errore, p.scegli, ultimo, g[1].id); self.assertNotEqual(detta(p), 'ultimo_voto'); p.scegli(x, (g[1] if x is not g[1] else g[2]).id)
        self.assertEqual((p.fase, detta(p), p.passo), ('voto', 'ultimo_voto', passo)); self.assertEqual(p.vista(g[1])['ultimi'], dict(chi=[ultimo.id], ora=True)); self.assertIn('azione', p.vista(ultimo)); self.assertEqual(p.attesi(), [ultimo])
        q = Partita('X', ora=p.ora).riprendi_da(json.loads(json.dumps(p.copia()))); self.assertEqual([x.id for x in q.attesi()], [ultimo.id]); self.assertIsNotNone(q.azione(q.g(ultimo.id)))  # anche dopo un riavvio
        p.scegli(ultimo, g[1].id); self.assertEqual((p.fase, p.esito['eliminato']), ('esito', g[1].id))
        # la notte dopo non muore nessuno: l'ultimo è chi è finito sul rogo, e chi aspettava prima adesso vota con gli altri
        p.avanti(); p.forza(); p.forza(); self.assertEqual(p.morti_alba, []); self.assertTrue(p.vista(g[1])['ultimo']); self.assertNotIn('ultimo', p.vista(ultimo)); p.avanti(); p.avanti()
        self.assertEqual(p.vista(g[2])['ultimi']['chi'], [g[1].id]); self.assertIsNotNone(p.azione(ultimo)); self.assertIsNone(p.azione(g[1]))
        # due morti nella stessa notte aspettano tutti e due. Se chi conduce salta chi manca, loro votano lo stesso
        p, g = crea('lupo', 'cacciatore', *['contadino'] * 8); fino_al_voto(p, (g[0], g[8]), (g[1], g[9])); self.assertEqual(set(p.vista(g[2])['ultimi']['chi']), {g[8].id, g[9].id})
        for x in g[:5]: p.scegli(x, g[7].id)
        p.forza(); self.assertEqual((p.fase, detta(p)), ('voto', 'ultimo_voto')); self.assertEqual({x.id for x in p.attesi()}, {g[8].id, g[9].id}); self.assertTrue(p.vista(g[6])['fatto']); self.assertIsNone(p.vista(g[6])['scelta'])
        n = p.narr['n']; p.scegli(g[9], g[7].id); self.assertEqual((p.fase, p.narr['n']), ('voto', n), 'non si ripete'); p.forza(); self.assertEqual((p.fase, p.esito['eliminato']), ('esito', g[7].id))
        # regola spenta, o morti che non votano: nessuna attesa
        p, g = crea('lupo', *['contadino'] * 7, ultimo='insieme'); fino_al_voto(p, (g[0], g[7])); self.assertIsNotNone(p.azione(g[7])); self.assertNotIn('ultimi', p.vista(g[1]))
        p, g = crea('lupo', *['contadino'] * 7, morti='guardano'); fino_al_voto(p, (g[0], g[7])); self.assertIsNone(p.azione(g[7])); self.assertNotIn('ultimi', p.vista(g[1])); self.assertNotIn(g[7], p.attesi())

    def test_narratore_veloce(self):
        """Stesse scene, un terzo di voce in meno: ogni frase lunga ha la sua versione corta, e nessuna resta indietro."""
        senza = {k for k in FRASI if not k.startswith('rapida_') and 'rapida_' + k not in FRASI}
        self.assertEqual({k for k in senza if not k.startswith(('spiega_', 'sollecito', 'nome_'))}, {'caduta', 'ripresa', 'intermezzo', 'sogni'}); self.assertEqual({k[7:] for k in FRASI if k.startswith('rapida_')} - set(FRASI), set())
        def serata(come, seme):
            r = random.Random(seme); p = Partita('X', r, dict(notte='occhi', narratore=come), Ora()); usate, n = [], 0
            for i in range(10): p.entra(f'G{i}', VOLTI[i])
            p.comp = {x: 0 for x in SPECIALI} | dict(lupo=2, veggente=1, cavaliere=1, cacciatore=1, criceto=1, strega=1, medium=1, gufo=1); p.inizia()
            for _ in range(20000):
                if p.narr['n'] != n: n = p.narr['n']; usate += p.narr['voci']
                if p.fase == 'fine': break
                p.ora.t += .5; p.tempo()
                if p.fase in ('alba', 'giorno', 'esito', 'difesa'): p.avanti()
                for g in p.attesi():
                    a = p.azione(g)
                    if a: p.scegli(g, next(iter(p.vista(g).get('branco', {}).values()), None) or r.choice(a['bersagli']))
                    elif g not in p.in_fila(): p.visto(g)
            self.assertEqual(p.fase, 'fine'); return usate
        import gioco; corte, lunghe = sum((serata('veloce', s) for s in range(6)), []), sum((serata('lungo', s) for s in range(6)), [])
        self.assertFalse([v['file'] for v in lunghe if v['file'].startswith('rapida_')]); self.assertEqual({v['file'].split('-')[0] for v in corte if not v['file'].startswith('rapida_')} - {'nome_notte', 'nome_rogo'}, set())
        media = lambda v: sum(map(gioco.durata, v)) / len(v); self.assertLess(media(corte), media(lunghe) * .7)

    def test_ballottaggio_pari_senza_rivoto(self):
        p, g = self._al_voto(7, morti='guardano', pari_finale='nessuno')
        v = lambda: self._voti(p, [(x, g[1] if x in (g[0], g[2], g[3]) else g[0]) for x in p.votanti()])
        v(); p.avanti(); v(); self.assertEqual((p.esito['prossimi'], p.esito['eliminato']), (None, None)); p.avanti(); self.assertEqual(p.fase, 'notte')

    def test_chi_e_al_ballottaggio_non_vota(self):
        dette = lambda: [v['file'].rsplit('-', 1)[0] for v in p.narr['voci']]
        p, g = self._al_voto(8); self._voti(p, [(x, g[1] if x in (g[0], g[2], g[3], g[7]) else g[0]) for x in p.votanti()]); p.avanti()
        self.assertEqual(dette(), ['ballottaggio', 'candidati_fermi'])
        for giro in range(2):  # anche quando si rivota
            self.assertEqual({x.id for x in p.votanti()}, {x.id for x in g[2:7]}); self.assertEqual(p.vista(g[2])['totale'], 5)
            for x in (g[0], g[1], g[7]):
                self.assertIsNone(p.azione(x)); self.assertNotIn('azione', p.vista(x)); self.assertRaises(Errore, p.scegli, x, g[2].id)
            if giro: break
            self._voti(p, [(g[2], g[0]), (g[3], g[0]), (g[4], g[1]), (g[5], g[1])]); p.forza(); self.assertEqual(set(p.esito['prossimi']), {g[0].id, g[1].id}); p.avanti()
        self._voti(p, [(x, g[1]) for x in p.votanti()]); self.assertEqual(p.esito['eliminato'], g[1].id)
        # alla volta dopo la regola è nota: la voce ricorda solo che i morti non votano
        p.avanti(); notte(p, {g[0]: g[6]}); alba(p); p.avanti(); p.avanti(); self._voti(p, [(x, g[2] if x in (g[0], g[1], g[3], g[4]) else g[3]) for x in p.votanti()]); p.avanti(); self.assertEqual(dette(), ['ballottaggio', 'solo_vivi'])
        # se al ballottaggio ci finiscono tutti i vivi, devono votare loro: se no la partita resterebbe ferma
        p, g = crea('lupo', *['contadino'] * 6, morti='guardano'); notte(p, {g[0]: g[6]}); alba(p); p.avanti(); p.avanti()
        for x in g[3:6]: x.vivo = False
        self._voti(p, [(g[0], g[1]), (g[1], g[2]), (g[2], g[0])]); self.assertEqual(len(p.esito['prossimi']), 3); p.avanti(); self.assertEqual(len(p.votanti()), 3); self.assertTrue(all(p.azione(x)['bersagli'] for x in g[:3]))

    def test_a_distanza_si_sente_solo_chi_si_difende(self):
        p, g = crea('lupo', *['contadino'] * 7, difesa='30', dove='distanza'); p.fase = 'esito'; p.esito = dict(prossimi=[g[0].id, g[2].id], conta={}, ballottaggio=False); self.assertEqual(sum(map(p.puo_parlare, g)), 8)
        p.avanti(); self.assertEqual([x for x in g if p.puo_parlare(x)], [g[0]]); self.assertEqual([p.vista(x)['parlo'] for x in g[:3]], [True, False, False]); p.avanti(); self.assertEqual([x for x in g if p.puo_parlare(x)], [g[2]]); p.avanti(); self.assertEqual((p.fase, sum(map(p.puo_parlare, g))), ('voto', 8))
        p, g = crea('lupo', *['contadino'] * 7, difesa='30'); p.fase = 'esito'; p.esito = dict(prossimi=[g[0].id, g[2].id], conta={}, ballottaggio=False); p.avanti(); self.assertFalse(any(map(p.puo_parlare, g)))

    def test_ogni_regola_si_puo_cambiare(self):
        gruppi = re.search(r'const GRUPPI = \{(.*)\}', (Path(__file__).resolve().parent.parent / 'public/app.js').read_text('utf8'))[1]
        self.assertEqual(sorted(re.findall(r"'(\w+)'(?!:)", gruppi)), sorted(REGOLE))

    def test_ultima_difesa(self):
        dette = lambda: [v['file'].rsplit('-', 1)[0] for v in p.narr['voci']]
        p, g = self._al_voto(8, morti='guardano', ballottaggio='sempre', difesa='30'); self._voti(p, [(x, g[1] if x in (g[0], g[2], g[3], g[4]) else g[0]) for x in p.votanti()])
        self.assertEqual(p.fase, 'esito'); self.assertNotIn('difesa', p.vista(g[2])); p.avanti(); v = p.vista(g[2])
        self.assertEqual((p.fase, dette()), ('difesa', ['difesa'])); self.assertEqual(v['difesa'], dict(chi=g[0].id, dopo=[g[1].id], tutti=[g[1].id, g[0].id], durata=30))  # l'ultima parola a chi ha più voti
        self.assertGreater(v['scadenza'], p.ora.t + 30); self.assertFalse({'azione', 'conta', 'esito'} & set(v)); self.assertEqual(json.dumps(v['giocatori']).count('ruolo'), 0)
        for x in (g[1], g[2], g[7]): p.visto(x); self.assertEqual(p.difesa['chi'], g[0].id)  # solo chi parla può dire «Ho finito»
        self.assertRaises(Errore, p.forza); self.assertRaises(Errore, p.scegli, g[2], g[0].id); passo = p.passo
        p.visto(g[0]); self.assertEqual((p.difesa['chi'], dette()), (g[1].id, ['difesa_altro'])); self.assertGreater(p.passo, passo)
        # chi conduce ferma il tempo, ne dà altro e va avanti quando vuole
        capo = p.g(p.host); resta = p.scadenza - p.ora.t; p.ferma_o_riprendi(); p.ora.t += 500; self.assertFalse(p.tempo()); p.ferma_o_riprendi(); self.assertAlmostEqual(p.scadenza - p.ora.t, resta)
        p.piu_tempo(capo); self.assertAlmostEqual(p.scadenza - p.ora.t, resta + 30); self.assertEqual(p.vista(g[2])['difesa']['durata'], 60); self.assertRaises(Errore, p.piu_tempo, next(x for x in g if x is not capo))
        p.ora.t = p.scadenza - .5; self.assertFalse(p.tempo()); p.ora.t += 1; self.assertTrue(p.tempo()); self.assertEqual((p.fase, set(p.candidati), p.difesa, dette()), ('voto', {g[0].id, g[1].id}, None, ['dopo_difesa', 'candidati_fermi'])); self.assertNotIn('difesa', p.vista(g[2]))
        # se si rivota non si ricomincia a difendersi
        self._voti(p, [(g[2], g[0]), (g[3], g[0]), (g[4], g[1]), (g[5], g[1])]); p.forza() if p.fase == 'voto' else None; self.assertTrue(p.esito['prossimi']); p.avanti(); self.assertEqual((p.fase, dette()), ('voto', ['rivoto']))

    def test_difesa_in_tanti_o_nessuna(self):
        for regola, accusati, atteso in (('30', 4, 30), ('30', 6, 20), ('30', 9, 15), ('20', 2, 20), ('60', 3, 60), ('60', 8, 30)):
            p, g = crea('lupo', *['contadino'] * 11, difesa=regola); p.fase = 'esito'; p.esito = dict(prossimi=[x.id for x in g[:accusati]], conta={}, ballottaggio=False); p.avanti()
            self.assertEqual(p.difesa['durata'], atteso); parlano = []
            while p.fase == 'difesa': parlano.append(p.difesa['chi']); p.ora.t = p.scadenza + .1; p.tempo()
            self.assertEqual((parlano, p.fase), ([x.id for x in g[:accusati]], 'voto'))
        p, g = self._al_voto(7, difesa='no'); self._voti(p, [(x, g[1] if x in (g[0], g[2], g[3], g[6]) else g[0]) for x in p.votanti()]); p.avanti(); self.assertEqual(p.fase, 'voto' if p.candidati else p.fase)
        p, g = crea('lupo', *['contadino'] * 6, difesa='30'); p.fase = 'esito'; p.esito = dict(prossimi=[g[0].id, g[1].id], conta={}, ballottaggio=False); p.avanti(); p.termina(); self.assertEqual((p.fase, p.difesa), ('fine', None))

    def test_la_pausa_non_resta_accesa(self):
        p, g = crea('lupo', *['contadino'] * 7, difesa='30'); notte(p, {g[0]: g[1]}); alba(p); p.avanti(); p.ferma_o_riprendi(); self.assertTrue(p.pausa); p.avanti(); self.assertEqual((p.fase, p.pausa), ('voto', None))
        p.fase = 'esito'; p.esito = dict(prossimi=[g[0].id, g[2].id], conta={}, ballottaggio=False); p.avanti(); p.ferma_o_riprendi(); p.visto(p.g(p.difesa['chi'])); self.assertEqual((p.fase, p.pausa), ('difesa', None)); p.ferma_o_riprendi(); p.avanti(); self.assertEqual((p.fase, p.pausa), ('voto', None))

    def test_se_cade_chi_conduce_la_difesa_si_ferma(self):
        p, g = crea('lupo', *['contadino'] * 7, difesa='30'); p.host = g[5].id; p.fase = 'esito'; p.esito = dict(prossimi=[g[0].id, g[2].id], conta={}, ballottaggio=False); p.avanti()
        resta = p.scadenza - p.ora.t; p.linea(g[5], False); p.ora.t += 6; self.assertTrue(p.tempo()); self.assertTrue(p.sospesa and p.pausa); p.visto(g[0]); self.assertEqual(p.difesa['chi'], g[0].id)
        p.ora.t += 300; p.linea(g[5], True); p.ora.t += .3; self.assertTrue(p.tempo()); self.assertEqual((p.fase, p.difesa['chi'], p.pausa), ('difesa', g[0].id, None)); self.assertGreater(p.scadenza - p.ora.t, resta - 7)

    def test_medium(self):
        """Dopo un rogo il medium sa se il bruciato era un lupo. Lo sa soltanto lui, e solo questo."""
        dette = lambda p: [v['file'].rsplit('-', 1)[0] for v in p.narr['voci']]
        for bruciato, era in (('lupo', 'cattivo'), ('gufo', 'buono'), ('strega', 'buono'), ('indemoniato', 'buono'), ('contadino', 'buono')):
            for come in ('insieme', 'occhi'):
                ruoli = ['lupo', 'lupo', 'medium', bruciato, 'gufo', 'strega', *['contadino'] * 7]
                p, g = crea(*ruoli, notte=come, morti='guardano', strega='cattivo', indemoniato='cattivo'); m, b = g[2], g[3]; chiamato = []
                def buio(q):
                    for _ in range(3000):
                        if q.fase != 'notte': break
                        q.ora.t += .5; q.tempo()
                        if any(k == 'apre_medium' for k in dette(q)): chiamato.append(q.turno)
                        for x in q.attesi():
                            if x.id in q.visioni:
                                if q.vista(x).get('visione'): viste[x] = q.vista(x)['visione']
                                q.visto(x); continue
                            a = q.azione(x); q.scegli(x, q.g(g[-q.turno].id).id if a['tipo'] == 'sbrana' else None if a['salta'] else a['bersagli'][0])
                    while q.fase == 'visioni':
                        for x in q.attesi(): viste[x] = q.vista(x).get('visione'); q.visto(x)
                viste = {}; buio(p); self.assertEqual(p.fase, 'alba'); self.assertFalse('esito' in (viste.get(m) or {}) or chiamato, 'nessuno è ancora bruciato')
                vota(p, {x: b for x in g if x is not b} | {b: g[6]}); self.assertEqual(p.esito['eliminato'], b.id)
                viste = {}; p.avanti(); buio(p); self.assertEqual(p.fase, 'alba'); v = viste[m]
                self.assertEqual((v['titolo'], v['volto'], v['esito'], v['testo']), (b.nome, b.id, era, 'Era un lupo.' if era == 'cattivo' else 'Non era un lupo.'), (bruciato, come))
                for x, altra in viste.items():
                    if x is not m and altra: self.assertNotIn('un lupo.', altra['testo'])
                if come == 'occhi': self.assertEqual(set(chiamato), {2})
                for x in g: self.assertFalse('era un lupo' in json.dumps(p.vista(x), ensure_ascii=False).lower(), 'all’alba non lo si rilegge più: nemmeno gli altri lo vedono')

    def test_medium_morto_o_senza_roghi(self):
        """Se il medium è morto la voce lo chiama lo stesso, e finge di aspettare; se nessuno è bruciato non lo chiama affatto."""
        def sentite(vivo, rogo):
            p, g = crea('lupo', 'medium', *['contadino'] * 7, notte='occhi'); g[1].vivo = vivo; g[2].vivo = False; p.turno = 1
            p.cronaca = [dict(tipo='notte', turno=1, morti=[], eventi=[], sospetti={}), dict(tipo='voto', turno=1, voti={}, eliminato=g[2].id if rogo else None)]; p._notte(); dette, aperti = [], set()
            while p.fase == 'notte':
                p.ora.t += .3; p.tempo(); k = p.narr['voci'][-1]['file'].rsplit('-', 1)[0]; dette += [] if dette and dette[-1] == k else [k]
                for x in p.attesi():
                    aperti.add(x.ruolo); p.visto(x) if x.id in p.visioni else p.scegli(x, p.azione(x)['bersagli'][0])
            return dette, aperti
        for vivo in (True, False):
            dette, aperti = sentite(vivo, True); self.assertIn('apre_medium', dette); self.assertIn('chiude_medium', dette); self.assertEqual('medium' in aperti, vivo)
            self.assertNotIn('apre_medium', sentite(vivo, False)[0])

    def test_partenze(self):
        p = Partita('X', ora=Ora())
        for i in range(5): p.entra(f'G{i}', None)
        mie = dict(p.regole)
        for n in range(5, 19):
            while len(p.giocatori) < n: p.entra(f'G{len(p.giocatori)}', None)
            for k in PARTENZE:
                p.cambia_partenza(k); self.assertEqual(p.comp, composizione_consigliata(n, k)); self.assertIsNone(p.problema(), (n, k)); self.assertIn(p.comp['massone'], (0, 2)); self.assertEqual(set(p.comp), set(SPECIALI))
                self.assertEqual((p.regole['spiega'], p.regole['prima_notte']), ('si', 'guardano') if k == 'prima' else ('no', 'uccidono'))
                if k == 'prima': self.assertFalse({r for r, q in p.comp.items() if q} - {'lupo', 'veggente', 'cavaliere', 'cacciatore'})
                if k == 'esperti' and n >= 8: self.assertTrue(p.comp['medium'])
        p.cambia_partenza('classica'); self.assertEqual(p.regole, mie, 'le regole del gruppo tornano com’erano'); self.assertFalse(p.comp['medium'])
        p.cambia_partenza('esperti'); self.assertTrue(all(p.comp[r] for r in SPECIALI), 'in diciotto ci sono tutti'); p.esci(p.giocatori[-1]); self.assertEqual(p.comp, composizione_consigliata(17, 'esperti'))
        # una carta toccata a mano resta, finché non si sceglie di nuovo una partenza
        p.cambia_comp('pazzo', -1); mio = dict(p.comp); p.entra('Ultimo', None); self.assertEqual(p.comp, mio); p.cambia_partenza('esperti'); self.assertEqual(p.comp, composizione_consigliata(18, 'esperti'))
        for no in ('boh', None, ['prima']):
            with self.assertRaises(Errore): p.cambia_partenza(no)
        p.inizia(); self.assertEqual(p.fase, 'ruoli')
        with self.assertRaises(Errore): p.cambia_partenza('prima')

    def test_spiegazione_una_volta_sola(self):
        p = Partita('X', ora=Ora())
        for i in range(6): p.entra(f'G{i}', None)
        p.cambia_partenza('prima'); p.inizia(); self.assertEqual(p.fase, 'spiega'); self.assertEqual([v['file'] for v in p.narr['voci']], [f'spiega_{k}-0' for k in ('carte', 'notte', 'giorno', 'voto', 'fine')])
        for g in p.giocatori: v = json.dumps(p.vista(g)); self.assertNotIn(g.ruolo, json.dumps(p.vista(g)['io']), 'la carta si scopre dopo'); self.assertFalse(p.attesi() or p.azione(g))
        q = Partita('X', ora=p.ora); q.riprendi_da(json.loads(json.dumps(p.copia()))); self.assertEqual((q.fase, q.partenza), ('spiega', 'prima'))
        p.ora.t += 500; p.tempo(); self.assertEqual(p.fase, 'spiega'); p.avanti(); self.assertEqual(p.fase, 'ruoli'); self.assertEqual(p.vista(p.giocatori[0])['io']['ruolo'], p.giocatori[0].ruolo)
        p.termina(); p.rivincita(); self.assertEqual((p.regole['spiega'], p.partenza), ('no', 'prima')); p.inizia(); self.assertEqual(p.fase, 'ruoli', 'alla rivincita lo sanno già')

    def test_classifica_della_serata(self):
        p, g = crea('lupo', 'veggente', *['contadino'] * 5, morti='guardano'); riga = lambda q, x: next(r for r in q.vista(x)['serata'] if r['id'] == x.id)
        self.assertNotIn('serata', {k for k, v in p.vista(g[0]).items() if v}, 'durante la partita non c’è')
        notte(p, {g[0]: g[2]}); alba(p); vota(p, {g[0]: g[3], g[1]: g[0], g[3]: g[0], g[4]: g[3], g[5]: g[3], g[6]: g[3]}); self.assertEqual(p.esito['eliminato'], g[3].id)
        p.avanti(); notte(p, {g[0]: g[4]}); alba(p); vota(p, {g[0]: g[1], g[1]: g[0], g[5]: g[0], g[6]: g[0]}); p.avanti(); self.assertEqual((p.fase, p.fine), ('fine', 'buoni'))
        atteso = {0: (1, 0, 0, 1), 1: (1, 1, 2, 0), 2: (1, 1, 0, 0), 3: (1, 1, 1, 1), 4: (1, 1, 0, 0), 5: (1, 1, 1, 0), 6: (1, 1, 1, 0)}
        tutte = lambda q: {i: tuple(riga(q, x)[k] for k in ('partite', 'vinte', 'lupi', 'roghi')) for i, x in enumerate(q.giocatori)}
        self.assertEqual(tutte(p), atteso); q = Partita('X', ora=p.ora); q.riprendi_da(json.loads(json.dumps(p.copia()))); self.assertEqual(tutte(q), atteso)
        p.rivincita(); self.assertEqual(tutte(p), atteso); p.inizia(); p.termina(); self.assertEqual(tutte(p), atteso, 'una partita interrotta non conta')
        # chi esce e rientra con lo stesso nome ritrova i suoi punti, chi è nuovo parte da zero senza comparire
        p.rivincita(); p.esci(p.giocatori[5]); p.entra('g5', None); self.assertEqual(riga(p, p.giocatori[-1])['vinte'], 1); nuovo = p.entra('Nuovo', None); self.assertNotIn(nuovo.id, [r['id'] for r in p.vista(nuovo)['serata']])

    def test_copie_di_prima_delle_novita(self):
        p, g = crea('lupo', *['contadino'] * 6); d = json.loads(json.dumps(p.copia()))
        for k in ('partenza', 'serata'): del d[k]
        del d['comp']['medium'], d['regole']['spiega']; q = Partita('X', ora=p.ora); q.riprendi_da(d)
        self.assertEqual((q.partenza, q.serata, q.comp['medium'], q.regole['spiega']), ('classica', {}, 0, 'no')); [q.linea(x, True) for x in q.giocatori]; q.ora.t += 1; q.tempo(); q.forza(); q.forza(); self.assertEqual(q.fase, 'alba'); [q.vista(x) for x in q.giocatori]

    def test_notte_a_occhi_chiusi(self):
        ruoli = ['lupo', 'lupo', 'gufo', 'veggente', 'cavaliere', 'cacciatore', 'massone', 'massone', 'contadino', 'contadino', 'contadino']
        p, g = crea(*ruoli, notte='occhi'); viste = lambda: {x: p.vista(x)['occhi'] for x in g}
        self.assertEqual(set(viste().values()), {'chiusi'}); self.assertEqual(p.vista(g[0])['io']['compagni'] != [], True)
        chiamati = []
        while True:
            scorri(p)
            if p.fase != 'notte': break
            chi = p.attesi(); chiamati.append(chi[0].ruolo); v = viste()
            self.assertEqual({x for x in g if v[x] == 'aperti'}, set(chi))
            for x in g:
                if x not in chi: self.assertEqual((p.vista(x).get('azione'), p.vista(x).get('visione'), p.vista(x)['scadenza']), (None, None, None))
            for x in chi:
                r = x.ruolo
                if r == 'massone': self.assertEqual(p.vista(x)['visione']['titolo'], [y.nome for y in chi if y is not x][0]); p.visto(x); continue
                p.scegli(x, {'lupo': g[8], 'gufo': g[9], 'cavaliere': g[4], 'veggente': g[9], 'cacciatore': g[10]}[r].id)
                if r == 'veggente': self.assertEqual(p.vista(x)['visione']['esito'], 'cattivo'); self.assertEqual(p.fase, 'notte'); p.visto(x)
        self.assertEqual(chiamati, ['massone', 'gufo', 'lupo', 'cavaliere', 'veggente', 'cacciatore'])
        self.assertEqual(p.fase, 'alba'); self.assertEqual(set(p.morti_alba), {g[8].id, g[10].id}); self.assertEqual(p.cronaca[0]['morti'], p.morti_alba)

    def test_occhi_chiusi_ruolo_morto_chiamato_lo_stesso(self):
        p, g = crea('lupo', 'veggente', *['contadino'] * 5, notte='occhi'); g[1].vivo = False
        scorri(p); p.scegli(g[0], g[2].id); dette = set(); t = p.ora.t
        while p.fase == 'notte':
            p.ora.t += .3; p.tempo(); dette |= {v['file'].rsplit('-', 1)[0] for v in p.narr['voci']}
            self.assertNotEqual(p.fase == 'notte' and p.vista(g[1])['occhi'], 'aperti')
        self.assertTrue({'apre_veggente', 'chiude_veggente'} <= dette); self.assertGreater(p.ora.t - t, 12)

    def test_occhi_chiusi_chi_non_risponde_viene_saltato(self):
        p, g = crea('lupo', 'veggente', *['contadino'] * 5, notte='occhi', tempo_ruolo='30')
        dette = set()
        for _ in range(1000):
            if p.fase != 'notte': break
            p.ora.t += .3; p.tempo(); dette.add(p.narr['voci'][0]['file'].rsplit('-', 1)[0])
        self.assertEqual((p.fase, p.morti_alba), ('alba', [])); self.assertIn('sollecito', dette)

    def test_il_telefono_mostra_l_esito_prima_del_buio(self):
        p, g = crea('lupo', 'lupo', 'cavaliere', *['contadino'] * 5, notte='occhi')
        def chiama(chi): scorri(p, lambda: p.vista(chi).get('occhi') == 'aperti'); self.assertEqual(p.vista(chi)['occhi'], 'aperti'); self.assertFalse(p.vista(chi)['compiuto'])
        prossimi = {'cavaliere': [g[2]], 'lupo': g[:2]}
        while prossimi:
            scorri(p, lambda: any(p.vista(x[0]).get('occhi') == 'aperti' for x in prossimi.values()))
            ruolo = next(r for r, x in prossimi.items() if p.vista(x[0]).get('occhi') == 'aperti'); chi = prossimi.pop(ruolo); chiama(chi[0])
            for i, x in enumerate(chi):
                p.scegli(x, g[4].id)
                self.assertEqual(p.vista(chi[0])['compiuto'], i == len(chi) - 1)  # il branco solo quando è d'accordo
            self.assertFalse(any(p.vista(x)['compiuto'] for x in g if x not in chi))
            self.assertGreaterEqual(p.scadenza - p.ora(), 2)
        scorri(p); self.assertEqual((p.fase, p.morti_alba), ('alba', []))

    def test_file_da_tenere_per_sempre(self):
        import server
        js, img = server.PUB / 'app.js', '/static/img/retro.webp'
        self.assertTrue(server.fisso('/static/app.js', server.edizione(js)[1:])); self.assertTrue(server.fisso(img, server.edizione_immagini()[1:]))
        for percorso, chiesta in (('/static/app.js', ''), ('/static/app.js', 'vecchia'), (img, '3'), ('/static/manca.js', 'x')): self.assertFalse(server.fisso(percorso, chiesta))

    def test_prima_notte_senza_sangue(self):
        p, g = crea('lupo', 'lupo', *['contadino'] * 6, notte='occhi', prima_notte='guardano')
        scorri(p); self.assertIsNone(p.azione(g[0])); self.assertEqual(p.vista(g[0])['visione']['titolo'], g[1].nome)
        p.visto(g[0]); p.visto(g[1]); scorri(p); self.assertEqual((p.fase, p.morti_alba), ('alba', []))
        p, g = crea('lupo', *['contadino'] * 6, prima_notte='guardano'); self.assertEqual(p.azione(g[0])['tipo'], 'sospetta')

    def test_regole_varie(self):
        with self.assertRaises(Errore): crea('lupo', *['contadino'] * 5)[0].cambia_regola('notte', 'occhi')
        p, g = crea('lupo', 'cavaliere', 'cacciatore', 'criceto', 'veggente', *['contadino'] * 4, protegge_colpo='si', protegge_se='no', criceto_veggente='vive', criceto_lupi='mortale')
        self.assertNotIn(g[1].id, p.azione(g[1])['bersagli'])
        notte(p, {g[0]: g[3], g[1]: g[5], g[2]: g[5], g[4]: g[3]}); self.assertEqual(p.morti_alba, [g[3].id])
        p, g = crea('veggente', 'lupo', 'indemoniato', *['contadino'] * 4, indemoniato='cattivo')
        notte(p, {g[0]: g[2], g[1]: g[4]}); self.assertEqual(p.visioni[g[0].id]['esito'], 'cattivo')
        self.assertFalse(any('ruolo' in x for x in p.vista(g[0])['giocatori'])); alba(p)
        self.assertFalse(any('ruolo' in x for x in p.vista(g[0])['giocatori'])); self.assertEqual([v['file'].rsplit('-', 1)[0] for v in p.narr['voci']], ['alba_uno', 'addio_notte'])  # si dice che qualcuno è morto, mai che ruolo aveva

    def test_voti_anonimi(self):
        p, g = self._al_voto(7, morti='guardano', voti='anonimi'); self._voti(p, [(x, g[1] if x is not g[1] else g[0]) for x in p.vivi()])
        e = p.vista(g[2])['esito']; self.assertEqual(e['voti'], {}); self.assertEqual(e['conta'][g[1].id], 5)

    def test_frasi_complete(self):
        for r in ORDINE_NOTTE + ['branco']:
            for k in ('apre_', 'chiude_'): self.assertIn(k + r, FRASI)
        self.assertFalse([k for k in FRASI if k.startswith('era_')])  # il ruolo di un morto non si dice: tutto si scopre alla fine

    def test_ogni_voce_e_registrata(self):
        """Ogni variante di ogni frase ha il suo file; e nessun file è di troppo."""
        attese = set()
        for k, testi in FRASI.items():
            if k == 'sogni': continue  # si leggono solo sullo schermo
            self.assertGreaterEqual(len(testi), 1 if k.startswith('spiega_') else 2, k)  # la spiegazione si sente una volta a serata
            for i in range(len(testi)): attese.add(f'{k}-{i}')
        pronte = {f.stem for f in AUDIO.glob('*.mp3') if f.stat().st_size > 16000}
        self.assertEqual(attese - pronte, set()); self.assertEqual(pronte - attese, set())

    def test_la_voce_dice_la_cosa_giusta(self):
        dette = lambda p: [v['file'].rsplit('-', 1)[0] for v in p.narr['voci']]
        def fino(p, chiave):
            for _ in range(4000):
                if dette(p)[-1].startswith(chiave): return dette(p)[-1]  # prima può esserci un intermezzo
                p.ora.t += .3; p.tempo()
            self.fail(chiave)
        # la prima notte senza caccia non si parla di prede, e a chi deve solo guardare non si dice «decidi»
        p, g = crea('lupo', 'lupo', *['contadino'] * 6, notte='occhi', prima_notte='guardano')
        self.assertEqual([fino(p, k) for k in ('apre_', 'sollecito', 'chiude_')], ['apre_branco_digiuno', 'sollecito_guarda', 'chiude_branco_digiuno'])
        p, g = crea('lupo', *['contadino'] * 6, notte='occhi', prima_notte='guardano'); self.assertEqual(fino(p, 'apre_'), 'apre_lupo_digiuno')
        p, g = crea('lupo', 'lupo', *['contadino'] * 6, notte='occhi'); self.assertEqual([fino(p, k) for k in ('apre_', 'sollecito', 'chiude_')], ['apre_branco', 'sollecito_branco', 'chiude_branco'])
        # un annuncio e un saluto, sempre senza nomi: quelli si leggono sullo schermo
        p, g = crea('lupo', 'cacciatore', *['contadino'] * 7); notte(p, {g[0]: g[2], g[1]: g[3]}); alba(p); self.assertEqual(dette(p), ['alba_molti', 'addio_molti'])
        p, g = crea('lupo', *['contadino'] * 7); notte(p, {g[0]: g[1]}); alba(p); self.assertEqual(dette(p), ['alba_uno', 'addio_notte'])
        p, g = crea('lupo', *['contadino'] * 7, ballottaggio='parita'); notte(p, {g[0]: g[1]}); alba(p); vota(p, {g[0]: g[2], g[2]: g[0]}); self.assertEqual(dette(p), ['eliminato', 'addio_rogo'])
        p, g = crea('lupo', *['contadino'] * 7); notte(p, {g[0]: g[1]}); alba(p)
        # ai morti si ricorda una volta sola che votano ancora
        p.avanti(); p.avanti(); self.assertEqual(dette(p), ['voto', 'anche_morti'])
        p.forza(); self.assertEqual((p.fase, dette(p)), ('voto', ['ultimo_voto'])); p.forza(); self.assertEqual(p.fase, 'esito'); p.avanti(); self.assertEqual(dette(p), ['notte']); notte(p, {g[0]: g[2]}); alba(p); p.avanti(); p.avanti(); self.assertEqual(dette(p), ['voto'])
        # se nessuno è morto non si dice che siete sempre di meno
        p, g = crea('lupo', *['contadino'] * 7); p.forza(); p.forza(); p.avanti(); p.avanti(); p.forza(); p.avanti(); self.assertEqual((p.turno, dette(p)), (2, ['notte_tutti']))

    def test_termina_la_partita(self):
        ruoli = ['lupo', 'lupo', 'gufo', 'veggente', 'cavaliere', *['contadino'] * 5]
        def chiusa(p):
            p.termina(); self.assertEqual((p.fase, p.fine), ('fine', 'interrotta')); self.assertFalse(p.attesi() or p.sospesa or p.pausa or p.scadenza)
            for x in p.giocatori:
                v = p.vista(x); self.assertEqual((v['vince'], v['vincitori']), ('interrotta', [])); self.assertTrue(all('ruolo' in y for y in v['giocatori'])); json.dumps(v)
            detto = [re.sub(r'-\d+$', '', v['file']) for v in p.narr['voci']]; passo = p.passo; p.ora.t += 900; p.tempo(); self.assertEqual((p.fase, p.passo), ('fine', passo), 'più niente si muove')
            q = Partita('X', ora=p.ora); q.riprendi_da(json.loads(json.dumps(p.copia()))); self.assertEqual(q.fine, 'interrotta')
            p.rivincita(); self.assertEqual((p.fase, p.fine), ('lobby', None)); p.termina(); self.assertEqual(p.fase, 'lobby'); p.inizia(); self.assertEqual(p.fase, 'ruoli'); return detto
        p, g = crea(*ruoli, notte='occhi'); self.assertEqual(p.fase, 'notte'); self.assertEqual(chiusa(p), ['aprite', 'interrotta'])  # al buio bisogna prima far aprire gli occhi
        p, g = crea(*ruoli, notte='occhi'); p.linea(p.g(p.host), False); p.ora.t += 60; p.tempo(); self.assertTrue(p.sospesa); self.assertEqual(chiusa(p), ['interrotta'])
        p, g = crea(*ruoli); self.assertEqual(chiusa(p), ['interrotta'])
        p, g = crea(*ruoli); notte(p); self.assertEqual(chiusa(p), ['interrotta'])
        for passi in range(3):
            p, g = crea(*ruoli); notte(p); alba(p)
            for _ in range(passi): p.avanti()
            if passi == 1: p.ferma_o_riprendi()
            self.assertEqual(p.fase, ('alba', 'giorno', 'voto')[passi]); self.assertEqual(chiusa(p), ['interrotta'])
        p, g = crea('lupo', *['contadino'] * 5); g[0].vivo = False; p.fase = 'alba'; p._controlla_fine(); p.termina(); self.assertEqual(p.fine, 'buoni', 'già vinta: vale il risultato vero')

    def test_segreti(self):
        p, g = crea('lupo', 'lupo', 'gufo', 'strega', 'indemoniato', 'massone', 'massone', 'contadino', 'contadino', 'contadino', 'veggente')
        noti = lambda x: {c['id'] for c in p.vista(x)['io']['compagni']}
        self.assertEqual(noti(g[0]), {g[1].id, g[2].id}); self.assertEqual(noti(g[2]), set())
        self.assertEqual(noti(g[5]), {g[6].id})
        for i in (3, 4, 7, 10): self.assertEqual(noti(g[i]), set())
        self.assertTrue(all('ruolo' not in x for x in p.vista(g[0])['giocatori']))
        g[7].vivo = False
        self.assertFalse(any('ruolo' in x for x in p.vista(g[7])['giocatori']), 'i morti votano ancora: non devono sapere')
        p.regole['morti'] = 'guardano'; self.assertFalse(any('ruolo' in x for x in p.vista(g[7])['giocatori']), 'nemmeno chi resta a guardare')
        self.assertNotIn('ruolo_morti', REGOLE)

    def test_forza_senza_assenti(self):
        p, g = crea('lupo', *['contadino'] * 5); p.forza(); self.assertEqual(p.morti_alba, []); p.forza(); p.avanti(); p.avanti(); p.forza()
        self.assertIsNone(p.esito['eliminato']); p.avanti(); self.assertEqual(p.fase, 'notte')

    def test_tempo(self):
        p, g = crea('lupo', *['contadino'] * 5); notte(p, {g[0]: g[1]}); alba(p); p.avanti()
        t = p.scadenza
        def a(x): p.ora.t = x; return p.tempo()
        self.assertFalse(a(t - 100)); self.assertTrue(a(t - 50)); self.assertFalse(a(t - 40))
        p.ferma_o_riprendi(); self.assertFalse(a(t + 100)); p.ferma_o_riprendi(); self.assertAlmostEqual(p.scadenza, t + 140)
        self.assertTrue(a(t + 141)); self.assertEqual(p.fase, 'voto')

    def test_composizioni(self):
        for n in range(5, 19):
            c = composizione_consigliata(n); s = sum(c.values())
            self.assertTrue(s <= n and c['lupo'] * 2 < n, n); self.assertIn(c['massone'], (0, 2))
        self.assertEqual(len(_CR := composizione_consigliata(10)) and sum(composizione_consigliata(10).values()), 9)

    def test_nomi_e_volti(self):
        p = Partita('X'); p.entra('Bianca')
        for a in ('bianca', '  '):
            with self.assertRaises(Errore): p.entra(a)

    def test_volti_e_tinte(self):
        img = Path(__file__).parent.parent / 'public/img'; self.assertEqual({f.stem[9:] for f in img.glob('ritratto-*.webp')}, set(VOLTI))
        p = Partita('X'); p.entra('Bianca', True)
        for i in range(MAX_GIOCATORI - 1): p.entra(f'G{i}')
        facce = lambda: [g.volto for g in p.giocatori[1:]]; self.assertEqual((len(set(facce())), set(facce()) - set(VOLTI)), (MAX_GIOCATORI - 1, set()))  # facce a caso, mai due uguali finché bastano
        for g in p.giocatori[2:9]: p.esci(g)
        for i in range(7): p.entra(f'Z{i}')
        self.assertEqual(len({g.tinta for g in p.giocatori}), MAX_GIOCATORI)  # mai due iniziali dello stesso colore
        self.assertEqual(len(set(facce())), MAX_GIOCATORI - 1); p.inizia()
        for g in p.giocatori: self.assertEqual([x['volto'] for x in p.vista(g)['giocatori']], [x.volto for x in p.giocatori])  # le facce si vedono sempre
        self.assertGreater(len({Partita('X').entra('A').volto for _ in range(60)}), 8)

    def test_voti_in_diretta(self):
        p, g = self._al_voto(7); v = p.vivi(); p.scegli(v[0], v[1].id); p.scegli(v[2], v[1].id)
        self.assertEqual(p.vista(v[3])['conta'], {v[1].id: 2}); self.assertEqual(p.vista(v[0])['scelta'], v[1].id)
        self.assertEqual(p.vista(v[3])['voti'], {v[0].id: v[1].id, v[2].id: v[1].id})  # le palline: chi ha votato chi
        p.regole['voti'] = 'anonimi'; self.assertNotIn('voti', p.vista(v[3])); self.assertEqual(p.vista(v[3])['conta'], {v[1].id: 2})  # quanti, non chi
        p.regole.update(voti='palesi', voto_diretto='no'); self.assertFalse({'conta', 'voti'} & set(p.vista(v[3])))
        p, g = crea('lupo', *['contadino'] * 6); p.scegli(g[0], g[1].id); self.assertNotIn('conta', p.vista(g[2]))  # di notte nessuno sa nulla

    def test_un_minuto_in_piu(self):
        p, g = crea('lupo', 'veggente', *['contadino'] * 5, notte='occhi', prima_notte='uccidono')
        while not p.azione(g[0]): p.ora.t += .3; p.tempo()
        t = p.scadenza; self.assertGreater(t, p.ora.t + 59)
        p.piu_tempo(g[2]); self.assertEqual(p.scadenza, t)  # non tocca a lui: non succede nulla
        p.ora.t = t - 10; p.tempo(); self.assertTrue(p.chiamata['sollecitato'])
        p.piu_tempo(g[0]); self.assertAlmostEqual(p.scadenza, t + 60); self.assertFalse(p.chiamata['sollecitato']); p.ora.t = t + 5; p.tempo(); self.assertIsNotNone(p.azione(g[0]))
        for _ in range(9): p.piu_tempo(g[0])
        self.assertAlmostEqual(p.scadenza, p.ora.t + 300)  # c'è un limite: gli altri aspettano a occhi chiusi
        p, g = crea('lupo', *['contadino'] * 6); p.forza(); p.forza(); p.avanti(); t = p.scadenza; p.piu_tempo(p.g(p.host)); self.assertAlmostEqual(p.scadenza, t + 60)
        with self.assertRaises(Errore): p.piu_tempo(next(x for x in p.giocatori if x.id != p.host))

    def test_frasi_senza_ripetizioni(self):
        p = Partita('X'); k = 'chiudete'; tutte = [i for i in range(len(FRASI[k])) if (AUDIO / f'{k}-{i}.mp3').exists()]; ultima = None
        for giro in range(20):
            dette = []
            for _ in tutte: p.carica = None; dette.append(p._frase(k)['file'])
            self.assertEqual(len(set(dette)), len(tutte)); self.assertNotEqual(dette[0], ultima); ultima = dette[-1]
        self.assertFalse([t for v in FRASI.values() for t in v if t.startswith('(')])  # il tono non si legge e non si dice

    def test_annuncio_e_saluto_non_stonano(self):
        frasi = {f'{k}-{i}' for k, v in FRASI.items() for i in range(len(v))}; self.assertEqual({x for a, b in STONANO.items() for x in (a, *b)} - frasi, set())
        for prima, dopo in (('alba_uno', 'addio_notte'), ('alba_molti', 'addio_molti'), ('eliminato', 'addio_rogo')):
            coppie = set()
            for seme in range(80):
                p = Partita('X', rng=random.Random(seme))
                for _ in range(10): p.narra('notte'); a, b = (v['file'] for v in p._discorso([prima, dopo])); coppie.add((a, b)); self.assertNotIn(b, STONANO.get(a, ()))
            self.assertEqual({a for a, _ in coppie}, {f'{prima}-{i}' for i in range(len(FRASI[prima]))}); self.assertEqual({b for _, b in coppie}, {f'{dopo}-{i}' for i in range(len(FRASI[dopo]))})  # si sentono tutte

    def test_a_distanza_niente_frasi_da_tavolo(self):
        self.assertEqual(DA_VICINO - {f'{k}-{i}' for k, v in FRASI.items() for i in range(len(v))}, set())
        for dove in ('insieme', 'distanza'):
            p = Partita('X', rng=random.Random(4), regole=dict(dove=dove)); dette = {p._frase(k)['file'] for k in {x.rsplit('-', 1)[0] for x in DA_VICINO} for _ in range(60)}
            self.assertEqual(dette & DA_VICINO, DA_VICINO if dove == 'insieme' else set()); self.assertEqual(len(dette), sum(len(FRASI[k]) for k in {x.rsplit('-', 1)[0] for x in DA_VICINO}) - (0 if dove == 'insieme' else len(DA_VICINO)))

    def test_toni_graduali(self):
        r, usate, fra, attaccate = random.Random(3), Counter(), [], []
        for _ in range(25):
            p = Partita('X', rng=r, ora=Ora(), regole=dict(notte='occhi')); visto = 0; prima = None
            for v in VOLTI[:r.randint(9, 12)]: p.entra(v.title())
            p.inizia()
            for _ in range(6000):
                if p.narr['n'] != visto:
                    visto = p.narr['n']; toni = [CARICA[v['file']] for v in p.narr['voci']]; usate.update(v['file'] for v in p.narr['voci'])
                    attaccate += [abs(b - a) for a, b in zip(toni, toni[1:])]; fra += [abs(toni[0] - prima)] if prima else []; prima = toni[-1]
                if p.fase == 'fine': break
                p.ora.t += 1; p.tempo()
                if p.fase in ('alba', 'giorno', 'esito', 'difesa') and r.random() < .3: p.avanti()
                for g in p.attesi():
                    if r.random() < .3:
                        a = p.azione(g)
                        if a: p.scegli(g, next(iter(p.vista(g).get('branco', {}).values()), None) or r.choice(a['bersagli']))
                        else: p.visto(g)
        self.assertLess(max(attaccate), 5); self.assertLess(sorted(attaccate)[int(len(attaccate) * .95)], 3.1); self.assertLess(sorted(fra)[int(len(fra) * .95)], 4.6)
        notte = [CARICA[f] for f in usate if f.startswith(('apre_', 'chiude_'))]; self.assertTrue(min(notte) < -21 and max(notte) > -15)  # i toni restano tutti, dal sussurro alla voce piena

    def test_tre_lupi_tre_carte(self):
        for n in (2, 3, 4):
            for _ in range(60):
                p, g = crea(*['lupo'] * n, *['contadino'] * 9); viste = Counter()
                p.fase = 'lobby'; p.comp = {r: n if r == 'lupo' else 0 for r in SPECIALI}; p.inizia()
                viste.update(x.carta for x in p.giocatori if x.ruolo == 'lupo')
                self.assertEqual(len(viste), min(n, 3)); self.assertLessEqual(max(viste.values()), 1 if n <= 3 else 2)

    def test_cade_chi_conduce(self):
        p, g = crea('lupo', 'veggente', *['contadino'] * 5, notte='occhi', prima_notte='uccidono'); capo = p.g(p.host)
        while not p.azione(g[0]): p.ora.t += .3; p.tempo()
        t, narr = p.scadenza, p.narr; p.linea(capo, False)
        p.ora.t += 3; self.assertFalse(p.tempo()); p.linea(capo, True); p.ora.t += 5; self.assertFalse(p.tempo()); self.assertFalse(p.sospesa)  # un attimo di rete ballerina non ferma nulla
        p.linea(capo, False); p.ora.t += 6; self.assertTrue(p.tempo()); self.assertTrue(p.sospesa and p.pausa); self.assertEqual(p.narr, narr)  # nessun altro telefono parla al posto del suo
        altro = next(x for x in p.giocatori if x is not capo)
        p.ora.t += 900; self.assertFalse(p.tempo()); p.linea(capo, True); p.ora.t += .3; self.assertTrue(p.tempo()); self.assertFalse(p.sospesa or p.pausa)
        self.assertTrue(p.narr['voci'][0]['file'].startswith('ripresa-')); self.assertEqual(p.narr['voci'][1:], narr['voci']); self.assertGreater(p.scadenza - p.ora.t, t - p.ora.t); self.assertIsNotNone(p.azione(g[0]))
        p.torna_muto(altro); self.assertFalse(p.sospesa); p.torna_muto(capo); self.assertTrue(p.sospesa); p.ora.t += .3; self.assertTrue(p.tempo()); self.assertFalse(p.sospesa); self.assertTrue(p.narr['voci'][0]['file'].startswith('ripresa-'))
        p.linea(capo, False); p.ora.t += 6; p.tempo()
        with self.assertRaises(Errore): p.linea(capo, True) or p.prendi_comando(altro)
        p.linea(capo, False); p.prendi_comando(altro); p.ora.t += .3; self.assertTrue(p.tempo()); self.assertFalse(p.sospesa); self.assertEqual(p.host, altro.id)  # qualcuno prende il posto: si riparte subito

    def test_si_aspetta_chi_e_caduto(self):
        p, g = crea('lupo', 'veggente', *['contadino'] * 5, notte='occhi', prima_notte='uccidono')
        while not p.azione(g[0]): p.ora.t += .3; p.tempo()
        if g[0].id == p.host: p.host = g[2].id
        t = p.scadenza; p.linea(g[0], False)
        while p.chiamata['stato'] == 'agisce': p.ora.t += .3; p.tempo()
        self.assertAlmostEqual(p.ora.t - t, 60, delta=2)

    def test_salvataggio(self):
        import salvataggio
        r = random.Random(5); fasi = Counter()
        for giro in range(25):
            p = Partita('ABCD', rng=r, ora=Ora(), regole=dict(notte=r.choice(['occhi', 'insieme']))); n = r.randint(5, 14)
            for i in range(n): p.entra(f'G{i}', None)
            p.inizia()
            for _ in range(4000):
                if p.fase == 'fine': break
                p.ora.t += 1; p.tempo()
                if p.fase in ('alba', 'giorno', 'esito', 'difesa') and r.random() < .3: p.avanti()
                for g in p.attesi():
                    if r.random() < .3:
                        a = p.azione(g)
                        if a: p.scegli(g, next(iter(p.vista(g).get('branco', {}).values()), None) or r.choice(a['bersagli']))
                        else: p.visto(g)
                if r.random() < .012:  # il server muore e rinasce: la partita continua uguale su un'altra Partita
                    fasi[p.fase] += 1; viste = {g.id: json.dumps(p.vista(g) | dict(narr=0, scadenza=0, pausa=0, sospesa=0), sort_keys=True, default=sorted) for g in p.giocatori}
                    d = salvataggio.apri(salvataggio.chiudi(p.copia())); t = p.ora.t; q = Partita('ABCD', rng=r, ora=Ora()); q.ora.t = t + 200; q.riprendi_da(d); resta = p.scadenza and p.scadenza - t
                    for g in q.giocatori: self.assertFalse(g.online); q.linea(g, True)
                    self.assertEqual({g.id: json.dumps(q.vista(g) | dict(narr=0, scadenza=0, pausa=0, sospesa=0), sort_keys=True, default=sorted) for g in q.giocatori}, viste)
                    if q.fase != 'fine': q.ora.t += .3; self.assertTrue(q.tempo()); self.assertFalse(q.sospesa or q.pausa)
                    if resta: self.assertGreaterEqual(q.scadenza - q.ora.t, resta - 1)  # il tempo del buio non si perde
                    p = q
            self.assertEqual(p.fase, 'fine')
        self.assertGreater(len(fasi), 5)
        buona = salvataggio.chiudi(p.copia()); self.assertIsNone(salvataggio.apri(buona[:40] + ('A' if buona[40] != 'A' else 'B') + buona[41:])); self.assertIsNone(salvataggio.apri('x'))
        self.assertNotIn('ruolo', buona)

    def test_ogni_carta_ha_i_suoi_strati(self):
        img = Path(__file__).parent.parent / 'public/img'; carte = {c for r in RUOLI.values() for c in r['carte']}
        for s in ('carta', 'mini', 'cornice', 'sfondo', 'figura', 'mappe'): self.assertEqual({f.stem[len(s) + 1:] for f in img.glob(f'{s}-*.webp')} - {'retro'}, carte, s)

    def test_partite_casuali(self):
        with ProcessPoolExecutor(8) as ex:
            esiti = sum(ex.map(partite_casuali, [range(i, 400, 8) for i in range(8)]), Counter())
        print('\nesiti di partite casuali:', dict(esiti))
        self.assertTrue({'buoni', 'lupi', 'pazzo', 'criceto'} <= set(esiti))

def partite_casuali(semi):
    import server; from amici import ricomponi
    esiti = Counter()
    for seme in semi:
        fili = {}  # i telefoni, finti: ciascuno riceve solo i cambiamenti e deve ritrovarsi con lo stato giusto
        r = random.Random(seme); p = Partita('R', r, {k: r.choice(list(v[1])) for k, v in REGOLE.items()}, Ora()); n = r.randint(5, 18)
        for i in range(n): p.entra(f'G{i}', r.random() < .5)
        if r.random() < .5:
            for _ in range(12): p.cambia_comp(r.choice(SPECIALI), r.choice((1, -1)))
            if p.problema(): continue
        p.inizia()
        for _ in range(5000):
            if p.fase == 'fine': break
            for x in p.giocatori:  # nessun telefono deve ricevere ruoli che non gli spettano
                v = p.vista(x); testo = json.dumps(v)
                if seme % 8 == 0:
                    ws, intero = fili.setdefault(x.id, (SimpleNamespace(stato=None, brevi=True), {})); m = server.novita(ws, json.loads(testo) | dict(adesso=1), False)
                    if m: ricomponi(json.loads(m), intero)
                    assert intero == json.loads(testo) | dict(adesso=1), (seme, x.id)
                if p.fase != 'fine': assert not any('ruolo' in y for y in v['giocatori'])
                assert ('parlo' in v) == (p.regole['dove'] == 'distanza') and not (v.get('parlo') and (p.fase in ('notte', 'visioni') or not x.vivo and p.fase != 'fine' or p.fase == 'difesa' and x.id != p.difesa['chi']))
            att = [x for x in p.attesi() if x not in p.in_fila()]  # chi è morto per ultimo aspetta che abbiano votato gli altri
            if not att and p.fase == 'notte': scorri(p); continue
            if not att: p.avanti(); continue
            g = r.choice(att)
            if p.fase == 'difesa':  # ha finito, lo interrompe chi conduce, o scade il tempo
                c = r.random(); esiti['difese'] += 1
                if c < .4: p.visto(g)
                elif c < .7: p.avanti()
                else: p.ora.t = p.scadenza + .1; assert p.tempo()
                continue
            if p.fase in ('ruoli', 'visioni') or p.vista(g).get('visione'): p.visto(g); continue
            a = p.azione(g); assert a['bersagli'], (seme, a, g.ruolo)
            if p.fase == 'voto' and r.random() < .03: p.forza(); esiti['saltati'] += 1; continue  # chi conduce non aspetta chi manca
            b = r.choice(a['bersagli'])
            if a['tipo'] == 'sbrana' and p.vista(g)['branco']: b = next(iter(p.vista(g)['branco'].values()))
            p.scegli(g, None if a['salta'] and r.random() < .6 else b)
        assert p.fase == 'fine', seme
        json.dumps(p.vista(p.giocatori[0])); esiti[p.fine] += 1
    return esiti

class Foto(unittest.TestCase):
    def test_solo_foto_piccole_e_vere(self):
        import base64, server
        b = b'\xff\xd8\xff' + bytes(5000); t = base64.b64encode(b).decode()
        self.assertEqual(server.leggi_foto('data:image/jpeg;base64,' + t), b); self.assertIsNone(server.leggi_foto(None)); self.assertIsNone(server.leggi_foto(''))
        for no in ('ciao', base64.b64encode(b'<svg onload=x>').decode(), base64.b64encode(b + bytes(99000)).decode(), ['x'], 5):
            with self.assertRaises(Errore): server.leggi_foto(no)

    def test_una_foto_per_volta(self):
        import server
        p = Partita('FOTO'); g = p.entra('Ada', True); b = b'\xff\xd8\xff1'
        try:
            server.appendi(p, g, b); prima = g.foto; self.assertEqual((server.album['FOTO'], g.volto), ({prima: b}, None)); self.assertNotIn(b, str(p.copia()).encode())
            server.appendi(p, g, b); self.assertNotEqual(g.foto, prima); self.assertEqual(list(server.album['FOTO']), [g.foto])
            server.appendi(p, g, None); self.assertEqual(server.album['FOTO'], {}); self.assertIsNone(g.foto); self.assertIn(g.volto, VOLTI)
        finally: server.album.pop('FOTO', None)

class Rete(unittest.TestCase):
    """Il server visto dai telefoni: file presi da GitHub, dito dei lupi, villaggi che si addormentano."""
    def prova(self, giro):
        import asyncio, server
        from aiohttp.test_utils import TestClient, TestServer
        async def tutto():
            async with TestServer(server.crea_app()) as s, TestClient(s) as c: await asyncio.wait_for(giro(c), 20)
        prima = server.DEPOSITO, getattr(server, 'PAROLA', ''); server.DEPOSITO = server.PAROLA = ''
        try: asyncio.run(tutto())
        finally: server.DEPOSITO, server.PAROLA = prima; server.altrove.clear(); server.stanze.clear(); server.fili.clear()

    async def fino_a(self, ws, t):
        while True:
            m = await ws.receive_json()
            if m['t'] == t: return m

    def test_da_github_solo_i_file_identici(self):
        import server
        from aiohttp import web
        from aiohttp.test_utils import TestServer
        nostre = server.impronte(); voce, brano, altra = 'audio/notte-0.mp3', next(k for k in nostre if k.startswith('musica/')), 'audio/notte-1.mp3'
        async def giro(c):
            tabella = {voce: nostre[voce], brano: nostre[brano], altra: 'abc', 'audio/inventato-0.mp3': '1', '../server.py': '2'}
            async def dai(req): return web.json_response(tabella) if tabella is not None else web.Response(status=404)
            app = web.Application(); app.router.add_get('/impronte.json', dai)
            async with TestServer(app) as git:
                server.DEPOSITO = str(git.make_url('/')); self.assertTrue(await server.confronta()); self.assertEqual(set(server.altrove), {voce, brano})
                v = {x['file']: x['clip'] for x in server.clip(dict(voci=[dict(testo='', file='notte-0'), dict(testo='', file='notte-1'), dict(testo='', file='mai-9')]))['voci']}
                self.assertEqual(v, {'notte-0': f'{server.DEPOSITO}{voce}?{nostre[voce]}', 'notte-1': f'/{altra}?{nostre[altra]}', 'mai-9': None})
                r = await (await c.get('/api/ruoli')).json(); brani = [u for x in r['musica'].values() for u in x]; self.assertEqual([u for u in brani if u.startswith('http')], [f'{server.DEPOSITO}{brano}?{nostre[brano]}'])
                pagina = await c.get('/'); html = await pagina.text(); self.assertIn('data-cartella="/static/img/"', html); self.assertIn(f'data-deposito="{server.DEPOSITO}"', html); self.assertEqual(pagina.headers['Referrer-Policy'], 'same-origin')
                tabella.update(nostre); await server.confronta(); self.assertEqual(set(server.altrove), set(nostre)); self.assertIn(f'data-cartella="{server.DEPOSITO}img/"', await (await c.get('/')).text())
                tabella = None; self.assertFalse(await server.confronta()); self.assertEqual(server.altrove, {})  # Pages spento: si torna a questo server
                tabella = dict(nostre); await server.confronta(); self.assertTrue(server.altrove)
            self.assertFalse(await server.confronta()); self.assertEqual(server.altrove, {})  # GitHub irraggiungibile
            self.assertIn('data-deposito=""', await (await c.get('/')).text())
        self.prova(giro)

    def test_il_dito_lo_vede_solo_il_branco(self):
        import asyncio, server
        p, g = crea('lupo', 'lupo', 'gufo', *['contadino'] * 5); server.stanze[p.codice] = p
        async def giro(c):
            server.stanze[p.codice] = p
            async with c.ws_connect('/ws') as a, c.ws_connect('/ws') as b, c.ws_connect('/ws') as x:
                for ws, chi in ((a, g[0]), (b, g[1]), (x, g[3])): await ws.send_json(dict(t='torna', codice=p.codice, token=chi.token)); await self.fino_a(ws, 'stato')
                async def vuota():
                    for ws in (a, b, x):
                        try:
                            while True: await asyncio.wait_for(ws.receive_json(), .6)
                        except asyncio.TimeoutError: pass
                await vuota()
                await a.send_json(dict(t='indica', id=g[4].id, passo=p.passo)); s = (await self.fino_a(b, 'stato'))['s']; self.assertEqual((s['indicati'], s['branco']), ({g[0].id: g[4].id}, {}))
                self.assertEqual((await self.fino_a(a, 'stato'))['s']['indico'], g[4].id)
                with self.assertRaises(asyncio.TimeoutError): await asyncio.wait_for(x.receive_json(), .6)  # agli altri non arriva niente, nemmeno un segnale
                for brutto in ('boh', g[1].id, g[2].id, ['x'], 5): await a.send_json(dict(t='indica', id=brutto, passo=p.passo))
                await x.send_json(dict(t='indica', id=g[4].id, passo=p.passo)); await a.send_json(dict(t='indica', id=g[5].id, passo=p.passo - 1)); await vuota(); self.assertEqual(p.indicati, {g[0].id: g[4].id})
        self.prova(giro)

    def test_le_copie_vanno_a_pochi_e_a_ogni_fase_a_tutti(self):
        import asyncio, server
        async def giro(c):
            p, g = crea('lupo', 'lupo', *['contadino'] * 4); server.stanze[p.codice] = p; fili, copie = [], Counter()
            async def ascolta(i, ws):
                async for m in ws:
                    if m.json()['t'] == 'salva': copie[i] += 1
            for i, x in enumerate(g):
                ws = await c.ws_connect('/ws'); await ws.send_json(dict(t='torna', brevi=True, codice=p.codice, token=x.token)); await self.fino_a(ws, 'stato'); fili.append((ws, asyncio.create_task(ascolta(i, ws))))
            await asyncio.sleep(.7); self.assertEqual([copie[i] for i in range(6)], [1] * 6)  # chi arriva ne ha subito una
            copie.clear(); await fili[4][0].send_json(dict(t='scegli', passo=p.passo, id=p.azione(g[4])['bersagli'][0])); await asyncio.sleep(1); self.assertFalse(copie); await asyncio.sleep(2.5); self.assertEqual(set(copie), {0, 1})
            copie.clear(); p.fase = 'visioni'; await server.diffondi(p); await asyncio.sleep(.7); self.assertEqual([copie[i] for i in range(6)], [1] * 6)
            copie.clear(); await server.metti_in_salvo(p, tutti=True); await asyncio.sleep(.2); self.assertEqual([copie[i] for i in range(6)], [1] * 6)
            for ws, t in fili: await ws.close(); await t
        self.prova(giro)

    def test_a_chi_non_cambia_niente_non_arriva_niente(self):
        import asyncio, server
        async def giro(c):
            async with c.ws_connect('/ws') as a, c.ws_connect('/ws') as b:
                await a.send_json(dict(t='crea', brevi=True, nome='Ada')); io = await self.fino_a(a, 'benvenuto'); s = (await self.fino_a(a, 'stato'))['s']
                await b.send_json(dict(t='entra', brevi=True, nome='Bea', codice=io['codice'])); self.assertEqual(len((await self.fino_a(b, 'stato'))['s']['giocatori']), 2)
                m = await self.fino_a(a, 'cambia'); self.assertIn('giocatori', m['s']); self.assertNotIn('regole', m['s']); self.assertEqual(m['via'], [])
                while True:
                    try: await asyncio.wait_for(b.receive_json(), .6)
                    except asyncio.TimeoutError: break
                await b.send_json(dict(t='avanti', passo=-1)); self.assertEqual(set((await self.fino_a(b, 'cambia'))['s']), {'adesso'})  # a chi tocca si risponde sempre
                with self.assertRaises(asyncio.TimeoutError): await asyncio.wait_for(self.fino_a(a, 'cambia'), .5)
        self.prova(giro)

    def test_difese_del_server(self):
        import server
        from aiohttp import WSServerHandshakeError
        async def giro(c):
            r = await c.get('/'); h = r.headers
            for k in ('X-Content-Type-Options', 'X-Frame-Options', 'Strict-Transport-Security', 'Permissions-Policy', 'Content-Security-Policy', 'Cross-Origin-Resource-Policy'): self.assertIn(k, h)
            self.assertIn('noindex', h['X-Robots-Tag']); self.assertIn("frame-ancestors 'none'", h['Content-Security-Policy']); self.assertNotIn("'unsafe-inline'", h['Content-Security-Policy'].split('style-src')[0])
            self.assertNotRegex(await r.text() + (server.PUB / 'app.js').read_text('utf8'), r'\son(click|error|load)="')  # la pagina non li eseguirebbe
            for che in ('media-src', 'img-src'): self.assertRegex(h['Content-Security-Policy'], che + r" 'self' data: blob:")  # il silenzio che sblocca la musica, le foto appena scattate
            casa = str(c.make_url('/')).rstrip('/')
            async with c.ws_connect('/ws', headers={'Origin': casa}) as ws:
                for brutto in ('[' * 50000, '[1]', '"x"', '{"t":"crea","nome":{"a":1},"foto":5}', '{"t":["x"]}', 'null'): await ws.send_str(brutto)
                await ws.send_json(dict(t='ping')); await self.fino_a(ws, 'pong')  # niente l'ha buttato giù
            for altro in ('https://altrove.example', 'null'):
                with self.assertRaises(WSServerHandshakeError) as e: await c.ws_connect('/ws', headers={'Origin': altro})
                self.assertEqual(e.exception.status, 403)
            for via in ('/static/../server.py', '/static/%2e%2e/server.py', '/static/..%2fserver.py', '/audio/%2e%2e/%2e%2e/.env', '/.env', '/.git/config', '/server.py'): self.assertIn((await c.get(server.web.Request and __import__('yarl').URL(via, encoded=True))).status, (400, 404), via)
            js = await c.get('/static/app.js', headers={'Accept-Encoding': 'gzip'}); self.assertEqual(js.headers['Content-Encoding'], 'gzip'); self.assertEqual(await js.read(), (server.PUB / 'app.js').read_bytes())
            self.assertIn('immutable', (await c.get('/api/ruoli' + server.prepara_ruoli()[1])).headers['Cache-Control']); self.assertEqual((await c.get('/api/ruoli')).headers['Cache-Control'], 'no-cache')
        self.prova(giro)

    def test_codici_a_caso_e_tetto_di_traffico(self):
        import server
        async def giro(c):
            h = {'CF-Connecting-IP': '9.9.9.9'}; veri = [(await (await c.get(f'/api/stanza/Z{i:03}', headers=h)).json()) for i in range(41)]
            self.assertEqual(veri[39], {'esiste': False}); self.assertIn('errore', veri[40])
            async with c.ws_connect('/ws', headers=h) as ws: await ws.send_json(dict(t='entra', nome='Ada', codice='ZZZZ')); self.assertEqual((await ws.receive_json())['t'], 'errore')
            self.assertEqual(await (await c.get('/api/stanza/ZZZZ', headers={'CF-Connecting-IP': '8.8.8.8'})).json(), {'esiste': False})  # gli altri non ne risentono
            a, b = ({'CF-Connecting-IP': f'2001:db8:1:2::{x}'} for x in (1, 2)); self.assertEqual(*(server.chi_chiama(type('R', (), dict(headers=x, remote=''))) for x in (a, b)))  # una casa sola, tanti indirizzi
            server.altrove['app.js'] = 'https://altrove.example/app.js'; server.speso['7.7.7.7'] = server.AL_GIORNO + 1; h = {'CF-Connecting-IP': '7.7.7.7'}
            r = await c.get('/static/app.js', headers=h, allow_redirects=False); self.assertEqual((r.status, r.headers['Location']), (302, 'https://altrove.example/app.js')); self.assertEqual((await c.get('/', headers=h)).status, 429); self.assertEqual((await c.get('/')).status, 200)
            self.assertGreater(server.speso['127.0.0.1'], 2000); self.assertEqual(await (await c.get('/robots.txt')).text(), 'User-agent: *\nAllow: /$\nDisallow: /\n')
        try: self.prova(giro)
        finally: server.sbagli.clear(); server.speso.clear()

    def test_a_distanza_si_sente_solo_chi_puo_parlare(self):
        import asyncio, server
        async def giro(c):
            p, g = crea('lupo', 'veggente', *['contadino'] * 4); server.stanze[p.codice] = p; fili = []
            for x in g[:3]: ws = await c.ws_connect('/ws'); fili.append(ws); await ws.send_json(dict(t='torna', brevi=True, codice=p.codice, token=x.token)); await self.fino_a(ws, 'stato')
            a, b, x = fili
            async def arriva(ws, t, entro=.5):
                try: return await asyncio.wait_for(self.fino_a(ws, t), entro)
                except asyncio.TimeoutError: return None
            # nella stessa stanza niente segnali, niente voci, e l'audio resta a chi conduce
            await a.send_json(dict(t='segnale', a=g[1].id, d=dict(ciao='x'))); await a.send_json(dict(t='parla', su=True)); await a.send_json(dict(t='ponti')); self.assertIsNone(await arriva(b, 'segnale')); self.assertIsNone(await arriva(a, 'ponti')); self.assertFalse(server.parlano)
            p.regole['dove'] = 'distanza'; await server.diffondi(p); self.assertTrue((await arriva(b, 'cambia'))['s']['narr']['voci'][0]['clip'])
            await a.send_json(dict(t='ponti')); self.assertIn('stun:', (await arriva(a, 'ponti'))['ponti'][0]['urls'][0])
            await a.send_json(dict(t='segnale', a=g[1].id, d=dict(ciao='x'))); self.assertEqual(await arriva(b, 'segnale'), dict(t='segnale', da=g[0].id, d=dict(ciao='x')))
            for d in ('testo', None, dict(o='x' * 9001), ['x']): await a.send_json(dict(t='segnale', a=g[1].id, d=d))
            for chi in ('boh', None, g[0].id, ['x']): await a.send_json(dict(t='segnale', a=chi, d=dict(ciao='x')))
            self.assertIsNone(await arriva(b, 'segnale')); self.assertIsNone(await arriva(a, 'segnale', .1))
            # di notte si tace; di giorno parlano i vivi; un morto non si sente mai, e al tramonto si spengono tutti
            await a.send_json(dict(t='parla', su=True)); self.assertEqual((await arriva(b, 'parla'))['chi'], [])
            p.fase = 'giorno'; p.scadenza = p.ora() + 60; await server.diffondi(p); g[2].vivo = False
            await x.send_json(dict(t='parla', su=True)); self.assertEqual((await arriva(b, 'parla'))['chi'], [])
            await a.send_json(dict(t='parla', su=True)); self.assertEqual((await arriva(b, 'parla'))['chi'], [g[0].id]); await b.send_json(dict(t='parla', su=True)); self.assertEqual([(await arriva(x, 'parla'))['chi'] for _ in range(3)], [[], [], [g[0].id]]); self.assertEqual((await arriva(x, 'parla'))['chi'], [g[0].id, g[1].id])
            await b.close(); self.assertEqual((await arriva(x, 'parla'))['chi'], [g[0].id]); p.fase = 'notte'; await server.diffondi(p); self.assertEqual((await arriva(x, 'parla'))['chi'], [])
            await a.close(); await x.close()
        try: self.prova(giro)
        finally: server.parlano.clear()

    def test_presentazione_aggiornata(self):
        import subprocess
        from strumenti import presentazione as pr
        casa = Path(pr.CASA); mappa = (casa / 'sitemap.xml').read_text('utf8'); prima = {x: (casa / x / 'index.html').read_bytes() for x in ('', 'en', 'regole')}
        pr.presentazione('it'); pr.presentazione('en'); pr.regole()
        for x, v in prima.items():
            self.assertEqual((casa / x / 'index.html').read_bytes(), v, 'lancia: python strumenti/presentazione.py'); t = v.decode(); self.assertIn(f'<loc>{pr.SITO}{x and x + "/"}</loc>', mappa)
            self.assertIn(f'rel="canonical" href="{pr.SITO}{x and x + "/"}"', t); self.assertNotIn('noindex', t); json.loads(re.search(r'ld\+json">(.*?)</script>', t)[1])
            for u in re.findall(r'(?:href|src)="(?!https?:|#)([^"?]+)"', t): self.assertTrue((casa / x / u).resolve().exists(), (x, u))

    def test_un_villaggio_fermo_si_addormenta_e_si_risveglia(self):
        import asyncio, server, time
        async def giro(c):
            async with c.ws_connect('/ws') as a:
                await a.send_json(dict(t='crea', nome='Ada')); io = await self.fino_a(a, 'benvenuto'); await self.fino_a(a, 'salva'); p = server.stanze[io['codice']]
                p.toccata -= 39 * 60; await asyncio.sleep(.7); self.assertFalse(a.closed); self.assertTrue(server.fili)
                await a.send_json(dict(t='ping')); await self.fino_a(a, 'pong')  # tenere la pagina aperta non vale come giocare
                p.toccata -= 2 * 60; await self.fino_a(a, 'dorme'); self.assertTrue((await a.receive()).type.name.startswith('CLOS')); self.assertEqual(server.fili, {}); self.assertIn(io['codice'], server.stanze)
            async with c.ws_connect('/ws') as a:
                await a.send_json(dict(t='torna', codice=io['codice'], token=io['token'])); await self.fino_a(a, 'stato'); await asyncio.sleep(.7); self.assertFalse(a.closed); self.assertTrue(p.giocatori[0].online)
        self.prova(giro)

    def test_nessuno_riempie_il_sito_da_solo(self):
        import server
        async def giro(c):
            async def crea_da(ip):
                async with c.ws_connect('/ws', headers={'CF-Connecting-IP': ip}) as a: await a.send_json(dict(t='crea', nome='Ada')); return (await a.receive_json())['t']
            self.assertEqual([await crea_da('1.1.1.1') for _ in range(16)], ['benvenuto'] * 15 + ['errore']); self.assertEqual(await crea_da('2.2.2.2'), 'benvenuto')
            server.MASSIMO, prima = 16, set(server.stanze); self.assertEqual(await crea_da('3.3.3.3'), 'benvenuto'); self.assertEqual(len(server.stanze), 16); self.assertEqual(len(prima - set(server.stanze)), 1)  # lascia il posto il più vecchio fra i vuoti
            server.stanze.clear(); server.MASSIMO = 1
            async with c.ws_connect('/ws') as a: await a.send_json(dict(t='crea', nome='Ada')); await a.receive_json(); self.assertEqual(await crea_da('4.4.4.4'), 'errore')  # ma mai uno dove c'è gente
            async with c.ws_connect('/ws') as a:
                for _ in range(260): await a.send_json(dict(t='ping'))
                while not (m := await a.receive()).type.name.startswith('CLOS'): self.assertEqual(m.json()['t'], 'pong')
        vero = server.MASSIMO
        try: self.prova(giro)
        finally: server.MASSIMO = vero; server.creati.clear(); self.assertEqual(server.collegati, {})

    def test_impronte_aggiornate(self):
        import server
        self.assertEqual(json.loads((server.PUB / 'impronte.json').read_text('utf8')), server.impronte(), 'lancia: python strumenti/impronte.py')

class Suoni(unittest.TestCase):
    def test_ogni_frase_arriva_col_suo_nome(self):
        """I telefoni scelgono l'effetto (ululato, tamburi, rogo, battito) dal nome della frase."""
        import server
        narr = dict(n=1, testo='x', voci=[dict(testo='x', file='prima_notte-0')])
        v = server.clip(narr)['voci'][0]
        self.assertEqual((v['file'], v['testo']), ('prima_notte-0', 'x'))
        for e in ('ululato', 'campana', 'tamburi', 'rogo', 'battito', 'grilli'):
            self.assertTrue(list((server.PUB / 'suoni').glob(e + '-*.*')), e)
        app = (server.PUB / 'app.js').read_text('utf8'); blocco = app[app.index('const SUONI'):app.index('const SCENA')]
        nomi = {n for q in re.findall(r'\[((?:\'\w+\'(?:, )?)+)\]', blocco) for n in re.findall(r'\w+', q)} | {'tocco', 'grilli'}; self.assertGreater(len(nomi), 25)
        lontani = {f.stem.rsplit('-', 1)[0] for f in (server.PUB / 'suoni/lontani').iterdir()}; intorno = blocco[blocco.index('const INTORNO'):]
        self.assertEqual({n for q in re.findall(r'che: \[([^\]]+)\]', intorno) for n in re.findall(r'\w+', q)}, lontani)  # ogni rumore di fondo ha la sua versione lontana, più piano
        ci_sono = {f.stem.rstrip('0123456789').rstrip('-') for f in (server.PUB / 'suoni').iterdir() if f.is_file()}; self.assertEqual(nomi - ci_sono, set()); self.assertEqual(ci_sono - nomi, set())  # nessun suono manca, nessuno resta muto


if __name__ == '__main__':
    unittest.main()
