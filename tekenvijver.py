"""Tekenvijver: een speler tekent met inkt die opraakt, de anderen raden. Dezelfde boot en spelers als Lettervijver.

server.py roept enkel verwerk() aan, altijd binnen het slot en met acties die met teken_ beginnen. Een fout in dit bestand
raakt de andere spellen niet: de tekenronde stopt dan en de boot vaart verder. De tekening zelf is een lijst opdrachten:
  ['l', kleur, dikte]      nieuwe lijn        [x, y, x, y, ...]   punten erbij, van 0 tot 1000
  ['u']                    laatste lijn weg   ['w']               blad leeg
Elk toestel vraagt enkel de opdrachten die het nog niet heeft.
"""
import collections, functools, json, random, re, secrets, threading, time, traceback, uuid, zlib

import tekenlevels
from tekenwoorden import WOORDEN

S = None                                               # de spelserver, gekoppeld in server.py
PAD = '/tekenvijver'
OPTIES = {'lengte': (1, 2, 3), 'tijd': (60, 90, 120), 'niveau': (0, 1, 2)}   # lengte: keer dat iedereen tekent. niveau 2: eigen woorden uit de pot
KIES_TIJD, TOON_TIJD, STEM_TIJD, GALERIJ = 15, 9, 45, 60
KLEUREN, DIKTES = 13, (8, 18, 40)                      # kleur 0 is de gom
INKT, BIJ, KOST, STIP = 12000, 120, (1, 1.5, 2.5), 12  # volle pot, wat er per seconde bijkomt, verbruik per dikte, en een stip
MAX_GETALLEN, MAX_OPS = 12000, 3000                    # per tekening, zodat een tekening nooit de server vult
WAARDE = (1, 1.5, 2)                                   # makkelijk, gemiddeld, moeilijk
MAX_POT, MAX_WOORD = 6, 24                             # eigen woorden per speler, en letters per woord


def rond(x):
    return int(x + .5)


def kern(tekst):
    """Een gok zonder lidwoord, hoofdletters, accenten en spaties."""
    return S.schoon(re.sub(r"^\s*(een|de|het|'t|n)\s+", '', str(tekst).lower()))


def namen(woord):
    return {kern(w) for w in woord.split('|')}


@functools.cache
def anders():
    """Andere namen die we al kennen, zoals gsm|telefoon."""
    return {k: w for lijst in WOORDEN for w in lijst for k in namen(w)}


def afstand(a, b):
    """Aantal letters verschil, twee omgewisselde letters tellen als een."""
    voor, rij = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nieuw = [i]
        for j, y in enumerate(b, 1):
            n = min(rij[j] + 1, nieuw[-1] + 1, rij[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                n = min(n, voor[j - 2] + 1)
            nieuw.append(n)
        voor, rij = rij, nieuw
    return rij[-1]


def enkelvoud(w):
    """Het woord zelf, en wat er het enkelvoud van kan zijn: kippen wordt kip, bomen boom, druiven druif, eieren ei."""
    uit = {w}
    for eind in ('en', 'eren', 's'):
        k = w[:-len(eind)]
        if not w.endswith(eind) or len(k) < 2:
            continue
        vormen = {k}
        if k[-1] == k[-2]:
            vormen.add(k[:-1])                         # kipp, kip
        elif len(k) > 2 and k[-2] in 'aeou' and k[-3] not in 'aeiou':
            vormen.add(k[:-1] + k[-2:])                # bom, boom
        uit |= vormen | {v[:-1] + {'v': 'f', 'z': 's'}[v[-1]] for v in vormen if v[-1] in 'vz'}
    return uit


def bijna(gok, goed):
    for w in goed:
        if enkelvoud(gok) & enkelvoud(w):
            return True
        if len(gok) > 3 and afstand(gok, w) <= (2 if len(w) > 7 else 1):
            return True
        if len(w) > 2 and re.fullmatch(re.escape(w) + '(s|en|je|tje|pje|etje|jes|tjes)', gok):
            return True
    return False


class Spel:
    def __init__(self, boot):
        self.boot, self.fase, self.inst = boot, 'lobby', {'lengte': 1, 'tijd': 90, 'niveau': 0}
        self.pot, self.af = [], set()                  # eigen woorden van de spelers, en wie klaar is met schrijven
        self.gehad, self.cache = set(), (0, 0, [])     # woorden die al kwamen, en de spelerslijst van deze seconde
        self.schoon()

    def schoon(self):
        self.reik_uit()                                # wie nog niet stemde, wacht te lang
        self.goeds, self.oogst, self.uitgereikt = {}, {}, False      # xp van dit spel, zie tekenlevels.py
        self.punten, self.getekend, self.geraden = {}, {}, {}
        self.nr, self.tekenaar, self.woord, self.keuze, self.niv = 0, None, '', [], 0
        self.ops, self.getallen, self.inkt, self.inkt_t = [], 0, INKT, 0
        self.herkans = set()                           # wie zijn beurt al eens terugkreeg
        self.goed, self.gokt, self.vorig = {}, {}, ''      # vorig: het woord van de vorige tekening
        self.eind, self.start, self.open, self.winst, self.reden = 0, 0, [], {}, ''
        self.schrijvers, self.uit_pot = {}, False      # wie het woord van nu bedacht: profiel en naam
        self.galerij, self.harten, self.id = [], {}, secrets.token_hex(4)

    # ---- Wie doet mee ----
    def mee(self):
        return [p for p in self.boot.spelers.values() if self.boot.speelt(p) and self.boot.actief(p)]

    def raders(self):
        return [p for p in self.mee() if p.id != self.tekenaar and p.prof not in self.schrijvers]

    def nog(self):
        """Hoeveel tekeningen er nog komen met wie nu aan boord is."""
        n = self.inst['lengte']
        return sum(max(0, n - self.getekend.get(p.id, 0)) for p in self.mee())

    # ---- Verloop ----
    def begin(self):
        if len(self.mee()) < 2:
            raise S.Fout('Tekenvijver heeft minstens 2 spelers nodig: één tekent, de anderen raden.')
        self.schoon()
        if self.inst['niveau'] != 2:
            return self.volgende()
        self.ruim_pot()
        self.fase, doel = 'schrijf', self.doel()       # wie in de lobby al genoeg schreef, is meteen klaar
        self.af = {p.id for p in self.mee() if sum(e['wie'] == p.prof for e in self.pot) >= doel}
        self.tik()

    # ---- De pot met eigen woorden ----
    def ruim_pot(self):
        """Wat nog niemand zag, blijft in de pot voor een volgend spel."""
        aan = {p.prof for p in self.boot.spelers.values()}
        self.pot = [e for e in self.pot if not e['gezien'] and e['wie'] in aan]

    def doel(self):
        return 3 if self.inst['lengte'] == 1 else 5

    def schrijf(self, p, tekst):
        w = ' '.join(''.join(c for c in str(tekst or '')[:80] if c.isprintable() and c != '|').split())
        w = re.sub(r"^(een|de|het|'t)\s+", '', w, flags=re.I)
        if len(w) > MAX_WOORD:
            raise S.Fout(f'Dat is te lang. Een woord heeft hoogstens {MAX_WOORD} letters.')
        if len(kern(w)) < 2:
            raise S.Fout('Schrijf een woord met minstens 2 letters.')
        eigen = [e for e in self.pot if e['wie'] == p.prof]
        if any(kern(w) in namen(e['w']) for e in eigen):
            raise S.Fout('Dat woord heb je al.')
        if len(eigen) >= MAX_POT:
            raise S.Fout(f'Je hebt al {MAX_POT} woorden.')
        ook = [x for x in anders().get(kern(w), '').split('|') if x and kern(x) != kern(w)]
        if self.fase == 'lobby' and not self.pot:      # wie de pot vult, wil er ook uit tekenen
            self.inst['niveau'] = 2
        self.pot.append({'w': '|'.join([w, *ook]), 'wie': p.prof, 'naam': p.naam, 'gezien': False, 'op': False})

    def bedacht(self, woord):
        """Iedereen die dit woord, of een andere naam ervoor, in de pot stak."""
        return {e['wie']: e['naam'] for e in self.pot if namen(e['w']) & namen(woord)}

    def uit_de_pot(self):
        """Woorden voor deze tekenaar. Er is altijd iemand die het woord niet zelf bedacht en dus kan raden."""
        ik, mee, vers, eigen, oud = self.boot.spelers[self.tekenaar].prof, self.mee(), {}, {}, {}
        for e in random.sample(self.pot, len(self.pot)):
            wie = self.bedacht(e['w'])
            if e['op'] or all(p.id == self.tekenaar or p.prof in wie for p in mee):
                continue
            groep = oud if e['gezien'] else eigen if ik in wie else vers
            if not any(namen(e['w']) & namen(w) for w in groep):
                groep[e['w']] = e['wie']
        beurt = {p.prof: self.getekend.get(p.id, 0) for p in mee}      # eerst woorden van wie nog moet tekenen: die kan ze zelf niet krijgen
        lijst = sorted(vers, key=lambda w: beurt.get(vers[w], 99)) or list(eigen) or list(oud)
        ruim = sum(not e['gezien'] for e in self.pot) // (self.nog() + 1)      # een kleine pot moet voor elke tekening iets overhouden
        keuze = lijst[:min(3, max(1, ruim))]
        for e in self.pot:
            e['gezien'] = e['gezien'] or any(namen(e['w']) & namen(w) for w in keuze)
        random.shuffle(keuze)
        return keuze

    def volgende(self):
        mee = self.mee()
        if len(mee) < 2 or not self.nog():
            return self.slot(uitgespeeld=not self.nog())
        laagst = min(self.getekend.get(p.id, 0) for p in mee)
        kan = [p for p in mee if self.getekend.get(p.id, 0) == laagst]
        kan = [p for p in kan if p.id != self.tekenaar] or kan
        self.nr += 1
        self.tekenaar = random.choice(kan).id
        self.getekend[self.tekenaar] = self.getekend.get(self.tekenaar, 0) + 1
        self.schrijvers = {}
        self.keuze = self.uit_de_pot() if self.inst['niveau'] == 2 else []
        self.uit_pot = bool(self.keuze)                # is de pot leeg, dan springt het spel bij
        self.keuze = self.keuze or [self.trek(0 if self.inst['niveau'] else n) for n in range(3)]
        self.woord, self.ops, self.getallen, self.goed, self.winst, self.open = '', [], 0, {}, {}, []
        self.fase, self.eind = 'kies', time.time() + KIES_TIJD

    def trek(self, n):
        vrij = [w for w in WOORDEN[n] if w not in self.gehad]
        if not vrij:
            self.gehad -= set(WOORDEN[n])
            vrij = WOORDEN[n]
        w = random.choice(vrij)
        self.gehad.add(w)
        return w

    def kies(self, i):
        self.woord, self.niv = self.keuze[i], 0 if self.inst['niveau'] else i
        if self.uit_pot:
            self.schrijvers = self.bedacht(self.woord)
            for e in self.pot:
                e['op'] = e['op'] or bool(namen(e['w']) & namen(self.woord))
        for w in self.keuze:                           # niet gekozen: dat woord mag later nog eens komen
            if w != self.woord:
                self.gehad.discard(w)
        self.fase, self.start = 'teken', time.time()
        self.eind, self.inkt, self.inkt_t = self.start + self.inst['tijd'], INKT, self.start

    def klaar(self, reden=''):
        """Einde van een tekening: punten voor de tekenaar en het blad in de galerij."""
        self.reden, over, self.vorig = reden, self.inkt_nu(), self.toonwoord()
        if self.goed and self.tekenaar in self.boot.spelers:
            kon = max(len(self.goed), len(self.raders()))
            deel = len(self.goed) / kon
            gemiddeld = rond(sum(self.goed.values()) / kon)
            for q in self.mee():                       # wie het woord bedacht, kon niet raden en krijgt wat de raders gemiddeld kregen
                if q.prof in self.schrijvers and q.id != self.tekenaar:
                    self.geef(q.id, gemiddeld)
                    self.scoor(q.id, 'bedacht')
            self.scoor(self.tekenaar, 'teken', deel)
            self.geef(self.tekenaar, rond((8 * deel + 3 * over / INKT) * WAARDE[self.niv]))
        p = self.boot.spelers.get(self.tekenaar)
        if self.ops and p:
            ops, van = json.dumps(self.ops, separators=(',', ':')), 0 if reden in ('over', 'weg') else max(len(self.goed), len(self.raders()))
            self.galerij = [*self.galerij[-GALERIJ + 1:], {'id': S.avond.teken_bij(self.boot, p, self.toonwoord(), len(self.goed), van, ops), 'nr': self.nr, 'wie': p.id, 'naam': p.naam, 'woord': self.toonwoord(), 'goed': len(self.goed),
                                                          'ops': ops}]
        self.fase, self.eind = 'toon', time.time() + TOON_TIJD

    def slot(self, uitgespeeld=False):
        uit = self.fase == 'toon' and not self.nog()   # uitgespeeld, dus het telt voor de avondstand
        if self.fase in ('kies', 'teken'):
            self.woord = ''
        # Stemmen kan tot na de eindshow op het grote scherm. Wie niet stemt, houdt het Gouden Penseel dus niet tegen.
        self.fase, self.eind = 'einde', time.time() + STEM_TIJD + 5 * len(self.galerij)
        if uit:
            aan = {p.id for p in self.mee()}
            S.avond.tel(self.boot, 'tekenvijver', [(p, self.punten.get(p.id, 0)) for p in self.boot.spelers.values() if self.boot.speelt(p) and (p.id in aan or p.id in self.punten)])
        self.ruim_pot()
        if self.galerij:
            hoog = max(self.punten.values(), default=0)
            rijen = [(p.prof, self.punten.get(p.id, 0), self.geraden.get(p.id, 0), self.getekend.get(p.id, 0), 0 < hoog == self.punten.get(p.id, 0))
                     for p in self.boot.spelers.values() if p.id in self.punten or p.id in self.getekend]
            bewaar(self.boot.code, rijen)
            self.verdeel(uitgespeeld, hoog)

    # ---- Xp: telt stil mee en komt pas op het einde. Wie eerder van boord gaat, krijgt niets. ----
    def scoor(self, wie, wat, deel=1):
        n, xp = self.goeds.setdefault(wie, {}).get(wat, (0, 0))
        self.goeds[wie][wat] = n + 1, xp + rond(tekenlevels.PUNTEN[wat][1] * deel)

    def verdeel(self, uitgespeeld, hoog):
        for p in self.boot.spelers.values():
            if p.kijker or not (p.id in self.punten or p.id in self.getekend or p.id in self.gokt):
                continue
            if 0 < hoog == self.punten.get(p.id, 0):
                self.scoor(p.id, 'win')
            if uitgespeeld:
                self.scoor(p.id, 'mee')
            if self.goeds.get(p.id):
                self.oogst[p.id] = {'van': tekenlevels.tv(S.PROFIELEN[p.prof])['xp'], 'bij': 0}
                self.betaal(p, sum(xp for _, xp in self.goeds[p.id].values()))

    def betaal(self, p, xp):
        v = S.PROFIELEN[p.prof]
        tekenlevels.verdien(v, xp)
        self.oogst[p.id]['bij'] += xp
        v['t'], self.cache = time.time(), (0, 0, [])
        S.bewaar_scores(p.prof)

    def stem(self, p, blad):
        """Gouden Penseel: een stem per speler, niet voor jezelf. Zodra iedereen stemde, wordt het uitgereikt."""
        if self.uitgereikt or not any(g['nr'] == blad and g['wie'] != p.id for g in self.galerij):
            return
        self.harten[p.id] = blad
        if all(q.id in self.harten for q in self.mee() if any(g['wie'] != q.id for g in self.galerij)):
            self.reik_uit()

    def reik_uit(self):
        if self.fase != 'einde' or self.uitgereikt or not self.harten:
            return
        self.uitgereikt, tel = True, collections.Counter(self.harten.values())
        for wie in {g['wie'] for g in self.galerij if tel[g['nr']] == max(tel.values())}:
            if wie in self.oogst and wie in self.boot.spelers:
                self.scoor(wie, 'penseel')
                self.betaal(self.boot.spelers[wie], tekenlevels.PUNTEN['penseel'][1])

    def oogstbeeld(self, wie):
        o = self.oogst[wie]
        van, na = tekenlevels.niveau(o['van']), tekenlevels.niveau(o['van'] + o['bij'])
        return {'bij': o['bij'], 'van': van['l'], 'na': na, 'nieuw': tekenlevels.tussen(van['l'], na['l']),
                'rijen': [[tekst, *self.goeds[wie][k]] for k, (tekst, _) in tekenlevels.PUNTEN.items() if k in self.goeds[wie]]}

    def draag(self, p, soort, sleutel):
        v = S.PROFIELEN[p.prof]
        if not tekenlevels.draag(v, soort, sleutel):
            raise S.Fout('Dit heb je nog niet verdiend.')
        v['t'], self.cache = time.time(), (0, 0, [])
        S.bewaar_scores(p.prof)

    def tik(self):
        nu = time.time()
        if self.fase in ('kies', 'teken'):
            p = self.boot.spelers.get(self.tekenaar)
            if not p or not self.boot.actief(p) or not self.boot.speelt(p):
                if not self.goed and self.tekenaar not in self.herkans:      # even weg: wie terugkomt, tekent later in het spel toch nog
                    self.herkans.add(self.tekenaar)
                    self.getekend[self.tekenaar] -= 1
                return self.klaar('weg')
        if self.fase == 'schrijf':
            mee = self.mee()
            if len(mee) > 1 and self.pot and all(p.id in self.af for p in mee):
                self.volgende()
        elif self.fase == 'kies' and nu >= self.eind:
            self.kies(random.randrange(len(self.keuze)))
        elif self.fase == 'teken':
            raders = self.raders()
            if nu >= self.eind:
                self.klaar('tijd')
            elif raders and all(p.id in self.goed for p in raders):
                self.klaar('iedereen')
            elif self.schrijvers and not raders:       # enkel wie het woord bedacht, is er nog
                self.klaar()
            else:
                self.hint(nu)
        elif self.fase == 'toon' and nu >= self.eind:
            self.volgende()
        elif self.fase == 'einde' and nu >= self.eind:
            self.reik_uit()

    def hint(self, nu):
        """Halfweg en op driekwart komt er een letter boven water."""
        w = self.toonwoord()
        n, deel = sum(c.isalpha() for c in w), (nu - self.start) / self.inst['tijd']
        while len(self.open) < (deel >= .5) * (n > 3) + (deel >= .75) * (n > 5):
            self.open.append(random.choice([i for i, c in enumerate(w) if c.isalpha() and i not in self.open]))

    # ---- Punten ----
    def geef(self, wie, n):
        self.punten[wie] = self.punten.get(wie, 0) + n
        self.winst[wie] = self.winst.get(wie, 0) + n

    def toonwoord(self):
        return self.woord.split('|')[0]

    def gok(self, p, tekst):
        nu = time.time()
        if self.fase != 'teken' or p.id == self.tekenaar or p.id in self.goed or p.prof in self.schrijvers or not self.boot.speelt(p):
            return None
        if nu - self.gokt.get(p.id, 0) < .4:
            return 'traag'
        self.gokt[p.id] = nu
        tekst = ' '.join(''.join(c for c in str(tekst or '')[:40] if c.isprintable()).split())
        g, juist = kern(tekst), {kern(w) for w in self.woord.split('|')}
        if not g:
            return None
        if g in juist or S.schoon(tekst) in juist:
            over = max(0, self.eind - nu) / self.inst['tijd']
            self.geef(p.id, rond((4 + 6 * over + 2 * (not self.goed)) * WAARDE[self.niv]))
            self.goed[p.id] = self.winst[p.id]
            self.geraden[p.id] = self.geraden.get(p.id, 0) + 1
            self.scoor(p.id, 'raad')
            if len(self.goed) == 1:
                self.scoor(p.id, 'eerst')
            self.tik()
            return 'goed'
        if bijna(g, juist):
            return 'bijna'
        return 'fout'                                  # een gok is geheim: enkel wie hem typte, krijgt dit antwoord

    # ---- Tekenen ----
    def inkt_nu(self):
        nu = min(time.time(), self.eind) if self.fase == 'teken' else self.inkt_t
        return min(INKT, self.inkt + BIJ * max(0, nu - self.inkt_t))

    def lijn(self, d):
        """Nieuwe opdrachten van de tekenaar. Wat al binnen is, wordt overgeslagen, zodat opnieuw sturen altijd mag."""
        van, ops = d.get('van'), d.get('ops')
        if type(van) is not int or not isinstance(ops, list) or van < 0 or van > len(self.ops):
            return {'n': len(self.ops), 'nr': self.nr}
        self.inkt, self.inkt_t = self.inkt_nu(), time.time()
        vol = False
        for op in ops[len(self.ops) - van:]:
            goed = isinstance(op, list) and op and (
                op in (['u'], ['w']) or
                op[0] == 'l' and len(op) == 3 and type(op[1]) is int and 0 <= op[1] < KLEUREN and type(op[2]) is int and 0 <= op[2] < len(DIKTES) or
                len(op) % 2 == 0 and len(op) <= 400 and all(type(x) is int and 0 <= x <= 1000 for x in op))
            if not goed:
                raise S.Fout('Deze lijn klopt niet.')
            vol = len(self.ops) >= MAX_OPS or self.getallen + len(op) > MAX_GETALLEN
            if vol:
                break
            self.verbruik(op)
            self.ops.append(op)
            self.getallen += len(op)
        return {'n': len(self.ops), 'nr': self.nr, 'vol': vol, 'inkt': round(self.inkt)}

    def verbruik(self, op):
        if op[0] == 'l':
            self.pen, self.laatst = op, None
        elif type(op[0]) is int and self.pen[1]:       # de gom kost niets
            weg = 0
            for x, y in zip(op[::2], op[1::2]):
                weg += ((x - self.laatst[0]) ** 2 + (y - self.laatst[1]) ** 2) ** .5 if self.laatst else STIP
                self.laatst = x, y
            self.inkt = max(0, self.inkt - weg * KOST[self.pen[2]])

    pen, laatst = ['l', 1, 0], None

    # ---- Wat een speler te zien krijgt ----
    def lijst(self):
        """Namen en kledij veranderen zelden: een toestel krijgt ze enkel als ze anders zijn dan wat het al heeft."""
        nu = time.time()
        if nu - self.cache[0] > 1:
            rij = [[p.id, p.naam, p.dier, p.kleur, S.niveau(S.PROFIELEN[p.prof]), S.look(S.PROFIELEN[p.prof], p.dier), self.boot.speelt(p),
                    tekenlevels.level(S.PROFIELEN[p.prof]), [tekenlevels.tv(S.PROFIELEN[p.prof])[k] for k in ('hoed', 'ding')]] for p in self.boot.spelers.values() if not p.kijker]
            self.cache = nu, zlib.crc32(json.dumps(rij).encode()), rij
        return self.cache[1:]

    def beeld(self, p, d):
        nu, b, tekent = time.time(), self.boot, p.id == self.tekenaar
        merk, lijst = self.lijst()
        uit = {'aan': True, 'vaart': S.overstap.beeld(b, p), 'avond': S.avond.merk(b, p), 'fase': self.fase, 'ik': p.id, 'host': b.host, 'baas': p.id == b.host, 'speelt': b.speelt(p), 'kijkt': p.kijker, 'beheer': p.beheer, 'code': b.code, 'boot': b.naam,
               'inst': {**self.inst, 'mee': b.inst['mee']}, 'spel': self.id, 'nr': self.nr, 'nog': self.nog() if self.fase != 'lobby' else 0, 'over': max(0, self.eind - nu), 'merk': merk,
               'groot': any(b.actief(q) and not b.speelt(q) for q in b.spelers.values()),
               'slot': b.op_slot, 'ban': [x[:2] for x in b.ban] if p.id == b.host or p.beheer else [],
               'stand': [[q.id, self.punten.get(q.id, 0), b.actief(q), self.goed.get(q.id, 0), self.winst.get(q.id, 0)] for q in b.spelers.values() if not q.kijker]}
        if d.get('merk') != merk:
            uit['spelers'] = lijst
        if self.fase in ('lobby', 'schrijf'):
            uit.update(pot=len(self.pot), mijn=[e['w'].split('|')[0] for e in self.pot if e['wie'] == p.prof and not p.kijker], af=list(self.af), max=MAX_POT, doel=self.doel())
        if self.fase in ('kies', 'teken', 'toon'):
            uit['tekenaar'] = self.tekenaar
        if self.fase == 'kies':
            uit['vorig'] = self.vorig
        if self.fase == 'kies' and tekent:
            uit['keuze'] = [w.split('|')[0] for w in self.keuze]
            uit['waarde'] = [WAARDE[0 if self.inst['niveau'] else i] for i in range(len(self.keuze))]
            uit['uitpot'], uit['potleeg'] = self.uit_pot, self.inst['niveau'] == 2 and not self.uit_pot
        if self.fase in ('teken', 'toon'):
            w = self.toonwoord()
            eigen = p.prof in self.schrijvers and not tekent and b.speelt(p)
            weet = tekent or eigen or p.id in self.goed or self.fase == 'toon'
            uit['eigen'] = eigen
            uit['idee'] = [q.id for q in b.spelers.values() if q.prof in self.schrijvers and b.speelt(q)]      # wie het woord bedacht, nooit het woord zelf
            uit.update(niv=self.niv, tijd=self.inst['tijd'], woord=w if weet else None,
                       masker=[c if not c.isalpha() or weet or i in self.open else None for i, c in enumerate(w)], inkt=round(self.inkt_nu()), n=len(self.ops))
            van = d.get('vanaf')                       # enkel wie de tekening toont, vraagt ze op
            if type(van) is int:
                van = van if d.get('nr') == self.nr and 0 <= van <= len(self.ops) else 0
                uit['van'], uit['ops'] = van, self.ops[van:]
        if self.fase == 'toon':
            uit['reden'], uit['schreef'] = self.reden, list(self.schrijvers.values())
        if self.fase == 'einde':
            tel = collections.Counter(self.harten.values())
            uit.update(harten={k: n for k, n in tel.items()}, hart=self.harten.get(p.id), bladen=len(self.galerij), uitgereikt=self.uitgereikt)
            mijn = {g['id'] for g in self.galerij}
            uit['lach'] = S.avond.lachers([x for x in b.avond.tek if x['id'] in mijn], None if p.kijker else S.avond.sleutel(p))
            hoger = {k: tekenlevels.niveau(o['van'] + o['bij'])['l'] for k, o in self.oogst.items()}
            uit['hoger'] = [[k, l] for k, l in hoger.items() if l > tekenlevels.niveau(self.oogst[k]['van'])['l']]
            if p.id in self.oogst:
                uit['oogst'] = self.oogstbeeld(p.id)
        if self.fase in ('lobby', 'einde') and not p.kijker:
            uit['level'] = tekenlevels.stand(S.PROFIELEN[p.prof])
        return uit


def bij(boot):
    if getattr(boot, 'teken', None) is None:
        boot.teken = Spel(boot)
    return boot.teken


def ga_open(boot, p):
    """De host brengt de hele boot naar Tekenvijver. Na een herstart van de server mag iedereen dat."""
    if boot.naar == PAD:
        return
    vers = boot.hersteld and getattr(boot, 'teken', None) is None and time.time() - boot.gemaakt < 900
    if not (p.id == boot.host or p.beheer or boot.host not in boot.spelers or vers):
        raise S.Fout('Enkel de host kan de boot naar Tekenvijver brengen.')
    if boot.fase in ('spel', 'wijs', 'veiling') or boot.onthult():
        raise S.Fout('In Lettervijver loopt nog een ronde. Wacht tot die klaar is.')
    boot.naar = PAD
    bij(boot)


def verlaat(boot, stop):
    """De boot vaart weg uit Tekenvijver. Een lopend spel telt enkel mee als de host het bewust stopt."""
    spel = bij(boot)
    if spel.fase in ('kies', 'teken', 'toon'):
        if not stop:
            raise S.Fout('Stop eerst dit spel.')
        try:
            spel.slot()
        except Exception:                              # een fout hier mag de boot niet vasthouden
            traceback.print_exc()
    spel.schoon()
    spel.fase = 'lobby'


def doe(actie, d, boot, p):
    if actie == 'open':
        ga_open(boot, p)
    if boot.naar != PAD:
        return {'beeld': {'aan': False, 'vaart': S.overstap.beeld(boot, p), 'ik': p.id, 'baas': p.id == boot.host, 'code': boot.code, 'boot': boot.naam}}
    spel, extra = bij(boot), {}
    spel.tik()
    baas = p.id == boot.host
    if actie == 'gok':
        extra['gok'] = spel.gok(p, d.get('tekst'))
    elif actie == 'kies':
        if spel.fase == 'kies' and p.id == spel.tekenaar and d.get('nr') == spel.nr and type(d.get('i')) is int and 0 <= d['i'] < len(spel.keuze):
            spel.kies(d['i'])
    elif actie in ('woord', 'woordweg', 'af'):         # de pot vullen
        if spel.fase in ('lobby', 'schrijf') and boot.speelt(p):
            if actie == 'woord':
                spel.schrijf(p, d.get('tekst'))
                extra['bij'] = True
            elif actie == 'woordweg':
                spel.pot = [e for e in spel.pot if e['wie'] != p.prof or e['w'].split('|')[0] != d.get('tekst')]
            elif spel.fase == 'lobby':
                pass
            elif d.get('aan') is True:
                spel.af.add(p.id)
                spel.tik()
            else:
                spel.af.discard(p.id)
    elif actie == 'lijn':                              # kort antwoord: dit komt een paar keer per seconde
        if spel.fase == 'teken' and p.id == spel.tekenaar and d.get('nr') == spel.nr:
            return {'lijn': spel.lijn(d)}
        return {'lijn': None}
    elif actie == 'galerij':
        if spel.fase == 'einde':
            return {'spel': spel.id, 'galerij': list(spel.galerij)}
    elif actie == 'hart':
        if spel.fase == 'einde' and boot.speelt(p):
            spel.stem(p, d.get('blad'))
    elif actie in ('kast', 'draag'):                   # wat je met je level verdiende
        if not p.kijker:
            if actie == 'draag':
                spel.draag(p, d.get('soort'), d.get('wat'))
            extra['kast'] = tekenlevels.kast(S.PROFIELEN[p.prof])
    elif actie == 'record':
        return lees_record(p.prof)
    elif actie not in ('open', 'stand'):
        if not (baas or p.beheer):
            raise S.Fout('Alleen de host kan dit.')
        if actie == 'inst' and spel.fase in ('lobby', 'einde'):
            k, v = d.get('naam'), d.get('waarde')
            if k in OPTIES and type(v) is int and v in OPTIES[k]:
                spel.inst[k] = v
            elif k == 'mee' and type(v) is bool and baas:
                boot.inst['mee'], spel.cache = v, (0, 0, [])
        elif actie == 'start' and spel.fase in ('lobby', 'einde'):
            spel.begin()
        elif actie == 'teken' and spel.fase == 'schrijf':      # niet wachten tot iedereen klaar is
            if len(spel.mee()) < 2:
                raise S.Fout('Er zijn minstens 2 spelers nodig.')
            if not spel.pot:
                raise S.Fout('De pot is nog leeg.')
            spel.volgende()
        elif actie == 'verder':                        # tekening overslaan, of niet wachten op de volgende
            if d.get('nr') == spel.nr and spel.fase in ('kies', 'teken'):
                spel.klaar('over')
            elif d.get('nr') == spel.nr and spel.fase == 'toon':
                spel.volgende()
        elif actie == 'stop' and spel.fase in ('kies', 'teken', 'toon'):
            spel.slot()
        elif actie == 'lobby' and spel.fase in ('schrijf', 'einde'):
            spel.schoon()
            spel.fase = 'lobby'
        elif actie == 'terug':                         # de boot vaart terug naar Lettervijver
            verlaat(boot, False)
            boot.naar = None
            return {'beeld': {'aan': False, 'ik': p.id, 'baas': baas, 'code': boot.code, 'boot': boot.naam}}
    return {**extra, 'beeld': spel.beeld(p, d)}


def verwerk(actie, d, boot, p):
    try:
        return doe(actie, d, boot, p)
    except S.Fout:
        raise
    except Exception:                                  # een fout hier mag de boot en de andere spellen niet meesleuren
        traceback.print_exc()
        boot.teken = None
        raise S.Fout('Er ging iets mis in Tekenvijver. Het spel begint opnieuw.')


# ---- Bewaren. Een eigen tabel en een eigen draad: de bestaande tabellen worden enkel gelezen, nooit gewijzigd. ----
TABEL = """
create table if not exists tekenvijver_resultaten (
  spel uuid not null, speler text not null,           -- speler: zelfde vingerafdruk als spelers.merk
  datum timestamptz not null, boot text not null, punten int not null, geraden int not null, getekend int not null, gewonnen boolean not null,
  primary key (spel, speler));
create index if not exists tekenvijver_speler on tekenvijver_resultaten (speler)"""
RIJ, SEIN, STOP, DRAAD, RECORDS = collections.deque(maxlen=2000), threading.Event(), threading.Event(), None, {}


def _zet(taak):
    global DRAAD
    RIJ.append(taak)
    if DRAAD is None:
        DRAAD = threading.Thread(target=_werk, daemon=True)
        DRAAD.start()
    SEIN.set()


def bewaar(code, rijen):
    if S.OPSLAG and rijen:
        _zet(('spel', uuid.uuid4(), time.time(), code, [(S.OPSLAG.merk(c), *r) for c, *r in rijen]))


def wis(code):
    """Een verwijderd account verdwijnt ook uit deze tabel."""
    if S.OPSLAG:
        _zet(('wis', S.OPSLAG.merk(code)))


def _maak(c):
    with c.transaction():
        c.execute('select pg_advisory_xact_lock(726354)')
        c.execute(TABEL)


def _schrijf(taken):
    with S.OPSLAG.verbind() as c:
        _maak(c)
        for t in taken:
            if t[0] == 'wis':
                c.execute('delete from tekenvijver_resultaten where speler = %s', (t[1],))
            else:
                for merk, *r in t[4]:
                    c.execute('insert into tekenvijver_resultaten values (%s, %s, to_timestamp(%s), %s, %s, %s, %s, %s) on conflict do nothing', (t[1], merk, t[2], t[3], *r))


def _werk():
    pauze = 5
    while True:
        SEIN.wait()
        SEIN.clear()
        taken = list(RIJ)
        try:
            if taken:
                _schrijf(taken)
                for t in taken:
                    if RIJ and RIJ[0] is t:
                        RIJ.popleft()
            pauze = 5
        except Exception as e:                         # enkel de soort: de volledige tekst kan stukken van de sleutel bevatten
            print('Tekenvijver bewaren lukte niet:', type(e).__name__, flush=True)
            if STOP.wait(pauze):
                return
            pauze = min(pauze * 2, 300)
            SEIN.set()
        if STOP.is_set() and not RIJ:
            return


def sluit(wachttijd=8):
    STOP.set()
    SEIN.set()
    if DRAAD:
        DRAAD.join(wachttijd)


def lees_record(prof):
    """Geeft een functie terug die pas na het slot loopt, zodat het spel nooit op de database wacht."""
    opslag = S.OPSLAG
    if not opslag:
        return {'record': None}

    def haal():
        x = RECORDS.get(prof)
        if not x or time.time() - x[0] > 20:
            try:
                with opslag.verbind() as c:
                    if not c.execute("select to_regclass('tekenvijver_resultaten')").fetchone()[0]:
                        return {'record': None}
                    r = c.execute('select count(*), coalesce(sum(punten), 0), coalesce(sum(geraden), 0), coalesce(sum(getekend), 0), count(*) filter (where gewonnen), coalesce(max(punten), 0) '
                                  'from tekenvijver_resultaten where speler = %s', (opslag.merk(prof),)).fetchone()
            except Exception as e:
                print('Tekenvijver lezen lukte niet:', type(e).__name__, flush=True)
                return {'record': None}
            if len(RECORDS) > 300:
                RECORDS.clear()
            x = RECORDS[prof] = time.time(), dict(zip(('spellen', 'punten', 'geraden', 'getekend', 'gewonnen', 'best'), map(int, r)))
        return {'record': x[1]}
    return haal
