"""Regole di Lupus in Fabula. Nessuna rete qui dentro: solo stato e passaggi di fase."""
import json, random, re, secrets, time
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
# una frase può cominciare con il tono fra parentesi, per esempio "(ironico) Buongiorno": serve solo a chi la registra
FRASI = {k: [re.sub(r'^\(\w+\) ', '', t) for t in v] for k, v in json.loads((BASE / 'voce' / 'frasi.json').read_text(encoding='utf8')).items()}
# quanto è piena la voce in ogni registrazione, dal sussurro (-24) alla voce tuonante (-12): la misura strumenti/livella.py
CARICA = json.loads((BASE / 'voce' / 'carica.json').read_text(encoding='utf8'))
PASSO_SUBITO, PASSO_DOPO = 3, 4.5  # quanto può cambiare fra due frasi attaccate, e fra due momenti diversi
# annunci e saluti che, uno dopo l'altro, si ripeterebbero o si contraddirebbero: «Accendete il fuoco» due volte, o le fiamme che salgono e poi aspettano
STONANO = {'alba_uno-4': {'addio_notte-2', 'addio_notte-6'}, 'alba_uno-5': {'addio_notte-7'}, 'eliminato-0': {f'addio_rogo-{i}' for i in range(5)},
           'eliminato-2': {'addio_rogo-1'}, 'eliminato-4': {'addio_rogo-1', 'addio_rogo-2', 'addio_rogo-4'}}
# frasi per chi è seduto allo stesso tavolo: a distanza non hanno senso, e si scelgono le altre
DA_VICINO = {'ruoli-0', 'ruoli-2', 'giorno-2', 'giorno-7', 'ballottaggio-2', 'intermezzo-3'}

# malvagio: come appare al veggente. squadra: con chi vince (e cosa scopre la strega).
RUOLI = {
    'lupo': dict(nome='Lupo', squadra='lupi', malvagio=True, carte=['lupo-aldrico', 'lupo-ysolda', 'lupo-griselda'],
                 testo='Ogni notte scegli una preda insieme al branco. Vincete quando siete almeno quanti tutti gli altri.'),
    'gufo': dict(nome='Gufo', squadra='lupi', malvagio=True, carte=['gufo-prospero'],
                 testo='Giochi con i lupi: loro sanno chi sei, tu non sai chi sono. Ogni notte marchi una persona: per quella notte il veggente la vedrà cattiva.'),
    'strega': dict(nome='Strega', squadra='lupi', malvagio=True, carte=['strega-malvina'],
                   testo='Giochi con i lupi, ma non vi conoscete. Ogni notte scopri se una persona sta con i buoni.'),
    'indemoniato': dict(nome='Indemoniato', squadra='lupi', malvagio=False, carte=['indemoniato-fosco'],
                        testo='Vinci se vincono i lupi, ma nessuno sa chi sei. Al veggente sembri buono.'),
    'veggente': dict(nome='Veggente', squadra='buoni', malvagio=False, carte=['veggente-selene'],
                     testo='Ogni notte scruti una persona e scopri se è buona o cattiva. Attenzione ai marchi del gufo.'),
    'medium': dict(nome='Medium', squadra='buoni', malvagio=False, carte=['medium-lazzaro'],
                   testo='La notte dopo ogni rogo gli spiriti ti dicono se il condannato era un lupo. Gufo, strega e indemoniato non contano come lupi.'),
    'cavaliere': dict(nome='Cavaliere', squadra='buoni', malvagio=False, carte=['cavaliere-baldovino'],
                      testo='Ogni notte proteggi dai lupi te o un’altra persona, mai la stessa per due notti di fila.'),
    'cacciatore': dict(nome='Cacciatore', squadra='buoni', malvagio=False, carte=['cacciatore-tancredi'],
                       testo='Hai un solo colpo in tutta la partita. Usalo nella notte che preferisci.'),
    'massone': dict(nome='Massone', squadra='buoni', malvagio=False, carte=['massone-odilia', 'massone-ermete'],
                    testo='Siete in due e vi conoscete: di almeno una persona puoi fidarti.'),
    'contadino': dict(nome='Contadino', squadra='buoni', malvagio=False, carte=['contadino-bastiano', 'contadino-ginevra'],
                      testo='Nessun potere, solo il tuo intuito. Trova i lupi e falli eliminare al voto.'),
    'pazzo': dict(nome='Pazzo', squadra='pazzo', malvagio=False, carte=['pazzo-zanni'],
                  testo='Fatti eliminare al voto: se ci riesci vinci solo tu, contro tutti.'),
    'criceto': dict(nome='Criceto Mannaro', squadra='criceto', malvagio=False, carte=['criceto-nocciolo'],
                    testo='Giochi solo per te: se sei vivo a fine partita rubi la vittoria a tutti. I lupi non possono sbranarti, ma se il veggente ti scruta muori.'),
}
SPECIALI = [r for r in RUOLI if r != 'contadino']
VOLTI = [c.split('-')[1] for r in RUOLI.values() for c in r['carte']] + ['anselmo', 'melusina']  # le facce di chi non si fa la foto, date a caso: non dicono nulla sul ruolo. Gli ultimi due non hanno una carta
MIN_GIOCATORI, MAX_GIOCATORI = 5, 18
_CRESCITA = ['lupo', 'veggente', 'cavaliere', 'contadino', 'contadino', 'contadino', 'pazzo', 'lupo', 'cacciatore', 'indemoniato',
             'criceto', 'contadino', 'contadino', 'gufo', 'lupo', 'contadino', 'strega', 'contadino']
_ESPERTI = ['lupo', 'veggente', 'cavaliere', 'medium', 'pazzo', 'indemoniato', 'cacciatore', 'lupo', 'strega', 'contadino',
            'contadino', 'gufo', 'criceto', 'contadino', 'contadino', 'lupo', 'contadino', 'contadino']
# tre modi di cominciare senza toccare niente: il mazzo segue il numero dei giocatori, e con lui le regole che servono
PARTENZE = {
    'prima': dict(nome='Prima volta', testo='Pochi ruoli, il narratore spiega come si gioca, e la prima notte non muore nessuno.', regole=dict(spiega='si', prima_notte='guardano')),
    'classica': dict(nome='Classica', testo='Il mazzo consigliato per quanti siete, con le regole di sempre.', regole=dict(spiega='no', prima_notte='uccidono')),
    'esperti': dict(nome='Esperti', testo='Tutti i ruoli che ci stanno, medium compreso.', regole=dict(spiega='no', prima_notte='uccidono')),
}

AZIONI = {
    'lupo': ('sbrana', 'Scegli la preda', 'Il branco deve indicare la stessa persona.'),
    'gufo': ('marchia', 'Chi vuoi marchiare?', 'Stanotte apparirà cattivo al veggente.'),
    'strega': ('leggi', 'Quale cuore vuoi leggere?', 'Scoprirai se sta con i buoni.'),
    'veggente': ('scruta', 'Chi vuoi scrutare?', 'La sfera ti dirà se è buono o cattivo.'),
    'cavaliere': ('proteggi', 'Chi vuoi proteggere?', 'I lupi non potranno sbranarlo.'),
    'cacciatore': ('spara', 'Vuoi usare il tuo colpo?', 'Ne hai uno solo in tutta la partita.'),
}
# Regole che chi conduce può cambiare: etichetta, spiegazione, scelte (la prima è quella predefinita)
REGOLE = {
    'dove': ('I giocatori sono', {'insieme': 'Nella stessa stanza, con il suono da un telefono solo', 'distanza': 'Lontani, con il suono e le voci su ogni telefono'}),
    'narratore': ('Il narratore', {'lungo': 'Racconta con calma', 'veloce': 'Poche parole, e si gioca più in fretta'}),
    'spiega': ('Prima di cominciare', {'no': 'Si parte subito', 'si': 'Il narratore spiega come si gioca'}),
    'notte': ('Come si gioca', {'occhi': 'Occhi chiusi, la voce chiama i ruoli', 'insieme': 'Tutti insieme, ognuno sul suo schermo'}),
    'tempo_ruolo': ('Tempo per ogni ruolo di notte', {'180': '3 minuti', '30': '30 secondi', '60': '1 minuto', '90': '1 minuto e mezzo', '120': '2 minuti'}),
    'morti': ('Chi muore', {'votano': 'Chiudono gli occhi di notte e votano ancora', 'guardano': 'Restano a guardare e non votano più'}),
    'ultimo': ('Chi è morto per ultimo', {'dopo': 'Vota dopo tutti gli altri', 'insieme': 'Vota insieme agli altri'}),
    'ballottaggio': ('Ballottaggio', {'sempre': 'Sempre, tra i più votati', 'parita': 'Solo se c’è una parità'}),
    'difesa': ('La difesa prima del ballottaggio', {'30': '30 secondi a testa', '20': '20 secondi a testa', '60': '1 minuto a testa', 'no': 'Nessuna, si vota subito'}),
    'candidati': ('Chi è al ballottaggio', {'fermi': 'Non vota', 'votano': 'Vota anche lui'}),
    'pari_finale': ('Se il ballottaggio è pari', {'rivota': 'Si rivota finché non muore qualcuno', 'nessuno': 'Non muore nessuno'}),
    'voto_diretto': ('Mentre si vota', {'si': 'I voti si vedono in diretta', 'no': 'I voti si scoprono alla fine'}),
    'voti': ('Chi ha votato chi', {'palesi': 'Lo vedono tutti', 'anonimi': 'Si vedono solo i numeri'}),
    'prima_notte': ('La prima notte i lupi', {'uccidono': 'Uccidono', 'guardano': 'Si riconoscono e basta'}),
    'gufo': ('Il gufo', {'ignora': 'Non sa chi sono i lupi', 'conosce': 'Sa chi sono i lupi'}),
    'indemoniato': ('L’indemoniato, al veggente', {'buono': 'Appare buono', 'cattivo': 'Appare cattivo'}),
    'strega': ('La strega, al veggente', {'cattivo': 'Appare cattiva', 'buono': 'Appare buona'}),
    'protegge_se': ('Il cavaliere', {'si': 'Può proteggere anche sé stesso', 'no': 'Può proteggere solo gli altri'}),
    'protegge_colpo': ('La protezione', {'no': 'Vale solo contro i lupi', 'si': 'Ferma anche il cacciatore'}),
    'criceto_lupi': ('Il criceto e i lupi', {'immune': 'Non possono sbranarlo', 'mortale': 'Possono sbranarlo'}),
    'criceto_veggente': ('Il criceto e il veggente', {'muore': 'Se scrutato muore', 'vive': 'Se scrutato sopravvive'}),
}
ORDINE_NOTTE = ['massone', 'gufo', 'lupo', 'cavaliere', 'veggente', 'medium', 'strega', 'cacciatore']
AUDIO = BASE / 'public' / 'audio'

def regole_valide(d):
    d = d if isinstance(d, dict) else {}
    return {k: d[k] if isinstance(d.get(k), str) and d[k] in v[1] else next(iter(v[1])) for k, v in REGOLE.items()}

def durata(voce):
    """Secondi di una frase: dal file (mp3 a 128 kbit/s costanti) o, se manca, stimati dal testo."""
    f = AUDIO / f"{voce['file']}.mp3"
    return f.stat().st_size / 16000 if f.exists() else len(voce['testo']) / 12 + .8

SOSPETTO = ('sospetta', 'Chi ti insospettisce?', 'Resta segreto fino a fine partita.')

class Errore(Exception):
    pass

def composizione_consigliata(n, partenza='classica'):
    n = max(n, MIN_GIOCATORI)
    if partenza == 'prima':  # pochi ruoli, facili da spiegare
        return {r: 0 for r in SPECIALI} | dict(lupo=1 if n < 9 else 2 if n < 17 else 3, veggente=1, cavaliere=1, cacciatore=int(n >= 8))
    c = Counter((_ESPERTI if partenza == 'esperti' else _CRESCITA)[:n])
    if n >= (11 if partenza == 'esperti' else 8):  # i massoni entrano in coppia al posto di due contadini
        c['massone'], c['contadino'] = 2, c['contadino'] - 2
    return {r: c.get(r, 0) for r in SPECIALI}

class Giocatore:
    def __init__(self, nome, volto, tinta):
        self.id = secrets.token_hex(3)
        self.token = secrets.token_urlsafe(16)
        self.nome, self.volto, self.tinta = nome, volto, tinta  # la tinta colora l'iniziale di chi ha una foto, finché la foto non arriva
        self.foto = None  # il nome in codice della sua foto, che sta nella memoria del server
        self.online, self.via_da = True, None  # da quando non è collegato
        self.azzera()

    def azzera(self):
        self.ruolo = self.carta = None
        self.vivo, self.colpo, self.ultimo_protetto = True, True, None

class Partita:
    def __init__(self, codice, rng=None, regole=None, ora=time.time):
        self.codice, self.rng = codice, rng or random.SystemRandom()
        self.ora, self.regole = ora, regole_valide(regole)
        self.giocatori, self.host, self.partite = [], None, 0
        self.comp, self.comp_manuale, self.minuti = composizione_consigliata(5), False, 5
        self.partenza = 'classica'
        self.serata = {}  # nome -> partite, vittorie, voti ai lupi e roghi: vive quanto il villaggio
        self.narr = dict(n=0, testo='', voci=[])
        self.sacchi = {}  # le varianti non ancora sentite di ogni frase
        self.brivido = 0  # l'ultima notte in cui si è sentito un intermezzo
        self.passo = 0  # cambia a ogni fase: riconosce i tocchi arrivati in ritardo
        self.nascita, self.versione = secrets.token_hex(4), 0  # riconoscono la copia più recente fra quelle salvate sui telefoni
        self.sospesa = self.interrotta = None  # ferma da sola perché è caduta la linea; cosa stava dicendo il narratore
        self.carica = None  # quanto era piena la voce nell'ultima frase
        self.toccata = time.time()
        self.fase = 'lobby'
        self._pulisci()

    def _pulisci(self):
        self.turno, self.giro, self.cronaca = 0, 0, []
        self.fatti, self.scelte, self.visioni = set(), {}, {}
        self.indicati = {}  # lupo -> chi sta toccando, prima ancora di confermare: lo vede soltanto il branco
        self.morti_alba, self.candidati, self.esito, self.fine = [], None, None, None
        self.difesa = None  # chi ha la parola prima del ballottaggio, e chi viene dopo
        self.scadenza, self.avvisato = None, False
        self.coda, self.chiamata, self.pausa, self.morti_avvisati, self.candidati_avvisati = [], None, None, False, False
        self.sospesa = self.interrotta = None

    # --- utilità
    def g(self, id_):
        return next((g for g in self.giocatori if g.id == id_), None)

    def vivi(self, ruolo=None):
        return [g for g in self.giocatori if g.vivo and (ruolo is None or g.ruolo == ruolo)]

    def _frase(self, chiave, subito=False, dopo=None):
        """Una variante a caso: si risente solo dopo tutte le altre. dopo: la frase appena detta, con cui non deve stonare."""
        if self.veloce and 'rapida_' + chiave in FRASI:
            chiave = 'rapida_' + chiave
        file = f'{chiave}-'
        tutte = range(len(FRASI[chiave]))
        tutte = [i for i in tutte if (AUDIO / f'{file}{i}.mp3').exists()] or list(tutte)  # quelle ancora da registrare aspettano
        if self.a_distanza:
            tutte = [i for i in tutte if f'{file}{i}' not in DA_VICINO]
        tutte = [i for i in tutte if f'{file}{i}' not in STONANO.get(dopo, ())] or tutte
        ultima, sacco = self.sacchi.get(chiave, (None, []))
        # la voce sale e scende per gradi: dopo una frase tuonata non ne arriva subito una sussurrata
        salto = {i: abs(CARICA[f'{file}{i}'] - self.carica) if self.carica is not None and f'{file}{i}' in CARICA else 0 for i in tutte}
        passo = PASSO_SUBITO if subito else PASSO_DOPO
        adatte = [i for i in tutte if salto[i] <= passo]
        if len(adatte) < 2:  # nessuna o una sola: si accettano anche le due più vicine, o si risentirebbe sempre la stessa
            adatte = sorted(tutte, key=salto.get)[:1 if subito and adatte else 2]
        pronte = [i for i in sacco if i in adatte]
        if not pronte:
            pronte, sacco = adatte, [i for i in sacco if i not in adatte] + adatte
        v = self.rng.choice([i for i in pronte if i != ultima] or pronte)  # nemmeno a cavallo fra un giro e l'altro
        self.sacchi[chiave] = v, [i for i in sacco if i != v]
        self.carica = CARICA.get(f'{file}{v}', self.carica)
        return dict(testo=FRASI[chiave][v], file=f'{file}{v}')

    def _discorso(self, chiavi):
        """Le frasi di uno stesso annuncio si scelgono tutte insieme, perché abbiano un solo tono.
        Fra vari tentativi vince il più uniforme."""
        partenza, migliore = (dict(self.sacchi), self.carica), None
        for _ in range(40):
            self.sacchi, self.carica = dict(partenza[0]), partenza[1]
            voci, toni = [], []
            for n, k in enumerate(chiavi):
                voci.append(self._frase(k, subito=n > 0, dopo=voci[-1]['file'] if voci else None))
                toni.append(self.carica or 0)
            salti = [abs(b - a) for a, b in zip(toni, toni[1:])]
            if partenza[1] is not None:
                salti.append(abs(toni[0] - partenza[1]) - (PASSO_DOPO - PASSO_SUBITO))
            scarto = max(salti, default=0)
            if migliore is None or scarto < migliore[0]:
                migliore = scarto, voci, self.sacchi, self.carica
            if scarto <= PASSO_SUBITO:
                break
        _, voci, self.sacchi, self.carica = migliore
        return voci

    def narra(self, *chiavi, nuovo_passo=True):
        """Fa parlare il narratore. Restituisce quanto dura."""
        if nuovo_passo:
            self.passo += 1
        voci = self._discorso([k for k in chiavi if k])
        self.narr = dict(n=self.narr['n'] + 1, testo=voci[0]['testo'], voci=voci)
        return sum(durata(v) + .4 for v in voci)  # fra una frase e l'altra il narratore prende fiato

    @property
    def a_occhi_chiusi(self):
        return self.regole['notte'] == 'occhi'

    @property
    def veloce(self):
        """Il narratore di poche parole: ogni frase ha la sua versione corta, che si chiama «rapida_…». Dove manca, quella di sempre è già breve."""
        return self.regole['narratore'] == 'veloce'

    @property
    def a_distanza(self):
        return self.regole['dove'] == 'distanza'

    def puo_parlare(self, g):
        """Chi può accendere il microfono, quando si gioca a distanza: prima e dopo la partita tutti, di giorno i vivi. Di notte si tace."""
        if self.fase == 'difesa':  # parla soltanto chi si difende
            return self.a_distanza and self.difesa['chi'] == g.id
        return self.a_distanza and (self.fase in ('lobby', 'fine') or g.vivo and self.fase in ('spiega', 'ruoli', 'alba', 'giorno', 'voto', 'esito'))

    def cambia_regola(self, chiave, valore):
        if self.fase != 'lobby' or chiave not in REGOLE or valore not in REGOLE[chiave][1]:
            raise Errore('Regola non valida.')
        self.regole[chiave] = valore

    def malvagio(self, g):
        if g.ruolo in ('indemoniato', 'strega'):
            return self.regole[g.ruolo] == 'cattivo'
        return RUOLI[g.ruolo]['malvagio']

    def votanti(self):
        """Al primo voto anche i morti, se la regola lo prevede; al ballottaggio solo i vivi, tranne chi rischia il rogo."""
        if self.candidati is None:
            return self.giocatori if self.regole['morti'] == 'votano' else self.vivi()
        altri = [g for g in self.vivi() if g.id not in self.candidati] if self.regole['candidati'] == 'fermi' else []
        return altri or self.vivi()  # se al ballottaggio ci sono tutti i vivi, devono per forza votare loro

    @property
    def ultimi_morti(self):
        """Chi è morto per ultimo: tutti quelli della stessa notte oppure, se dopo non è morto nessuno, chi è finito sul rogo."""
        for e in reversed(self.cronaca):
            chi = e['morti'] if e['tipo'] == 'notte' else [e['eliminato']] if e['eliminato'] else []
            if chi:
                return chi
        return []

    def ultimi_al_voto(self):
        """Chi è morto per ultimo, se deve ancora votare. Al ballottaggio i morti non votano, e non c'è nessuno da far aspettare."""
        if self.fase != 'voto' or self.candidati is not None or self.regole['ultimo'] != 'dopo':
            return []
        return [g for g in self.attesi() if not g.vivo and g.id in self.ultimi_morti]

    def in_fila(self):
        """Chi non può ancora votare: prima devono aver votato tutti gli altri."""
        ultimi = self.ultimi_al_voto()
        return ultimi if len(ultimi) < len(self.attesi()) else []

    def _solo_host(self, g):
        if g.id != self.host:
            raise Errore('Può farlo solo chi conduce la partita.')

    # --- lobby
    def faccia(self):
        """Una faccia a caso fra quelle che in questo villaggio non ha ancora nessuno."""
        usate = Counter(g.volto for g in self.giocatori)
        meno = min(usate[v] for v in VOLTI)
        return self.rng.choice([v for v in VOLTI if usate[v] == meno])

    def entra(self, nome, con_foto=False):
        nome = ''.join(c for c in ' '.join(str(nome or '').split()) if c.isprintable() or c in '\u200d\ufe0f')[:14].strip('\u200d\ufe0f ')  # niente caratteri invisibili, tranne quelli che tengono insieme le emoji
        if not nome:
            raise Errore('Scrivi il tuo nome.')
        if self.fase != 'lobby':
            assente = next((g for g in self.giocatori if g.nome.lower() == nome.lower() and not g.online), None)
            if assente:  # telefono cambiato o memoria cancellata: riprende il suo posto
                assente.token = secrets.token_urlsafe(16)
                return assente
            raise Errore('La partita è già iniziata.')
        if len(self.giocatori) >= MAX_GIOCATORI:
            raise Errore('Il villaggio è pieno.')
        if any(g.nome.lower() == nome.lower() for g in self.giocatori):
            raise Errore('Questo nome è già preso. Scegline un altro.')
        tinte = {g.tinta for g in self.giocatori}
        g = Giocatore(nome, None if con_foto else self.faccia(), next(t for t in range(MAX_GIOCATORI) if t not in tinte))
        self.giocatori.append(g)
        self.host = self.host or g.id
        self._aggiorna_comp()
        return g

    def esci(self, g):
        if self.fase != 'lobby':
            raise Errore('Non puoi lasciare il villaggio a partita iniziata.')
        self.giocatori.remove(g)
        if self.host == g.id:
            self.host = self.giocatori[0].id if self.giocatori else None
        self._aggiorna_comp()

    def _aggiorna_comp(self):
        if not self.comp_manuale:
            self.comp = composizione_consigliata(len(self.giocatori), self.partenza)

    def cambia_partenza(self, quale):
        if self.fase != 'lobby' or str(quale) not in PARTENZE:
            raise Errore('Scelta non valida.')
        self.partenza, self.comp_manuale = quale, False
        self.regole.update(PARTENZE[quale]['regole'])  # le altre regole restano come le ha messe chi conduce
        self._aggiorna_comp()

    def cambia_comp(self, ruolo, delta):
        if self.fase != 'lobby' or ruolo not in SPECIALI or delta not in (1, -1):
            raise Errore('Modifica non valida.')
        passo, massimo = (2, 2) if ruolo == 'massone' else (1, 4 if ruolo == 'lupo' else 1)
        self.comp[ruolo] = min(massimo, max(1 if ruolo == 'lupo' else 0, self.comp[ruolo] + delta * passo))
        self.comp_manuale = True

    def problema(self):
        n, s = len(self.giocatori), sum(self.comp.values())
        if n < MIN_GIOCATORI:
            m = MIN_GIOCATORI - n
            return 'Manca ancora un giocatore.' if m == 1 else f'Mancano ancora {m} giocatori.'
        if s > n:
            return 'C’è un ruolo di troppo: toglilo.' if s - n == 1 else f'Ci sono {s - n} ruoli di troppo: toglili.'
        if self.comp['lupo'] * 2 >= n:
            return 'Troppi lupi per questo villaggio.'
        return None

    def inizia(self):
        if self.fase != 'lobby':
            raise Errore('La partita è già iniziata.')
        if self.problema():
            raise Errore(self.problema())
        self._pulisci()
        mazzo = [r for r, q in self.comp.items() for _ in range(q)]
        mazzo += ['contadino'] * (len(self.giocatori) - len(mazzo))
        self.rng.shuffle(mazzo)
        for g, r in zip(self.giocatori, mazzo):
            g.azzera()
            g.ruolo = r
        for r in set(mazzo):  # carte diverse a chi ha lo stesso ruolo, finché ce ne sono; poi si ricomincia il giro
            carte = []
            for g in self.giocatori:
                if g.ruolo == r:
                    carte = carte or self.rng.sample(RUOLI[r]['carte'], len(RUOLI[r]['carte']))
                    g.carta = carte.pop()
        if self.regole['spiega'] == 'si':
            self.regole['spiega'] = 'no'  # basta una volta: alla rivincita lo sanno già tutti
            self.fase = 'spiega'
            self.narra('spiega_carte', 'spiega_notte', 'spiega_giorno', 'spiega_voto', 'spiega_fine')
        else:
            self._carte()

    def _carte(self):
        self.fase = 'ruoli'
        self.narra('ruoli_rivincita' if self.partite else 'ruoli')
        self.partite += 1

    # --- azioni comuni
    def attesi(self):
        """Chi deve ancora toccare il telefono perché la fase vada avanti."""
        if self.fase == 'ruoli':
            chi = self.giocatori
        elif self.fase == 'notte' and self.a_occhi_chiusi:
            c = self.chiamata
            chi = [g for g in self.vivi(c['ruolo']) if g.ruolo != 'cacciatore' or g.colpo] if c and c['stato'] == 'agisce' else []
        elif self.fase in ('notte', 'visioni'):
            chi = self.vivi()
        elif self.fase == 'voto':
            chi = self.votanti()
        elif self.fase == 'difesa':
            chi = [self.g(self.difesa['chi'])]
        else:
            chi = []
        return [g for g in chi if g.id not in self.fatti]

    @property
    def lupi_a_digiuno(self):
        return self.turno == 1 and self.regole['prima_notte'] == 'guardano'

    def azione(self, g):
        altri = [x.id for x in self.vivi() if x is not g]
        if self.fase == 'voto':
            if g not in self.votanti() or g in self.in_fila():
                return None
            b = [i for i in altri if self.candidati is None or i in self.candidati]
            t = ('vota', 'Ballottaggio' if self.candidati else 'Chi mandi al rogo?', 'I voti si vedono in diretta.' if self.regole['voto_diretto'] == 'si' else 'I voti si scoprono tutti insieme.')
            return dict(tipo=t[0], titolo=t[1], testo=t[2], bersagli=b, salta=False)
        if self.fase != 'notte' or not g.vivo:
            return None
        if self.a_occhi_chiusi and (g not in self.attesi() or g.id in self.visioni):
            return None
        if g.ruolo == 'lupo' and self.lupi_a_digiuno and self.a_occhi_chiusi:
            return None
        tipo, titolo, testo = AZIONI.get(g.ruolo, SOSPETTO)
        if tipo == 'spara' and not g.colpo or tipo == 'sbrana' and self.lupi_a_digiuno:
            tipo, titolo, testo = SOSPETTO
        if tipo == 'sbrana':
            altri = [x.id for x in self.vivi() if x.ruolo not in ('lupo', 'gufo')]
        if tipo == 'proteggi':
            altri = [x.id for x in self.vivi() if x.id != g.ultimo_protetto and (x is not g or self.regole['protegge_se'] == 'si')]
        return dict(tipo=tipo, titolo=titolo, testo=testo, bersagli=altri, salta=tipo == 'spara')

    def scegli(self, g, bersaglio):
        """Conferma una scelta (notte o voto). bersaglio None = non sparo."""
        a = self.azione(g)
        if not a or (g.id in self.fatti and a['tipo'] != 'sbrana'):
            raise Errore('Hai già scelto.')
        if bersaglio is None and not a['salta'] or bersaglio is not None and bersaglio not in a['bersagli']:
            raise Errore('Scelta non valida.')
        self.scelte[g.id], fila = (a['tipo'], bersaglio), self.in_fila()
        if a['tipo'] == 'sbrana':
            self.indicati[g.id] = bersaglio
            branco = self.vivi('lupo')
            uguali = len({self.scelte.get(l.id) for l in branco}) == 1
            for l in branco:
                (self.fatti.add if uguali else self.fatti.discard)(l.id)
        elif self.a_occhi_chiusi and a['tipo'] in ('scruta', 'leggi'):
            self.visioni[g.id] = self._responso(g, self.g(bersaglio))  # legge subito, poi richiude gli occhi
        else:
            self.fatti.add(g.id)
            if fila and not self.in_fila():  # era l'ultimo degli altri: adesso la parola passa a chi aspettava
                self.narra('ultimo_voto', nuovo_passo=False)
        self._se_completa()

    def indica(self, g, bersaglio):
        """Un lupo tocca una persona, senza ancora confermare: gli altri lupi lo vedono subito, e nessuno deve fare gesti. None: non indica più nessuno."""
        a = self.azione(g)
        if not a or a['tipo'] != 'sbrana' or g.id in self.fatti or bersaglio is not None and bersaglio not in a['bersagli']:
            return False
        self.indicati[g.id] = bersaglio
        if g.id in self.scelte and self.scelte[g.id][1] != bersaglio:
            del self.scelte[g.id]  # aveva confermato, ma ha cambiato idea
        return True

    def visto(self, g):
        leggibile = self.fase in ('ruoli', 'visioni') or self.fase == 'difesa' and not self.sospesa or self.fase == 'notte' and self.a_occhi_chiusi and g.id in self.visioni
        if not leggibile or g not in self.attesi():
            return
        self.fatti.add(g.id)
        self._se_completa()

    def _se_completa(self):
        if self.attesi():
            return
        if self.fase == 'notte' and self.a_occhi_chiusi:
            c = self.chiamata  # mai chiudere troppo in fretta: la rapidità direbbe qualcosa
            rito = 2 if c['ruolo'] in ('gufo', 'lupo', 'cavaliere', 'cacciatore') and not self.visioni.keys() & self.fatti else 1  # il tempo di vedere com'è andata
            c['stato'], self.scadenza = 'finito', max(self.ora() + rito, c['minimo'])
        else:
            self._chiudi()

    def forza(self):
        if self.fase not in ('ruoli', 'notte', 'visioni', 'voto') or self.fase == 'notte' and self.a_occhi_chiusi:
            raise Errore('Non c’è nessuno da aspettare.')
        fila = self.in_fila()
        if fila:  # chi manca salta il turno, ma chi è morto per ultimo deve ancora votare
            self.fatti |= {g.id for g in self.attesi() if g not in fila}
            self.narra('ultimo_voto', nuovo_passo=False)
            return
        self._chiudi()

    def _chiudi(self):
        {'ruoli': self._notte, 'notte': self._risolvi_notte, 'visioni': self._alba, 'voto': self._scrutinio, 'difesa': self._parola}[self.fase]()

    def avanti(self):
        if self.fase in ('alba', 'esito') and self.fine:
            self._fine()
        elif self.fase == 'spiega':
            self._carte()
        elif self.fase == 'alba':
            self.fase, self.scadenza, self.avvisato = 'giorno', self.ora() + self.minuti * 60, self.minuti <= 1
            self.narra('giorno_pochi' if len(self.vivi()) <= 4 else 'giorno')
        elif self.fase == 'giorno':
            self._voto(None)
        elif self.fase == 'esito':
            if not self.esito['prossimi']:
                self._notte()
            elif self.esito['ballottaggio'] or self.regole['difesa'] == 'no':
                self._voto(self.esito['prossimi'])
            else:
                self._difendi(self.esito['prossimi'])
        elif self.fase == 'difesa':
            self._parola()

    def tempo(self):
        """Chiamata più volte al secondo: vero se qualcosa è cambiato."""
        if self._linea():
            return True
        if self.scadenza is None or self.pausa:
            return False
        resta = self.scadenza - self.ora()
        if self.fase == 'giorno':
            if resta <= 0:
                self._voto(None)
                return True
            if resta <= 60 and not self.avvisato:
                self.avvisato = True
                self.narra('minuto', nuovo_passo=False)
                return True
        elif self.fase == 'difesa' and resta <= 0:
            self._parola()
            return True
        elif self.fase == 'notte':
            c = self.chiamata
            if resta <= 1 and c and c['stato'] == 'agisce' and c.get('attese', 0) < 4 and any(not g.online for g in self.attesi()):
                c['attese'] = c.get('attese', 0) + 1  # a chi tocca è caduta la linea: lo si aspetta fino a un minuto, senza dirlo a nessuno
                self.scadenza += 15
                return False
            if resta <= 0:
                if c and c['stato'] in ('agisce', 'finito'):
                    c['stato'] = 'chiude'
                    self.scadenza = self.ora() + self.narra('chiude_' + c['voce']) + 2
                else:
                    self._chiama()
                return True
            if c and c['stato'] == 'agisce' and self.attesi() and resta <= 15 and not c['sollecitato']:
                c['sollecitato'] = True
                guarda = all(g.id in self.visioni for g in self.attesi())  # hanno già davanti ciò che dovevano sapere
                self.narra('sollecito_guarda' if guarda else 'sollecito_branco' if c['voce'] == 'branco' else 'sollecito', nuovo_passo=False)
                return True
        return False

    def piu_tempo(self, g):
        """Un po' di tempo in più: di giorno lo dà chi conduce, di notte se lo prende chi è stato chiamato."""
        if self.fase == 'notte' and self.a_occhi_chiusi and g in self.attesi():
            self.scadenza = min(self.scadenza + 60, (self.pausa or self.ora()) + 300)  # mai più di cinque minuti davanti: gli altri aspettano al buio
            self.chiamata['sollecitato'] = False
        elif self.fase == 'giorno':
            self._solo_host(g)
            self.scadenza += 60
            self.avvisato = self.scadenza - (self.pausa or self.ora()) <= 60
        elif self.fase == 'difesa':
            self._solo_host(g)
            self.scadenza += 30
            self.difesa['durata'] += 30

    # --- quando cade la linea
    def linea(self, g, su):
        """Il server dice chi è collegato."""
        g.online, g.via_da = su, None if su else g.via_da or self.ora()

    def _linea(self):
        """Senza il telefono di chi conduce non c'è più la voce: la partita si ferma da sola, e riparte quando torna o quando qualcuno prende il suo posto."""
        if self.fase in ('lobby', 'fine'):
            return False
        capo, ora = self.g(self.host), self.ora()
        if self.sospesa:
            mancano = [i for i in self.sospesa['chi'] if (g := self.g(i)) and not g.online]
            if not capo.online:
                self.sospesa['tornato'] = None
                return False
            self.sospesa['tornato'] = self.sospesa['tornato'] or ora
            if mancano and ora - self.sospesa['tornato'] < 12:  # dopo un riavvio si lascia a tutti il tempo di ricollegarsi
                return False
            self._riprendi()
            return True
        if capo.online or ora - (capo.via_da or ora) < 5:
            return False
        self._sospendi([capo.id])
        return True

    def _sospendi(self, chi, da=None):
        fermata = bool(self.pausa) and not (self.sospesa and not self.sospesa['fermata'])  # già in pausa per scelta di chi conduce
        self.sospesa = dict(chi=chi, tornato=None, fermata=fermata)
        if self.scadenza is not None and not self.pausa:
            self.pausa = da or self.ora()
        if self.fase == 'notte' and self.a_occhi_chiusi and not self.interrotta:  # sono tutti al buio: qualcuno lo deve dire
            self.interrotta = self.narr  # al ritorno si ripete; che la linea è caduta lo dice da solo il telefono di chi conduce

    def _riprendi(self):
        fermata, self.sospesa = self.sospesa['fermata'], None
        if self.pausa and not fermata:
            self.ferma_o_riprendi()
        if self.interrotta:
            dette, self.interrotta = self.interrotta, None
            voci = [self._frase('ripresa')] + [v for v in dette['voci'] if not v['file'].startswith('ripresa-')]  # si ripete ciò che era rimasto a metà
            self.narr = dict(n=self.narr['n'] + 1, testo=dette['testo'], voci=voci)
            if self.scadenza is not None:
                self.scadenza += sum(durata(v) + .4 for v in voci)

    def torna_muto(self, g):
        """Chi conduce si era accorto di essere caduto prima del server, e ha già detto di aprire gli occhi: si riprende con garbo."""
        if g.id == self.host and self.fase == 'notte' and not self.sospesa:
            self._sospendi([g.id])

    # --- la copia da salvare sui telefoni
    _DA_SALVARE = ('codice nascita versione host partite comp comp_manuale minuti regole narr brivido passo toccata fase turno giro cronaca visioni morti_alba candidati esito difesa fine '
                   'scadenza avvisato coda chiamata pausa morti_avvisati candidati_avvisati sospesa interrotta carica partenza serata').split()

    def copia(self):
        """Tutta la partita in forma di testo, ruoli compresi: esce dal server solo cifrata."""
        self.versione += 1
        return dict({k: getattr(self, k) for k in self._DA_SALVARE}, formato=1, ora=self.ora(), fatti=sorted(self.fatti), scelte=self.scelte, indicati=self.indicati, sacchi=self.sacchi, giocatori=[dict(vars(g)) for g in self.giocatori])

    def riprendi_da(self, d):
        """Torna allo stato salvato. Chi era collegato ha qualche secondo per farsi rivedere, poi si riparte."""
        if not isinstance(d, dict) or d.get('formato') != 1 or self.ora() - d['toccata'] > 6 * 3600:
            raise Errore('Salvataggio non valido.')
        for k in self._DA_SALVARE:
            setattr(self, k, d.get(k) if k in ('carica', 'difesa', 'partenza', 'serata') else d[k])  # possono mancare, nelle copie più vecchie
        self.regole, self.fatti = regole_valide(self.regole), set(d['fatti'])
        self.comp, self.partenza, self.serata = {r: self.comp.get(r, 0) for r in SPECIALI}, self.partenza or 'classica', self.serata or {}
        self.scelte = {k: tuple(v) for k, v in d['scelte'].items()}
        self.indicati = dict(d.get('indicati', {}))  # le copie di prima non l'hanno
        self.sacchi = {k: (v[0], v[1]) for k, v in d['sacchi'].items()}
        prima, self.giocatori = {g.id: g for g in self.giocatori}, []
        for x in d['giocatori']:
            g = prima.get(x['id']) or Giocatore(x['nome'], x['volto'], x['tinta'])
            su = g.online if x['id'] in prima else False
            vars(g).update(x)
            g.online, g.via_da = su, None if su else self.ora()
            self.giocatori.append(g)
        self.toccata = time.time()
        if self.fase not in ('lobby', 'fine'):
            self._sospendi([x['id'] for x in d['giocatori'] if x['online']], da=d['ora'])
        return self

    def prendi_comando(self, g):
        capo = self.g(self.host)
        if capo and capo.online:
            raise Errore(f'La partita la conduce già {capo.nome}.')
        self.host = g.id
        if self.sospesa:
            self.sospesa['chi'] = []  # inutile aspettare ancora chi è caduto

    def ferma_o_riprendi(self):
        if self.sospesa:
            self.sospesa['fermata'] = False
            return self._riprendi()
        if self.pausa:
            self.scadenza += self.ora() - self.pausa
            if self.chiamata:
                self.chiamata['minimo'] += self.ora() - self.pausa
            self.pausa = None
        elif self.scadenza is not None:
            self.pausa = self.ora()

    # --- notte
    def _notte(self):
        self.turno += 1
        self.fase, self.fatti, self.scelte, self.visioni, self.indicati = 'notte', set(), {}, {}, {}
        self.esito = self.candidati = self.scadenza = None
        prima = 'prima_notte' if self.turno == 1 else 'notte_tutti' if len(self.vivi()) == len(self.giocatori) else 'notte'
        if not self.a_occhi_chiusi:
            self.narra(prima)
            return
        morti = self.regole['morti'] == 'votano' and len(self.vivi()) < len(self.giocatori)
        # si chiamano tutti i ruoli in gioco, anche quelli già morti: il silenzio sarebbe un indizio
        self.coda = [r for r in ORDINE_NOTTE if self.comp[r] and (r != 'massone' or self.turno == 1) and (r != 'medium' or self.al_rogo)]  # al medium serve uno spirito: se nessuno è bruciato, e lo sanno tutti, non lo si chiama
        self.chiamata = None
        self.scadenza = self.ora() + self.narra(prima, 'chiudete_morti' if morti else 'chiudete') + (3 if self.veloce else 5)  # l'ululato precede la voce

    def _chiama(self):
        if not self.coda:
            self.chiamata = self.scadenza = None
            self._risolvi_notte()
            return
        ruolo = self.coda.pop(0)
        self.fatti = set()
        voce = ('branco' if ruolo == 'lupo' and self.comp['lupo'] > 1 else ruolo) + ('_digiuno' if ruolo == 'lupo' and self.lupi_a_digiuno else '')
        self.chiamata = dict(ruolo=ruolo, voce=voce, stato='agisce', sollecitato=False)
        ora_si = not self.veloce and self.brivido != self.turno and self.rng.random() < .25 and (AUDIO / 'intermezzo-1.mp3').exists()  # ogni tanto, al massimo una volta per notte, un brivido fra un ruolo e l'altro
        if ora_si: self.brivido = self.turno
        parla = self.narra('intermezzo' if ora_si else None, 'apre_' + voce)
        self.chiamata['minimo'] = self.ora() + parla + self.rng.uniform(4, 7)
        if ruolo == 'massone' or ruolo == 'lupo' and self.lupi_a_digiuno:
            for g in self.vivi(ruolo):
                altri = [self.g(c['id']) for c in self.compagni(g)]
                self.visioni[g.id] = dict(titolo=' e '.join(x.nome for x in altri) or 'Sei solo', volto=altri[0].id if altri else None,
                                          testo='Ti puoi fidare: è massone come te.' if ruolo == 'massone' else 'Questo è il tuo branco.' if altri else 'Nessun altro lupo in questo villaggio.')
        elif ruolo == 'medium':
            self.visioni.update({g.id: self._spirito() for g in self.vivi('medium')})
        if self.attesi():
            self.scadenza = self.ora() + parla + int(self.regole['tempo_ruolo'])
        else:  # nessuno risponderà: si finge un'attesa credibile
            self.scadenza = self.ora() + parla + self.rng.uniform(7, 14)

    @property
    def al_rogo(self):
        """Chi è bruciato l'ultimo giorno: di notte il medium ne sente la voce."""
        ultimo = self.cronaca[-1] if self.cronaca else {}
        return self.g(ultimo['eliminato']) if ultimo.get('eliminato') else None

    def _spirito(self):
        """L'unico caso in cui si sa qualcosa di un morto prima della fine: lo sa soltanto il medium, e solo se era un lupo oppure no."""
        x = self.al_rogo
        lupo = x.ruolo == 'lupo'
        return dict(titolo=x.nome, volto=x.id, esito='cattivo' if lupo else 'buono', testo='Era un lupo.' if lupo else 'Non era un lupo.')

    def _responso(self, g, b):
        if g.ruolo == 'veggente':
            marchi = [self.scelte[x.id][1] for x in self.vivi('gufo') if x.id in self.scelte]
            ok = not (self.malvagio(b) or b.id in marchi)
            testo = 'La sfera brilla: è buono.' if ok else 'La sfera si oscura: è cattivo.'
        else:
            ok = RUOLI[b.ruolo]['squadra'] == 'buoni'
            testo = 'Ha un cuore buono.' if ok else 'Non sta con i buoni.'
        return dict(titolo=b.nome, volto=b.id, esito='buono' if ok else 'cattivo', testo=testo)

    def _risolvi_notte(self):
        s, morti, log = self.scelte, [], dict(tipo='notte', turno=self.turno, eventi=[], sospetti={})
        nome = lambda i: self.g(i).nome
        def di(ruolo, tipo):
            for g in self.vivi(ruolo):
                t, b = s.get(g.id, (None, None))
                if t == tipo and b:
                    return g, self.g(b)
            return None, None
        prede = Counter(s[l.id][1] for l in self.vivi('lupo') if l.id in s)
        preda = None
        if prede:
            top = max(prede.values())
            preda = self.g(self.rng.choice([i for i, v in prede.items() if v == top]))
        gufo, marchiato = di('gufo', 'marchia')
        cav, protetto = di('cavaliere', 'proteggi')
        cacc, colpito = di('cacciatore', 'spara')
        vegg, scrutato = di('veggente', 'scruta')
        strega, letto = di('strega', 'leggi')
        for g in self.vivi('cavaliere'):
            g.ultimo_protetto = protetto.id if protetto else None
        if preda:
            salvo = 'protetto' if preda is protetto else 'criceto' if preda.ruolo == 'criceto' and self.regole['criceto_lupi'] == 'immune' else None
            log['eventi'].append(dict(ruolo='lupo', testo=f'I lupi puntano {preda.nome}' + {
                None: '.', 'protetto': ', ma qualcuno veglia alla sua porta.', 'criceto': ', ma è un boccone indigesto.'}[salvo]))
            if not salvo:
                morti.append(preda)
        if protetto:
            log['eventi'].append(dict(ruolo='cavaliere', testo=f'{cav.nome} protegge ' + ('sé stesso/a.' if cav is protetto else f'{protetto.nome}.')))
        if marchiato:
            log['eventi'].append(dict(ruolo='gufo', testo=f'{gufo.nome} marchia {marchiato.nome}.'))
        if scrutato:
            v = self.visioni[vegg.id] = self._responso(vegg, scrutato)
            log['eventi'].append(dict(ruolo='veggente', testo=f'{vegg.nome} scruta {scrutato.nome} e vede: {v["esito"]}.'))
            if scrutato.ruolo == 'criceto' and self.regole['criceto_veggente'] == 'muore':
                morti.append(scrutato)
                log['eventi'].append(dict(ruolo='criceto', testo=f'Lo sguardo del veggente è fatale per {scrutato.nome}.'))
        if letto:
            v = self.visioni[strega.id] = self._responso(strega, letto)
            log['eventi'].append(dict(ruolo='strega', testo=f'{strega.nome} legge {letto.nome}: {"buono" if v["esito"] == "buono" else "non buono"}.'))
        for g in self.vivi('medium') if self.al_rogo else ():
            self.visioni[g.id] = self._spirito()
            log['eventi'].append(dict(ruolo='medium', testo=f'{g.nome} ascolta gli spiriti: {self.al_rogo.nome} {"era" if self.al_rogo.ruolo == "lupo" else "non era"} un lupo.'))
        if colpito:
            cacc.colpo = False
            parato = colpito is protetto and self.regole['protegge_colpo'] == 'si'
            if not parato:
                morti.append(colpito)
            log['eventi'].append(dict(ruolo='cacciatore', testo=f'{cacc.nome} scocca il suo colpo contro {colpito.nome}' + (', ma qualcuno lo devia.' if parato else '.')))
        for g in self.vivi():
            t, b = s.get(g.id, (None, None))
            if t == 'sospetta':
                log['sospetti'][g.id] = b
            if g.id in self.visioni:
                continue
            if g.ruolo == 'lupo' and preda:
                v = dict(titolo=preda.nome, volto=preda.id, testo='Il branco ha scelto la sua preda.')
            elif t == 'marchia':
                v = dict(titolo=nome(b), volto=b, testo='Il tuo marchio è su questa persona fino all’alba.')
            elif t == 'proteggi':
                v = dict(titolo=nome(b), volto=b, testo='Vegli su questa persona fino all’alba.')
            elif t == 'spara':
                v = dict(titolo=nome(b), volto=b, testo='Il tuo unico colpo è partito.') if b else dict(titolo='Arma carica', testo='Aspetti una notte migliore.')
            else:
                v = dict(titolo='Sogni inquieti', testo=self.rng.choice(FRASI['sogni']))
            self.visioni[g.id] = v
        unici = list({g.id: g for g in morti}.values())
        self.rng.shuffle(unici)
        self.morti_alba = [g.id for g in unici]
        log['morti'] = self.morti_alba[:]
        self.cronaca.append(log)
        if self.a_occhi_chiusi:
            self._alba()
            return
        self.fase, self.fatti = 'visioni', set()
        self.narra('visioni')

    def _alba(self):
        for i in self.morti_alba:
            self.g(i).vivo = False
        self.fase, self.fatti = 'alba', set()
        self._controlla_fine()
        m = [self.g(i) for i in self.morti_alba]
        # la voce non dice mai i nomi: si leggono sullo schermo, e così va bene qualsiasi nome
        frasi = ['alba_nessuno'] if not m else ['alba_uno', 'addio_notte'] if len(m) == 1 else ['alba_molti', 'addio_molti']
        self.narra(*(['aprite'] if self.a_occhi_chiusi else []), *frasi)
        self.narr['testo'] = self.narr['voci'][1 if self.a_occhi_chiusi else 0]['testo']

    # --- voto
    def _voto(self, candidati):
        self.fase, self.fatti, self.scelte = 'voto', set(), {}
        self.giro = self.giro + 1 if candidati else 0
        difesi = self.difesa is not None
        self.candidati, self.scadenza, self.esito, self.difesa = candidati, None, None, None
        self.pausa = None  # la discussione poteva essere ferma: il voto no
        if not candidati:
            ricorda = self.regole['morti'] == 'votano' and len(self.vivi()) < len(self.giocatori) and not self.morti_avvisati  # basta dirlo una volta
            self.morti_avvisati |= ricorda
            self.narra('voto', 'anche_morti' if ricorda else None)
        elif self.giro == 1:
            ricorda = len(self.votanti()) < len(self.vivi()) and not self.candidati_avvisati  # anche questo si dice una volta sola
            self.candidati_avvisati |= ricorda
            self.narra('dopo_difesa' if difesi else 'ballottaggio', 'candidati_fermi' if ricorda else 'solo_vivi' if self.regole['morti'] == 'votano' and len(self.vivi()) < len(self.giocatori) else None)
        else:
            self.narra('rivoto')

    def _difendi(self, accusati):
        """Prima del ballottaggio ogni accusato ha un po' di tempo tutto suo. Parla per ultimo chi ha più voti."""
        conta, tempo = self.esito['conta'], int(self.regole['difesa'])
        tempo = max(15, min(tempo, tempo * 4 // len(accusati)))  # se sono in tanti, un po' meno a testa: gli altri aspettano
        self.difesa = dict(chi=None, fila=sorted(accusati, key=lambda i: conta.get(i, 0)), tutti=accusati, tempo=tempo, durata=tempo)
        self._parola()

    def _parola(self):
        """La parola passa al prossimo accusato. Dopo l'ultimo si vota."""
        d = self.difesa
        if not d['fila']:
            return self._voto(d['tutti'])
        primo = d['chi'] is None
        d['chi'], d['durata'] = d['fila'].pop(0), d['tempo']
        self.fase, self.fatti, self.pausa = 'difesa', set(), None
        self.scadenza = self.ora() + self.narra('difesa' if primo else 'difesa_altro') + 1.5 + d['durata']  # il tempo parte quando la voce ha finito

    def _scrutinio(self):
        voti = {k: b for k, (_, b) in self.scelte.items()}
        conta = Counter(voti.values())
        livelli = sorted(set(conta.values()), reverse=True)
        a_quota = lambda i: [g.id for g in self.giocatori if i < len(livelli) and conta[g.id] == livelli[i]]
        primi, secondi, ballottaggio = a_quota(0), a_quota(1), self.candidati is not None
        fuori, prossimi = None, None
        if len(primi) > 1:  # parità in testa
            if not ballottaggio or self.regole['pari_finale'] == 'rivota':
                prossimi = primi
        elif primi:
            # al primo voto vanno al ballottaggio il più votato e chi lo segue, pari merito compresi
            if not ballottaggio and secondi and (self.regole['ballottaggio'] == 'sempre' or len(secondi) > 1):
                prossimi = primi + secondi
            else:
                fuori = primi[0]
        self.esito = dict(voti=voti, conta=dict(conta), eliminato=fuori, prossimi=prossimi, ballottaggio=ballottaggio)
        self.cronaca.append(dict(tipo='voto', turno=self.turno, voti=voti, eliminato=fuori, ballottaggio=ballottaggio))
        self.fase, self.fatti = 'esito', set()
        if fuori:
            x = self.g(fuori)
            x.vivo = False
            if x.ruolo == 'pazzo':
                self.fine = 'pazzo'
            else:
                self._controlla_fine()
            self.narra('eliminato', 'addio_rogo')
        elif prossimi:
            self.narra('ancora_pari' if ballottaggio else 'pari' if len(primi) > 1 else 'verso_ballottaggio')
        else:
            self.narra('nessun_eliminato')

    # --- fine
    def _controlla_fine(self):
        lupi, vivi = len(self.vivi('lupo')), len(self.vivi())
        if not vivi:
            self.fine = 'nessuno'
        elif lupi == 0 or lupi >= vivi - lupi:
            self.fine = 'criceto' if self.vivi('criceto') else 'lupi' if lupi else 'buoni'

    def _fine(self):
        self.fase = 'fine'
        self._segna()
        self.narra('vince_' + self.fine)

    def _segna(self):
        """Aggiorna la classifica della serata. Segue il nome, così chi esce e rientra ritrova i suoi punti."""
        giusti, roghi = Counter(), Counter()
        for e in self.cronaca:
            if e['tipo'] == 'voto':
                roghi[e['eliminato']] += 1
                giusti.update(chi for chi, su in e['voti'].items() if self.g(su).ruolo == 'lupo' and RUOLI[self.g(chi).ruolo]['squadra'] != 'lupi')
        for g in self.giocatori:
            r = self.serata.setdefault(g.nome.lower(), dict(partite=0, vinte=0, lupi=0, roghi=0))
            r['partite'] += 1
            r['vinte'] += RUOLI[g.ruolo]['squadra'] == self.fine
            r['lupi'] += giusti[g.id]
            r['roghi'] += roghi[g.id]

    def termina(self):
        """Chi conduce chiude la partita prima del finale: nessuno vince, e solo adesso si scoprono i ruoli."""
        if self.fase in ('lobby', 'fine'):
            return
        al_buio = self.fase == 'notte' and self.a_occhi_chiusi and not self.sospesa
        self.scadenza = self.pausa = self.chiamata = self.sospesa = self.interrotta = self.difesa = None
        self.coda, self.fatti, self.scelte = [], set(), {}
        if self.fine:  # era già decisa, mancava solo l'annuncio
            return self._fine()
        self.fase, self.fine = 'fine', 'interrotta'
        self.narra('aprite' if al_buio else None, 'interrotta')
        self.narr['testo'] = self.narr['voci'][-1]['testo']

    def premi(self):
        mira, accuse = {}, Counter()
        for e in self.cronaca:
            coppie = e['sospetti'] if e['tipo'] == 'notte' else e['voti']
            for chi, su in coppie.items():
                if e['tipo'] == 'voto':
                    accuse[su] += 1
                if RUOLI[self.g(chi).ruolo]['squadra'] != 'lupi':
                    ok, tot = mira.get(chi, (0, 0))
                    mira[chi] = (ok + (self.g(su).ruolo == 'lupo'), tot + 1)
        out = []
        buoni = [(ok / tot, ok, i, tot) for i, (ok, tot) in mira.items() if ok]
        if buoni:
            _, ok, i, tot = max(buoni)
            out.append(dict(id=i, titolo='Occhio di falco', testo=f'{ok} accuse su {tot} erano per un lupo' if ok > 1 else f'Un’accusa su {tot} era per un lupo' if tot > 1 else 'Una sola accusa, ma era per un lupo'))
        if accuse:
            i, v = accuse.most_common(1)[0]
            out.append(dict(id=i, titolo='Capro espiatorio', testo='Un voto ricevuto' if v == 1 else f'{v} voti ricevuti in tutta la partita'))
        return out

    def rivincita(self):
        if self.fase != 'fine':
            raise Errore('La partita non è finita.')
        for g in self.giocatori:
            g.azzera()
        self.giocatori = [g for g in self.giocatori if g.online or g.id == self.host]
        self.fase = 'lobby'
        self._pulisci()
        if not self.comp_manuale:
            self._aggiorna_comp()

    # --- cosa vede ogni telefono: qui si decide cosa resta segreto
    def vista(self, g):
        finita = self.fase == 'fine'
        # i ruoli si scoprono tutti insieme, solo a partita finita: né la voce né i telefoni dicono mai chi era un morto
        out = dict(fase=self.fase, passo=self.passo, turno=self.turno, codice=self.codice, host=self.host, narr=self.narr, scadenza=self.scadenza if self.fase in ('giorno', 'difesa') else None, pausa=self.pausa,
                   regole=self.regole, sospesa=bool(self.sospesa),
                   giocatori=[dict(id=x.id, nome=x.nome, volto=x.volto, foto=x.foto, tinta=x.tinta, vivo=x.vivo, online=x.online,
                                   **(dict(ruolo=x.ruolo, carta=x.carta) if finita else {})) for x in self.giocatori])
        if self.a_distanza: out['parlo'] = self.puo_parlare(g)
        io = dict(id=g.id, nome=g.nome, vivo=g.vivo)
        if self.fase == 'lobby':
            n = len(self.giocatori)
            out.update(comp=self.comp, contadini=max(0, n - sum(self.comp.values())), manuale=self.comp_manuale,
                       minuti=self.minuti, problema=self.problema(), partenza=self.partenza)
        elif self.fase != 'spiega':  # mentre si spiega, nessuno ha ancora la carta
            io.update(ruolo=g.ruolo, carta=g.carta, colpo=g.colpo, compagni=self.compagni(g))
        out['io'] = io
        if self.fase in ('lobby', 'fine') and self.serata:
            out['serata'] = [dict(id=x.id, **self.serata[x.nome.lower()]) for x in self.giocatori if x.nome.lower() in self.serata]
        chiusi = self.fase == 'notte' and self.a_occhi_chiusi
        if chiusi:  # il telefono si accende solo a chi è stato chiamato
            c = self.chiamata
            out['occhi'] = 'chiusi'
            if c and c['ruolo'] == g.ruolo and g.vivo and c['stato'] == 'agisce':
                out['occhi'] = 'fatto' if g not in self.attesi() else 'aperti'
                out['scadenza'] = self.scadenza if out['occhi'] == 'aperti' else None
                if out['occhi'] == 'aperti' and g.id in self.visioni:
                    out['visione'] = self.visioni[g.id]
            out['compiuto'] = bool(c and c['ruolo'] == g.ruolo and g.vivo and g.id in self.fatti)  # ha fatto la sua mossa: il telefono ne mostra l'esito prima di spegnersi
        elif self.fase in ('ruoli', 'notte', 'visioni', 'voto'):
            chi = self.giocatori if self.fase == 'ruoli' else self.votanti() if self.fase == 'voto' else self.vivi()
            out.update(fatto=g.id in self.fatti, pronti=len(chi) - len(self.attesi()), totale=len(chi))
        a = self.azione(g)
        if a:
            out['azione'] = a
            out['scelta'] = self.scelte.get(g.id, (None, None))[1]
            if a['tipo'] == 'sbrana':
                soci = [l.id for l in self.vivi('lupo') if l is not g]
                out.update(branco={i: self.scelte[i][1] for i in soci if i in self.scelte}, indicati={i: self.indicati[i] for i in soci if self.indicati.get(i)}, indico=self.indicati.get(g.id))
        if self.fase == 'voto':
            out['candidati'] = self.candidati
            if self.regole['voto_diretto'] == 'si':
                out['conta'] = Counter(b for _, b in self.scelte.values())
                if self.regole['voti'] == 'palesi':
                    out['voti'] = {i: b for i, (_, b) in self.scelte.items()}
            ultimi = self.ultimi_al_voto()
            if ultimi:
                out['ultimi'] = dict(chi=[x.id for x in ultimi], ora=not self.in_fila())
        if self.fase == 'visioni' and g.vivo:
            out['visione'] = self.visioni.get(g.id)
        if self.fase == 'alba':
            out['morti'] = self.morti_alba
        if self.fase in ('alba', 'giorno') and not g.vivo and self.regole['ultimo'] == 'dopo' and self.regole['morti'] == 'votano' and g.id in self.ultimi_morti:
            out['ultimo'] = True  # oggi voterà dopo tutti gli altri
        if self.fase == 'difesa':
            d = self.difesa
            out['difesa'] = dict(chi=d['chi'], dopo=d['fila'][:], tutti=d['tutti'], durata=d['durata'])
        if self.fase == 'esito':
            anonimo = self.regole['voti'] == 'anonimi'
            out['esito'] = self.esito | (dict(voti={}) if anonimo else {})
            out['mio_voto'] = self.esito['voti'].get(g.id)
        if finita:
            vinc = [x.id for x in self.giocatori if RUOLI[x.ruolo]['squadra'] == self.fine]
            out.update(vince=self.fine, vincitori=vinc, cronaca=self.cronaca, premi=self.premi())
        return out

    def compagni(self, g):
        if self.a_occhi_chiusi and self.turno == 0:
            return []  # ci si riconosce la prima notte, quando la voce chiama
        noti = {'lupo': ('lupo', 'gufo'), 'massone': ('massone',)}.get(g.ruolo, ())
        if g.ruolo == 'gufo' and self.regole['gufo'] == 'conosce':
            noti = ('lupo',)
        return [dict(id=x.id, ruolo=x.ruolo) for x in self.giocatori if x is not g and x.ruolo in noti]
