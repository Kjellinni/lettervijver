"""Lettervijver Party: spelserver zonder extra pakketten (Python 3.8+).

Start met:  python server.py        (kies zelf een poort met: python server.py 8080)
De server bewaakt sessies, tijd, geldige woorden en scores. Browsers vragen elke seconde de stand op.
"""
import base64, hashlib, hmac, json, math, os, random, re, secrets, socket, sys, threading, time, webbrowser, zlib
from bisect import bisect_left
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAP = os.path.dirname(os.path.abspath(__file__))
BESTAND = {'/': ('index.html', 'text/html; charset=utf-8'), '/qrcode.js': ('qrcode.js', 'text/javascript; charset=utf-8')}
MAX_SPELERS, AFTEL, WEG_NA, HOST_WEG = 100, 4, 20, 90
DIEREN = ['eend', 'kikker', 'vis', 'slak', 'schildpad', 'zwaan']
EXTRA = ['vos', 'uil', 'egel', 'krab', 'inktvis', 'pinguin', 'beer', 'bij', 'kat', 'draak', 'robot', 'spook']      # vrij te spelen
OPTIES = {'tijd': (60, 120, 180, 300), 'rondes': (1, 3, 5, 7), 'bord': (4, 5, 6), 'min': (3, 4, 5),
          'modus': ('klassiek', 'uniek'), 'teams': (0, 2, 3, 4), 'goud': (True, False), 'mee': (True, False), 'tempo': (1, 2, 3)}
STANDAARD = {'tijd': 120, 'rondes': 3, 'bord': 4, 'min': 3, 'modus': 'klassiek', 'teams': 0, 'goud': True, 'mee': True, 'tempo': 2}
GEW = {'e': 17, 'n': 9, 'a': 8, 't': 7, 'r': 7, 'i': 6, 'o': 6, 'd': 5, 's': 5, 'l': 4.6, 'g': 3, 'k': 3.2, 'm': 2.6, 'v': 2,
       'u': 2, 'b': 2, 'p': 2.2, 'h': 2, 'w': 1.3, 'z': 1.1, 'ij': 1.3, 'c': .8, 'f': .8, 'j': .5}

with open(os.path.join(MAP, 'woorden.csv'), encoding='utf-8') as f:
    W = f.read().split()[1:]          # gesorteerd, eerste regel is de kop


def punten(w):
    n = len(w)
    return 1 if n < 5 else 2 if n == 5 else 3 if n == 6 else 5 if n == 7 else 11


def buren(n):
    return [[r * n + k for r in range(max(0, i // n - 1), min(n, i // n + 2))
             for k in range(max(0, i % n - 1), min(n, i % n + 2)) if r * n + k != i] for i in range(n * n)]


def los_op(bord, n, minimum):
    """Alle woorden op het bord. Een voorvoegsel zonder woorden in de lijst wordt meteen afgekapt."""
    B, uit = buren(n), set()

    def ga(i, pre, lo, gebruikt):
        pre += bord[i]
        lo = bisect_left(W, pre, lo)
        if lo == len(W) or not W[lo].startswith(pre):
            return
        if len(pre) >= minimum and W[lo] == pre:
            uit.add(pre)
        gebruikt.add(i)
        for j in B[i]:
            if j not in gebruikt:
                ga(j, pre, lo, gebruikt)
        gebruikt.discard(i)
    for i in range(n * n):
        ga(i, '', 0, set())
    return uit


def maak_bord(n, minimum):
    doel, beste, k = {4: 90, 5: 220, 6: 380}[n] // (minimum - 2), None, n * n / 16
    letters, gew = list(GEW), list(GEW.values())
    tot = time.time() + 1.5
    while time.time() < tot:
        b = []
        while len(b) < n * n:
            l = random.choices(letters, gew)[0]
            if b.count(l) < round((3 if l == 'e' else 1 if l in ('ij', 'c') else 2) * k):
                b.append(l)
        if not .3 <= sum(l in ('a', 'e', 'i', 'o', 'u', 'ij') for l in b) / len(b) <= .5:
            continue
        o = los_op(b, n, minimum)
        if beste is None or len(o) > len(beste[1]):
            beste = b, o
        if len(o) >= doel and any(len(w) > 6 for w in o):
            break
    return beste


GEEN_HINT = {'kut', 'lul', 'pik', 'pis', 'sex', 'hoer'}


class Fout(Exception):
    pass


# ---- Profielen, ranglijst en uitdagingen. Alles staat in scores.json naast dit bestand. ----
SCOREBESTAND = os.environ.get('LV_SCORES') or os.path.join(MAP, 'scores.json')
NIVEAUS = [(0, 'Kikkerdril'), (4, 'Dikkopje'), (10, 'Kikker'), (18, 'Waterhoen'), (27, 'IJsvogel'), (36, 'Vijverkoning')]
# Vijverpad: elke opdracht geeft stappen, en om de 3 stappen ligt er een beloning
PAD = [(3 * i, 'karakter' if i % 2 else 'wereld') for i in range(1, 13)]
MIJLPALEN = [('rondes', 1, 1, 'Speel je eerste ronde'), ('rondes', 5, 1, 'Speel 5 rondes'), ('rondes', 15, 2, 'Speel 15 rondes'), ('rondes', 40, 3, 'Speel 40 rondes'),
             ('woorden', 10, 1, 'Vind 10 woorden'), ('woorden', 75, 1, 'Vind 75 woorden'), ('woorden', 250, 2, 'Vind 250 woorden'), ('woorden', 750, 3, 'Vind 750 woorden'),
             ('langste', 5, 1, 'Vind een woord van 5 letters'), ('langste', 6, 1, 'Vind een woord van 6 letters'), ('langste', 7, 2, 'Vind een woord van 7 letters'), ('langste', 8, 3, 'Vind een woord van 8 letters'),
             ('uniek', 10, 1, 'Vind 10 unieke woorden'), ('uniek', 30, 2, 'Vind 30 unieke woorden'), ('uniek', 100, 3, 'Vind 100 unieke woorden'),
             ('winst', 1, 1, 'Win een ronde tegen anderen'), ('winst', 5, 2, 'Win 5 rondes'), ('winst', 15, 3, 'Win 15 rondes'),
             ('opdr', 3, 2, 'Haal 3 dag- of weekuitdagingen'), ('opdr', 10, 3, 'Haal 10 dag- of weekuitdagingen')]
# Werelden. De voorwaarde geldt enkel nog voor profielen van voor het Vijverpad.
WERELDEN = {'vijver': ('Lelievijver', 'rondes', 0, 'Vanaf het begin beschikbaar'), 'strand': ('Schelpenstrand', 'rondes', 5, 'Speel 5 rondes'),
            'bos': ('Herfstbos', 'woorden', 75, 'Vind 75 woorden'), 'bakkerij': ('Koekjesbakkerij', 'uniek', 30, 'Vind 30 woorden die niemand anders heeft'),
            'ruimte': ('Sterrenruimte', 'langste', 7, 'Vind een woord van 7 letters of meer'), 'winter': ('IJsmeer', 'winst', 5, 'Win 5 rondes tegen anderen'),
            'schat': ('Schatkamer', 'opdr', 5, 'Haal 5 dag- of weekuitdagingen')}
LEEG = {'naam': '', 'dier': 'eend', 'kleur': 0, 'woorden': 0, 'punten': 0, 'tijd': 0, 'rondes': 0, 'winst': 0, 'reeks': 0,
        'topreeks': 0, 'verslagen': 0, 'tegen': 0, 'langste': '', 'schelpen': 0, 'dag': None, 'week': None, 'tel': None, 'thema': 'vijver',
        'open': None, 'mijl': [], 'beloond': 0, 'keuzes': 0, 'eigen': []}


def laad_scores():
    try:
        with open(SCOREBESTAND, encoding='utf-8') as f:
            return {c: {**LEEG, 'mijl': [], 'eigen': [], **v} for c, v in json.load(f).items()}
    except FileNotFoundError:
        return {}
    except (ValueError, AttributeError, TypeError):    # beschadigd: bewaar het oude bestand en begin opnieuw
        os.replace(SCOREBESTAND, SCOREBESTAND + '.kapot')
        return {}


PROFIELEN = laad_scores()


def bewaar_scores():
    try:
        with open(SCOREBESTAND + '.tmp', 'w', encoding='utf-8') as f:
            json.dump({c: v for c, v in PROFIELEN.items() if v['schelpen'] or v['rondes'] or v['dag']}, f, ensure_ascii=False)
        os.replace(SCOREBESTAND + '.tmp', SCOREBESTAND)
    except OSError as e:
        print('Scores bewaren lukte niet:', e, flush=True)


def nieuw_profiel():
    while True:
        code = ''.join(secrets.choice('BCDFGHJKLMNPQRSTVWXZ23456789') for _ in range(8))
        if code not in PROFIELEN:
            PROFIELEN[code] = {**LEEG, 'mijl': [], 'eigen': [], 'id': secrets.token_hex(4)}
            return code


def cijfers(v):
    """Vijverscore = vorm x ervaring + volume (de uitleg staat ook in het spel)."""
    m = v['tijd'] / 60
    wpm, ppm = (v['woorden'] / m, v['punten'] / m) if m else (0, 0)
    versl = v['verslagen'] / v['tegen'] if v['tegen'] else 0
    vorm = 40 * wpm + 25 * ppm + 100 * versl
    score = vorm * m / (m + 20) + 50 * math.log10(1 + v['woorden'])
    return {'id': v['id'], 'naam': v['naam'], 'dier': v['dier'], 'kleur': v['kleur'], 'niv': niveau(v), 'score': round(score), 'wpm': round(wpm, 2),
            'ppm': round(ppm, 2), 'versl': round(100 * versl), 'woorden': v['woorden'], 'tijd': round(v['tijd']), 'rondes': v['rondes'],
            'winst': v['winst'], 'topreeks': v['topreeks'], 'langste': v['langste']}


def teller(v):
    if v['tel'] is None:                               # oudere profielen beginnen met wat ze al behaalden
        v['tel'] = {'rondes': v['rondes'], 'woorden': v['woorden'], 'langste': len(v['langste']), 'winst': v['winst'], 'uniek': 0, 'opdr': 0}
    return v['tel']


def open_werelden(v):
    if v['open'] is None:
        v['open'] = [k for k, (_, wat, doel, _) in WERELDEN.items() if teller(v)[wat] >= doel]
    return v['open']


def vooruit(v):
    """Kent nieuwe mijlpalen en beloningen toe, en geeft terug wat er veranderde."""
    uit, werelden = [], open_werelden(v)
    for wat, doel, stappen, tekst in MIJLPALEN:
        if f'{wat}{doel}' not in v['mijl'] and teller(v)[wat] >= doel:
            v['mijl'].append(f'{wat}{doel}')
            v['schelpen'] += stappen
            uit.append({'soort': 'opdracht', 'tekst': tekst, 'stappen': stappen})
    while v['beloond'] < len(PAD) and v['schelpen'] >= PAD[v['beloond']][0]:
        dicht = [k for k in WERELDEN if k not in werelden]
        if PAD[v['beloond']][1] == 'wereld' and dicht:
            werelden.append(dicht[0])
            uit.append({'soort': 'wereld', 'id': dicht[0]})
        else:
            v['keuzes'] += 1
        v['beloond'] += 1
    return uit


def keuze(v):
    """Drie personages om uit te kiezen. Het aanbod blijft gelijk tot de speler kiest."""
    rest = [d for d in EXTRA if d not in v['eigen']]
    random.Random(f"{v['id']}{len(v['eigen'])}").shuffle(rest)
    return rest[:3] if v['keuzes'] > 0 else []


def profielbeeld(v, heb):
    n = niveau(v)
    b = {'id': v['id'], 'stap': v['schelpen'], 'niv': n, 'titel': NIVEAUS[n][1], 'thema': v['thema'], 'open': open_werelden(v), 'eigen': v['eigen'], 'keuze': keuze(v),
         'pad': PAD, 'opdr': [opdracht(v, 'dag'), opdracht(v, 'week')],
         'mijl': [[tekst, min(teller(v)[wat], doel), doel, st, f'{wat}{doel}' in v['mijl']] for wat, doel, st, tekst in MIJLPALEN]}
    b['rondes'] = teller(v)['rondes']
    b['nr'] = f'{zlib.crc32(json.dumps(b).encode()):08x}'
    return {'nr': heb} if b['nr'] == heb else {**b, 'kaart': maak_kaart(v)}


# Op een gratis webserver verdwijnt scores.json bij elke herstart. Daarom bewaart elk toestel een ondertekende kopie van
# het eigen profiel. Bij het meedoen herstelt de server dat profiel als hij het zelf niet meer kent.
SLEUTEL = (os.environ.get('LV_SLEUTEL') or os.environ.get('RENDER_SERVICE_ID') or secrets.token_hex(16)).encode()


def handtekening(b):
    return hmac.new(SLEUTEL, b, hashlib.sha256).hexdigest()[:32]


def maak_kaart(v):
    code = next(c for c, w in PROFIELEN.items() if w is v)
    b = base64.b64encode(json.dumps([code, v], ensure_ascii=False, separators=(',', ':')).encode())
    return handtekening(b) + b.decode()


def lees_kaart(kaart):
    if not isinstance(kaart, str) or not 32 < len(kaart) < 12000 or not kaart.isascii():
        return
    b = kaart[32:].encode()
    if not hmac.compare_digest(handtekening(b), kaart[:32]):
        return
    code, v = json.loads(base64.b64decode(b))
    oud = PROFIELEN.get(code)
    if oud is None or teller(oud)['rondes'] < (v.get('tel') or {}).get('rondes', 0):
        PROFIELEN[code] = {**LEEG, 'mijl': [], 'eigen': [], **v}


def niveau(v):
    return sum(v['schelpen'] >= grens for grens, _ in NIVEAUS) - 1


def opdracht(v, soort):
    """De uitdaging van vandaag of deze week. Die is voor iedereen gelijk en volgt uit de datum."""
    d = time.localtime()
    sleutel = time.strftime('%Y-%m-%d', d) if soort == 'dag' else time.strftime('%G-%V', d)
    if not v[soort] or v[soort]['sleutel'] != sleutel:
        v[soort] = {'sleutel': sleutel, 'n': 0}
    rng, x = random.Random(soort + sleutel), 1 if soort == 'dag' else 5
    letter = rng.choice('ADGKLNORST')
    wat, doel, tekst = rng.choice([('kort', 10, 'Vind {} woorden van 3 letters'), ('lang', 5, 'Vind {} woorden van 5 letters of meer'),
                                   ('letter', 12, 'Vind {} woorden met de letter ' + letter), ('rondes', 3, 'Speel {} rondes'),
                                   ('punten', 25, 'Verdien {} punten')])
    return {'wat': wat, 'letter': letter.lower(), 'doel': doel * x, 'tekst': tekst.format(doel * x), 'n': min(v[soort]['n'], doel * x),
            'loon': 2 if soort == 'dag' else 5, 'titel': 'Vandaag' if soort == 'dag' else 'Deze week'}


def werk_opdrachten_bij(v, woorden):
    uit = []
    for soort in ('dag', 'week'):
        o = opdracht(v, soort)
        erbij = {'kort': sum(len(w) == 3 for w in woorden), 'lang': sum(len(w) > 4 for w in woorden), 'letter': sum(o['letter'] in w for w in woorden),
                 'rondes': 1, 'punten': sum(map(punten, woorden))}[o['wat']]
        if o['n'] < o['doel'] <= v[soort]['n'] + erbij:
            v['schelpen'] += o['loon']
            teller(v)['opdr'] += 1
            uit.append({'soort': 'opdracht', 'tekst': f"{o['titel']}: {o['tekst']}", 'stappen': o['loon']})
        v[soort]['n'] += erbij
    return uit


class Speler:
    def __init__(self, naam, dier, kleur):
        self.id, self.token = secrets.token_hex(4), secrets.token_urlsafe(16)
        self.naam, self.dier, self.kleur, self.team = naam, dier, kleur, 0
        self.totaal, self.gezien = 0, time.time()
        self.alles, self.uniek, self.mis = [], 0, 0
        self.woorden, self.ronde, self.nieuw = {}, 0, []
        self.prof, self.sinds, self.kijker = None, time.time(), False
        self.laatst, self.hint, self.voor = 0, '', 0


class Sessie:
    def __init__(self, code):
        self.code, self.spelers, self.host, self.inst = code, {}, None, dict(STANDAARD)
        self.fase, self.ronde, self.uitslag, self.teller = 'lobby', 0, None, 0
        self.onthul, self.per = 0, 0                   # begin van de onthulling, en seconden per woord
        self.bord, self.oplos, self.goud, self.start, self.eind = [], set(), -1, 0, 0
        self.gemaakt = time.time()
        self.vondsten, self.vnr = [], 0                # laatste vondsten [nummer, dier, lengte], voor het geluid op het scherm
        self.historie, self.wie = [], {}               # score per ronde over de hele sessie, ook na een nieuw spel

    def actief(self, p):
        return time.time() - p.gezien < WEG_NA

    def speelt(self, p):
        return not p.kijker and (p.id != self.host or self.inst['mee'])

    def erbij(self, naam, dier, prof=None, kijker=False):
        oud = next((q for q in self.spelers.values() if q.prof == prof), None) if prof in PROFIELEN else None
        if oud and not self.actief(oud):               # zelfde speler komt terug: score blijft behouden
            oud.token, oud.gezien = secrets.token_urlsafe(16), time.time()
            return oud
        if len(self.spelers) >= MAX_SPELERS:
            raise Fout('Deze sessie zit vol.')
        p = Speler(self.vrije_naam(naam), dier if dier in DIEREN else random.choice(DIEREN), self.teller % 12)
        self.teller += 1
        self.spelers[p.id] = p
        p.kijker = kijker
        if not kijker:                                 # de eerste die meedoet, op gsm of pc, is de host
            self.host = self.host or p.id
        p.prof = prof if prof in PROFIELEN and not oud else nieuw_profiel()
        if dier in PROFIELEN[p.prof]['eigen']:
            p.dier = dier
        self.in_team(p)
        return p

    def vrije_naam(self, naam, zelf=None):
        naam = ''.join(c for c in str(naam or '') if c.isprintable()).strip()[:16] or 'Speler'
        bezet, uit, n = {p.naam.lower() for p in self.spelers.values() if p is not zelf}, naam, 2
        while uit.lower() in bezet:
            uit, n = f'{naam} {n}', n + 1
        return uit

    def in_team(self, p):
        t = self.inst['teams']
        if t:
            tel = [sum(q.team == k and q is not p and self.speelt(q) for q in self.spelers.values()) for k in range(t)]
            p.team = tel.index(min(tel))

    def tik(self):
        nu = time.time()
        if self.fase == 'spel' and nu >= self.eind:
            self.klaar()
        h = self.spelers.get(self.host)
        if h is None or nu - h.gezien > HOST_WEG:      # host verdwenen: de volgende in de rij neemt over
            nieuw = next((p for p in self.spelers.values() if self.actief(p) and not p.kijker), None)
            if nieuw:
                self.host, self.inst['mee'] = nieuw.id, True

    def begin(self):
        if not any(self.speelt(p) for p in self.spelers.values()):
            raise Fout('Er is nog geen speler. Laat iemand de QR-code scannen of speel zelf mee.')
        n = self.inst['bord']
        self.bord, self.oplos = maak_bord(n, self.inst['min'])
        self.goud = random.randrange(n * n) if self.inst['goud'] else -1
        for p in self.spelers.values():
            p.woorden, p.ronde, p.nieuw, p.laatst, p.hint = {}, 0, [], 0, ''
        self.ronde += 1
        self.fase, self.uitslag = 'spel', None
        self.start = time.time() + AFTEL
        self.eind = self.start + self.inst['tijd']

    def woord(self, p, pad):
        nu, n = time.time(), self.inst['bord']
        if self.fase != 'spel' or not self.start <= nu < self.eind or not self.speelt(p):
            return {'ok': False, 'waarom': 'De ronde is niet bezig'}
        B = buren(n)
        if (not isinstance(pad, list) or not 0 < len(pad) <= n * n or any(type(i) is not int or not 0 <= i < n * n for i in pad)
                or len(set(pad)) != len(pad) or any(b not in B[a] for a, b in zip(pad, pad[1:]))):
            return {'ok': False, 'waarom': 'Ongeldige selectie'}
        w = ''.join(self.bord[i] for i in pad)
        if len(w) < self.inst['min']:
            return {'ok': False, 'waarom': f"Minstens {self.inst['min']} letters"}
        goud = self.goud in pad
        pt = punten(w) * (2 if goud else 1)
        if w in p.woorden:
            if pt > p.woorden[w]:                      # zelfde woord, nu via de gouden lelie
                p.ronde += pt - p.woorden[w]
                p.woorden[w] = pt
                return {'ok': True, 'woord': w, 'punten': pt, 'goud': True, 'beter': True}
            return {'ok': False, 'al': True, 'waarom': f'{w} had je al'}
        if w not in self.oplos:
            p.mis += 1
            return {'ok': False, 'waarom': f'{w} staat niet in de lijst'}
        p.woorden[w] = pt
        p.ronde += pt
        p.laatst, p.hint = nu, ''
        self.vnr += 1
        self.vondsten = [*self.vondsten[-19:], [self.vnr, p.dier, len(w)]]
        return {'ok': True, 'woord': w, 'punten': pt, 'goud': goud}

    def telt_mee(self):
        return self.inst['bord'] == 4 and self.inst['min'] == 3

    def naar_ranglijst(self, mee, tot):
        actief = [p for p in mee if p.woorden and tot - max(self.start, p.sinds) >= 30]
        top = max((p.ronde for p in actief), default=0)
        tel = {}
        for p in actief:
            for w in p.woorden:
                tel[w] = tel.get(w, 0) + 1
        for p in actief:
            v = PROFIELEN[p.prof]
            t, p.voor = teller(v), v['schelpen']
            p.nieuw = werk_opdrachten_bij(v, list(p.woorden))
            t['rondes'] += 1
            t['woorden'] += len(p.woorden)
            t['langste'] = max(t['langste'], max(map(len, p.woorden)))
            if len(actief) > 1:
                t['winst'] += p.ronde == top and top > 0
                t['uniek'] += sum(tel[w] == 1 for w in p.woorden)
            p.nieuw += vooruit(v)
        if self.telt_mee() and len(actief) > 1:
            for p in actief:
                v = PROFIELEN[p.prof]
                v['woorden'] += len(p.woorden)
                v['punten'] += sum(map(punten, p.woorden))
                v['tijd'] += tot - max(self.start, p.sinds)
                v['rondes'] += 1
                v['tegen'] += len(actief) - 1
                v['verslagen'] += sum(q.ronde < p.ronde for q in actief)
                won = p.ronde == top and top > 0
                v['winst'] += won
                v['reeks'] = v['reeks'] + 1 if won else 0
                v['topreeks'] = max(v['topreeks'], v['reeks'])
                v['langste'] = max([v['langste'], *sorted(p.woorden)], key=len)
        for p in actief:
            PROFIELEN[p.prof].update(naam=p.naam, dier=p.dier, kleur=p.kleur)
        if actief:
            bewaar_scores()

    def geef_hint(self, p):
        """Na 15 seconden zonder nieuw woord: een zo kort mogelijk woord dat de speler nog niet heeft."""
        nu = time.time()
        if self.fase != 'spel' or not self.speelt(p) or nu >= self.eind or nu - max(self.start, p.laatst, p.sinds) < 14:
            return ''
        if not p.hint:
            over = [w for w in self.oplos if w not in p.woorden and w not in GEEN_HINT]
            kort = min(map(len, over), default=0)
            p.hint = random.choice([w for w in over if len(w) == kort]) if over else ''
        return p.hint

    def onthult(self):
        return self.uitslag is not None and time.time() < self.onthul + self.per * len(self.uitslag['lijst'])

    def klaar(self):
        tot = min(time.time(), self.eind)
        mee = [p for p in self.spelers.values() if self.speelt(p)]
        tel, vooraf = {}, {p.id: p.totaal for p in mee}
        for p in mee:
            for w in p.woorden:
                tel[w] = tel.get(w, 0) + 1
        for p in mee:
            if self.inst['modus'] == 'uniek':
                p.woorden = {w: pt if tel[w] == 1 else 0 for w, pt in p.woorden.items()}
            p.ronde = sum(p.woorden.values())
            p.totaal += p.ronde
            p.alles += p.woorden
            p.uniek += sum(tel[w] == 1 for w in p.woorden)
        self.historie.append({PROFIELEN[p.prof]['id']: p.ronde for p in mee})
        self.naar_ranglijst(mee, tot)
        for p in mee:
            self.wie[PROFIELEN[p.prof]['id']] = {'naam': p.naam, 'dier': p.dier, 'kleur': p.kleur, 'niv': niveau(PROFIELEN[p.prof])}
        lang = sorted(self.oplos - set(tel), key=lambda w: (-len(w), w))
        # elk gevonden woord met wie het vond en hoeveel punten die kreeg, eerst gedeelde, dan unieke woorden
        lijst = sorted(([w, [[p.id, p.woorden[w]] for p in mee if w in p.woorden]] for w in tel), key=lambda x: (len(x[1]) == 1, punten(x[0]), len(x[0]), x[0]))
        self.uitslag = {'nr': secrets.token_hex(4), 'aantal': len(self.oplos), 'samen': len(tel), 'gemist': lang[:24],
                        'langst': sorted(self.oplos, key=lambda w: (-len(w), w))[:6], 'bord': self.bord, 'vooraf': vooraf, 'lijst': lijst}
        self.basis = max(1.4, min(3.2, 90 / max(1, len(lijst))))
        self.onthul, self.per = time.time() + 1, self.basis / self.inst['tempo']
        self.fase = 'einde' if self.ronde >= self.inst['rondes'] else 'uitslag'
        if self.fase == 'einde':
            self.uitslag['prijzen'] = self.prijzen(mee)

    @staticmethod
    def prijzen(mee):
        uit = []

        def prijs(titel, waarde, tekst):
            top = max((waarde(p) for p in mee), default=0)
            if top > 0:
                uit.append({'titel': titel, 'wie': [p.naam for p in mee if waarde(p) == top][:3], 'tekst': tekst(top)})
        prijs('Langste snavel', lambda p: max(map(len, p.alles), default=0), lambda n: 'Langste woord: ' + max((w for p in mee for w in p.alles), key=len))
        prijs('Volste net', lambda p: len(p.alles), lambda n: f'{n} {"woord" if n == 1 else "woorden"} gevonden')
        prijs('Eigen koers', lambda p: p.uniek, lambda n: f'{n} {"woord" if n == 1 else "woorden"} die niemand anders had')
        prijs('Dapperste gokker', lambda p: p.mis, lambda n: f'{n} keer mis gegokt')
        return uit

    def opnieuw(self):
        self.fase, self.ronde, self.uitslag = 'lobby', 0, None
        for p in self.spelers.values():
            p.totaal = p.ronde = p.uniek = p.mis = 0
            p.alles, p.woorden = [], {}

    def sessiestand(self):
        hoog = [max(h.values(), default=0) for h in self.historie]
        lijst = [{**w, 'id': i, 'scores': [h.get(i) for h in self.historie], 'totaal': sum(h.get(i, 0) for h in self.historie),
                  'winst': sum(h.get(i, 0) == t > 0 for h, t in zip(self.historie, hoog))} for i, w in self.wie.items()]
        return sorted(lijst, key=lambda x: (-x['totaal'], x['naam'].lower()))

    def zet_tempo(self, t):
        nu = time.time()
        gedaan = (nu - self.onthul) / self.per          # zoveel woorden zijn al getoond
        self.inst['tempo'], self.per = t, self.basis / t
        self.onthul = nu - gedaan * self.per

    def beeld(self, p, heb=None, hebp=None):
        nu, begonnen = time.time(), self.fase == 'spel' and time.time() >= self.start
        live, v = self.fase == 'spel', PROFIELEN[p.prof]
        return {'code': self.code, 'fase': self.fase, 'ronde': self.ronde, 'inst': self.inst, 'host': self.host, 'ik': p.id,
                'aftel': max(0, self.start - nu) if live else 0, 'over': max(0, self.eind - max(nu, self.start)) if live else 0,
                'bord': self.bord if begonnen else None, 'goud': self.goud if begonnen else -1, 'oplos': len(self.oplos),
                'mijn': list(p.woorden.items()) if live else [], 'uitslag': {'nr': heb} if self.uitslag and self.uitslag['nr'] == heb else self.uitslag,
                'onthul': {'sinds': nu - self.onthul, 'per': self.per} if self.onthult() else None, 'extern': EXTERN, 'ips': IPS, 'vondst': [] if self.speelt(p) else self.vondsten, 'poort': POORT, 'telt': self.telt_mee(), 'nieuw': [] if self.onthult() else p.nieuw,
                'tvthema': PROFIELEN[self.spelers[self.host].prof]['thema'] if self.host in self.spelers else 'vijver',
                'voor': p.voor, 'prof': profielbeeld(v, hebp),
                'spelers': [{'id': q.id, 'naam': q.naam, 'dier': q.dier, 'kleur': q.kleur, 'niv': niveau(PROFIELEN[q.prof]), 'team': q.team, 'totaal': q.totaal + (q.ronde if live else 0),
                             'ronde': q.ronde, 'n': len(q.woorden), 'aan': self.actief(q), 'kijkt': q.kijker, 'speelt': self.speelt(q)} for q in self.spelers.values()]}


HOOFD, EXTERN = None, False      # de gedeelde sessie, en of er al een ander toestel binnenkwam
SESSIES, SLOT, IPS, POORT = {}, threading.RLock(), [], 8000


def nieuwe_sessie():
    nu = time.time()
    for c, s in list(SESSIES.items()):
        if nu - max([p.gezien for p in s.spelers.values()] or [s.gemaakt]) > 3600:
            del SESSIES[c]
    if len(SESSIES) >= 200:
        raise Fout('Er lopen te veel sessies.')
    while True:
        code = ''.join(random.choices('BCDFGHKLMNPRSTVWZ', k=4))
        if code not in SESSIES:
            SESSIES[code] = Sessie(code)
            return SESSIES[code]


def hoofdsessie():
    """Wie het spel opent, komt in dezelfde sessie terecht. Er is pas een host als iemand meedoet."""
    global HOOFD
    if HOOFD is not None and not HOOFD.spelers and HOOFD.ronde + len(HOOFD.historie):
        SESSIES.pop(HOOFD.code, None)                  # iedereen is weg: de volgende groep begint met een lege stand
    if HOOFD is None or HOOFD.code not in SESSIES:
        HOOFD = nieuwe_sessie()
    if not HOOFD.spelers:
        HOOFD.gemaakt = time.time()
    HOOFD.tik()
    return HOOFD


def verwerk(actie, d):
    if actie in ('nieuw', 'join'):
        lees_kaart(d.get('kaart'))
    if actie == 'nieuw':
        s = nieuwe_sessie()
        p = s.erbij(d.get('naam') or 'Host', d.get('dier'), str(d.get('profiel')))
        return {'id': p.id, 'token': p.token, 'profiel': p.prof, 'beeld': s.beeld(p)}
    if actie == 'wacht':
        s = hoofdsessie()
        h = s.spelers.get(s.host)
        return {'code': s.code, 'n': len(s.spelers), 'host': h.naam if h else '', 'ips': IPS, 'poort': POORT, 'extern': EXTERN}
    s = SESSIES.get(str(d.get('code', '')).upper())
    if not s:
        raise Fout('Deze sessie bestaat niet (meer).')
    s.tik()
    if actie == 'join':
        p = s.erbij('Groot scherm' if d.get('kijker') is True else d.get('naam'), d.get('dier'), str(d.get('profiel')), d.get('kijker') is True)
        return {'id': p.id, 'token': p.token, 'profiel': p.prof, 'beeld': s.beeld(p)}
    p = s.spelers.get(str(d.get('id')))
    if not p or not secrets.compare_digest(p.token, str(d.get('token'))):
        raise Fout('Je zit niet meer in deze sessie.')
    p.gezien, extra = time.time(), {}
    if actie == 'woord':
        extra['antwoord'] = s.woord(p, d.get('pad'))
    elif actie == 'hint':
        extra['hint'] = s.geef_hint(p)
    elif actie == 'oefen':                              # los oefenraster in de lobby, zonder punten
        if s.fase != 'lobby':
            raise Fout('Oefenen kan enkel in de lobby.')
        b, o = maak_bord(4, 3)
        return {'oefen': {'bord': b, 'woorden': sorted(o)}}
    elif actie == 'ik':
        if 'naam' in d:
            p.naam = s.vrije_naam(d['naam'], p)
        if d.get('dier') in DIEREN + PROFIELEN[p.prof]['eigen']:
            p.dier = d['dier']
        if s.fase == 'lobby' and type(d.get('team')) is int and 0 <= d['team'] < s.inst['teams']:
            p.team = d['team']
    elif actie == 'sessie':
        return {'lijst': [] if s.onthult() else s.sessiestand(), 'ik': PROFIELEN[p.prof]['id']}
    elif actie == 'scores':
        lijst = [cijfers(v) for v in PROFIELEN.values() if v['rondes']]
        lijst.sort(key=lambda c: -c['score'])
        return {'lijst': lijst[:500], 'ik': cijfers(PROFIELEN[p.prof]), 'profiel': p.prof}
    elif actie == 'profiel':
        code = re.sub('[^A-Z0-9]', '', str(d.get('profiel')).upper())
        if code not in PROFIELEN:
            raise Fout('Deze profielcode bestaat niet op deze spelserver.')
        if any(q.prof == code and q is not p for q in s.spelers.values()):
            raise Fout('Dit profiel speelt al mee in deze sessie.')
        p.prof, p.nieuw = code, []
        extra['profiel'] = code
    elif actie == 'thema':
        v = PROFIELEN[p.prof]
        if d.get('thema') not in open_werelden(v):
            raise Fout('Deze wereld heb je nog niet vrijgespeeld.')
        v['thema'] = d['thema']
        bewaar_scores()
    elif actie == 'karakter':
        v = PROFIELEN[p.prof]
        if d.get('dier') not in keuze(v):
            raise Fout('Dit personage kan je nu niet kiezen.')
        v['eigen'].append(d['dier'])
        v['keuzes'] -= 1
        p.dier = v['dier'] = d['dier']
        bewaar_scores()
    elif actie in ('tempo', 'overslaan') and (p.kijker or p.id == s.host):
        if s.onthult() and actie == 'overslaan':
            s.onthul = 0
        elif s.onthult() and d.get('tempo') in OPTIES['tempo']:
            s.zet_tempo(d['tempo'])
    elif actie == 'weg':
        del s.spelers[p.id]
        s.tik()
        return {}
    elif actie != 'stand':
        if p.id != s.host:
            raise Fout('Alleen de host kan dit.')
        if actie == 'inst' and s.fase == 'lobby':
            k, v = d.get('naam'), d.get('waarde')
            if k in OPTIES and any(v == o and type(v) is type(o) for o in OPTIES[k]):
                s.inst[k] = v
                if k in ('teams', 'mee'):
                    for q in s.spelers.values():
                        q.team = -1
                    for q in s.spelers.values():
                        s.in_team(q)
        elif actie == 'start' and s.fase in ('lobby', 'uitslag') and not s.onthult():
            s.begin()
        elif actie == 'stop' and s.fase == 'spel':
            s.klaar()
        elif actie == 'opnieuw' and s.fase in ('einde', 'uitslag'):
            s.opnieuw()
        elif actie == 'geefhost' and s.fase != 'spel':
            q = s.spelers.get(str(d.get('wie')))
            if not q or not s.actief(q) or q.kijker:
                raise Fout('Deze speler is niet verbonden.')
            s.host, s.inst['mee'] = q.id, True
        elif actie == 'verwijder' and d.get('wie') != p.id:
            s.spelers.pop(str(d.get('wie')), None)
    return {**extra, 'beeld': s.beeld(p, d.get('heb'), d.get('hebp'))}


class Handler(BaseHTTPRequestHandler):
    protocol_version, wbufsize, timeout = 'HTTP/1.1', -1, 60

    def log_message(self, *a):
        pass

    def stuur(self, code, body, soort='application/json; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type', soort)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global EXTERN
        if self.client_address[0] not in ('127.0.0.1', '::1', *IPS):
            EXTERN = True
        b = BESTAND.get(self.path.split('?')[0])
        if not b:
            return self.stuur(404, b'Niet gevonden', 'text/plain')
        with open(os.path.join(MAP, b[0]), 'rb') as f:
            self.stuur(200, f.read(), b[1])

    def do_HEAD(self):                                 # controle door de webhost
        self.send_response(200 if self.path.split('?')[0] in BESTAND else 404)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_POST(self):
        try:
            n = int(self.headers.get('Content-Length', 0))
            if not 0 <= n <= 16384:
                self.close_connection = True
                return self.stuur(413, b'{"fout":"Te groot"}')
            d = json.loads(self.rfile.read(n) or b'{}')
            if not isinstance(d, dict) or not self.path.startswith('/api/'):
                raise ValueError
            with SLOT:
                uit, code = verwerk(self.path[5:], d), 200
        except Fout as e:
            uit, code = {'fout': str(e)}, 409
        except (ValueError, TypeError):
            uit, code = {'fout': 'Ongeldige vraag'}, 400
        self.stuur(code, json.dumps(uit, ensure_ascii=False, separators=(',', ':')).encode())


class Server(ThreadingHTTPServer):
    daemon_threads, request_queue_size, allow_reuse_address = True, 128, os.name != 'nt'


def adressen():
    uit = []
    try:                                              # het adres waarmee deze computer naar buiten gaat
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as k:
            k.connect(('8.8.8.8', 53))                # verstuurt niets, kiest enkel de juiste netwerkkaart
            uit.append(k.getsockname()[0])
    except OSError:
        pass
    try:
        uit += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    return [a for a in dict.fromkeys(uit) if not a.startswith('127.')] or ['127.0.0.1']


if __name__ == '__main__':
    WEB = os.environ.get('PORT')                       # gezet door een webhost zoals Render
    eerste = int(WEB or (sys.argv[1] if len(sys.argv) > 1 else 8000))
    for POORT in range(eerste, eerste + (1 if WEB else 20)):
        try:
            srv = Server(('', POORT), Handler)
            break
        except OSError:
            continue
    else:
        sys.exit('Geen vrije poort gevonden.')
    IPS, EXTERN = ([], True) if WEB else (adressen(), False)
    if WEB:
        print('Lettervijver Party draait op poort', POORT, flush=True)
    else:
        print(f'\nLettervijver Party draait.\n  Op deze computer:      http://localhost:{POORT}\n  Voor andere toestellen: http://{IPS[0]}:{POORT}\n\nLaat dit venster open. Stoppen: Ctrl+C\n', flush=True)
    if not WEB and not os.environ.get('LV_GEEN_BROWSER'):
        threading.Timer(.5, webbrowser.open, [f'http://localhost:{POORT}']).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
