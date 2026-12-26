"""Lettervijver Party: spelserver (Python 3.8+). Enkel de online database vraagt een extra pakket.

Start met:  python server.py        (kies zelf een poort met: python server.py 8080)
De server bewaakt sessies, tijd, geldige woorden en scores. Browsers vragen elke seconde de stand op.
"""
import base64, gzip, hashlib, hmac, json, math, os, random, re, secrets, signal, socket, sys, threading, time, unicodedata, webbrowser, zlib
from bisect import bisect_left
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import avond, dieptes, level, overstap, tekenlevels, tekenvijver

MAP = os.path.dirname(os.path.abspath(__file__))
BESTAND = {'/': ('index.html', 'text/html; charset=utf-8'), '/qrcode.js': ('qrcode.js', 'text/javascript; charset=utf-8'),
           '/tekenvijver': ('tekenvijver.html', 'text/html; charset=utf-8'), '/tekenvijver.js': ('tekenvijver.js', 'text/javascript; charset=utf-8'), '/wissel.js': ('wissel.js', 'text/javascript; charset=utf-8'),
           '/boot.js': ('boot.js', 'text/javascript; charset=utf-8'),
           '/verslag.js': ('verslag.js', 'text/javascript; charset=utf-8'), '/galerij.js': ('galerij.js', 'text/javascript; charset=utf-8'),
           '/avond.js': ('avond.js', 'text/javascript; charset=utf-8'),
           '/tekenlevels.js': ('tekenlevels.js', 'text/javascript; charset=utf-8'), '/hoekqr.js': ('hoekqr.js', 'text/javascript; charset=utf-8'),
           '/figuren.js': ('index.html', 'text/javascript; charset=utf-8')}
DIEPBYTES = json.dumps(dieptes.GEGEVENS, ensure_ascii=False, separators=(',', ':')).encode()
MAX_SPELERS, AFTEL, WEG_NA, HOST_WEG = 100, 4, 20, 90
TEAMNAAM = ['Snoeken', 'Karpers', 'Libellen', 'Otters']
DIEREN = ['eend', 'kikker', 'vis', 'slak', 'schildpad', 'zwaan']
EXTRA = ['vos', 'uil', 'egel', 'krab', 'inktvis', 'pinguin', 'beer', 'bij', 'kat', 'draak', 'robot', 'spook']      # vrij te spelen
OPTIES = {'tijd': (60, 120, 180, 300), 'rondes': (1, 3, 5, 7), 'bord': (4, 5, 6), 'min': (3, 4, 5),
          'modus': ('klassiek', 'uniek'), 'teams': (0, 2, 3, 4), 'goud': (True, False), 'mee': (True, False), 'tempo': (1, 2, 3)}
# Spelvormen met het kleinste aantal spelers. Na elke 3 rondes stemt de groep over 3 willekeurige vormen.
MODI = {'klassiek': 1, 'reiger': 2, 'rik': 1, 'gebied': 2, 'kans': 1, 'eigen': 1, 'estafette': 4, 'spion': 3, 'vlotten': 4, 'omgekeerd': 1, 'ketting': 1, 'veiling': 2, 'oefen': 1}
SPELNAAM = {'ketting': 'Kettingreactie', 'omgekeerd': 'Omgekeerde ronde', 'kans': 'Eén kans', 'rik': 'Samen tegen Rik', 'veiling': 'Woordenveiling'}      # voor opdrachten
# Woordenveiling: seconden om de tijd te kiezen, om te kijken en om te bieden, en de tijden waaruit de groep kiest
V_TIJD, V_KIJK, V_BIED, V_KEUZE, EMOJI = 12, 10, 20, (30, 45, 60, 90), 6
STEM_NA, STEM_TIJD, BEURT, REIGER_STAP, WIJS_TIJD, OEFENTIJD = 3, 25, 15, 30, 60, 30
STANDAARD = {'spel': 'klassiek', 'tijd': 120, 'rondes': 3, 'bord': 4, 'min': 3, 'modus': 'klassiek', 'teams': 0, 'goud': True, 'mee': True, 'tempo': 2}
GEW = {'e': 17, 'n': 9, 'a': 8, 't': 7, 'r': 7, 'i': 6, 'o': 6, 'd': 5, 's': 5, 'l': 4.6, 'g': 3, 'k': 3.2, 'm': 2.6, 'v': 2,
       'u': 2, 'b': 2, 'p': 2.2, 'h': 2, 'w': 1.3, 'z': 1.1, 'ij': 1.3, 'c': .8, 'f': .8, 'j': .5}

with open(os.path.join(MAP, 'woorden.csv'), encoding='utf-8') as f:
    W = f.read().split()[1:]          # gesorteerd, eerste regel is de kop


def punten(w):
    n = len(w)
    return 1 if n < 5 else 2 if n == 5 else 3 if n == 6 else 5 if n == 7 else 11


def punten_om(w, minimum):
    """Omgekeerde ronde: hoe korter, hoe meer waard."""
    return max(1, {0: 5, 1: 3, 2: 2}.get(len(w) - minimum, 1))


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


def tegels(w):
    """Splits een woord in tegels. De IJ is een tegel."""
    return re.findall('ij|.', w)


def schoon(w):
    return re.sub('[^a-z]', '', ''.join(c for c in unicodedata.normalize('NFD', str(w).lower()) if not unicodedata.combining(c)))


def maak_eigen_bord(n, minimum, namen):
    """Een bord met zo veel mogelijk namen van de host erin verstopt. Geeft bord, gewone woorden en verstopte namen."""
    B, letters, gew, beste, tot, ruim = buren(n), list(GEW), list(GEW.values()), None, time.time() + 1.2, n * n * 11 // 16

    def leg(b, stukken, i, pad):
        if b[i] not in (None, stukken[0]) or i in pad:
            return None
        pad = [*pad, i]
        if len(stukken) == 1:
            return pad
        for j in random.sample(B[i], len(B[i])):
            uit = leg(b, stukken[1:], j, pad)
            if uit:
                return uit
        return None
    while time.time() < tot or beste is None:
        b, erin = [None] * (n * n), []
        for w in random.sample(namen, len(namen)):
            st = tegels(w)
            pad = leg(b, st, random.randrange(n * n), []) if len(st) <= ruim else None
            if pad and sum(x is not None for x in b) + sum(b[i] is None for i in pad) <= ruim:
                for i, l in zip(pad, st):
                    b[i] = l
                erin.append(w)
            if len(erin) >= 5:
                break
        b = [l or random.choices(letters, gew)[0] for l in b]
        o = los_op(b, n, minimum)
        waarde = 40 * len(erin) + min(80, len(o))
        if beste is None or waarde > beste[0]:
            beste = waarde, b, o, erin
        if len(erin) >= min(3, len(namen)) and len(o) >= 70:
            break
    return beste[1:]


def samen(namen):
    if len(namen) > 3:
        return f'{namen[0]}, {namen[1]} en {len(namen) - 2} anderen'
    return ', '.join(namen[:-1]) + (' en ' if len(namen) > 1 else '') + namen[-1]


KLANK = {}


def valse_woorden(bord, n, aantal=4):
    """Verzonnen woorden die op het bord liggen en Nederlands klinken, voor de spion."""
    if not KLANK:
        for w in W[::9]:
            x = f'^^{w}$'
            for i in range(len(x) - 2):
                KLANK[x[i:i + 3]] = KLANK.get(x[i:i + 3], 0) + 1
    B, uit = buren(n), {}

    def ga(i, w, som, pad):
        for c in bord[i]:
            k = KLANK.get(('^^' + w)[-2:] + c, 0)
            if k < 12:
                return
            w, som = w + c, som + math.log(k)
        pad = pad | {i}
        if 4 <= len(w) <= 6:
            k = KLANK.get(w[-2:] + '$', 0)
            j = bisect_left(W, w)
            if k >= 25 and not (j < len(W) and W[j] == w) and not GROF.search(w):
                uit[w] = (som + math.log(k)) / (len(w) + 1) + .12 * len(w)
        if len(w) < 6:
            for j in B[i]:
                if j not in pad:
                    ga(j, w, som, pad)
    for i in range(n * n):
        ga(i, '', 0, frozenset())
    keus = []
    for w in sorted(uit, key=lambda w: -uit[w]):       # niet vier keer bijna hetzelfde woord
        if all(w[:3] != x[:3] and w not in x and x not in w for x in keus):
            keus.append(w)
        if len(keus) == 12:
            break
    return random.sample(keus, min(aantal, len(keus)))


GROF = re.compile('neuk|kut|lul|hoer|tiet|slet|geil|neger|porn|trut|snol|pedo|spast|kloot|klote|seks|dildo|nikker')
MAKKELIJK = set('''vis maan roos boer kat hond boom steen been neus oor arm hand mand land zand zee meer peer beer ster trein laan raam
                deur bal bel bed dak tak zon ton kom dag weg pan man tas das gras glas les mes nest rest tent lamp melk wolk nat rat
                tien zes een drie vier rood brood goed groen lief klein snel oma opa eten lopen spelen water regen tijd rijst ei eend
                geit koe kip appel ezel adem avond open oven egel mier rij blij vrij lijn wijn trui huis muis tuin'''.split())      # eerst deze woorden als hint in de oefenronde
GEEN_HINT = {'kut', 'lul', 'pik', 'pis', 'sex', 'hoer'}


class Fout(Exception):
    def __init__(self, tekst, **extra):                # extra: terug (stap vanzelf weer in) of weg (terug naar het beginscherm)
        super().__init__(tekst)
        self.extra = extra


# ---- Profielen, ranglijst en uitdagingen. Alles staat in scores.json naast dit bestand. ----
SCOREBESTAND = os.environ.get('LV_SCORES') or os.path.join(MAP, 'scores.json')
NIVEAUS = [(0, 'Kikkerdril'), (4, 'Dikkopje'), (10, 'Kikker'), (18, 'Waterhoen'), (27, 'IJsvogel'), (36, 'Vijverkoning')]
# Vijverpad: elke opdracht geeft stappen, en op vaste plaatsen ligt een beloning. De motor en de pagina gebruiken dezelfde lijst.
DATA = json.loads(r'''{"items": {"feesthoed": ["hoed", "Feesthoedje", "gewoon"], "zonnebril": ["bril", "Zonnebril", "gewoon"], "bubbels": ["spoor", "Bubbels", "gewoon"], "draai": ["dans", "Pirouette", "gewoon"], "strik": ["hoed", "Strik", "gewoon"], "kok": ["hoed", "Koksmuts", "gewoon"], "hartjes": ["spoor", "Hartjes", "gewoon"], "salto": ["dans", "Salto", "gewoon"], "piraat": ["hoed", "Piratenhoed", "gewoon"], "hartenbril": ["bril", "Hartenbril", "gewoon"], "wiebel": ["dans", "Wiebeldans", "gewoon"], "cowboy": ["hoed", "Cowboyhoed", "gewoon"], "sterren": ["spoor", "Sterren", "gewoon"], "duikbril": ["bril", "Duikbril", "gewoon"], "zweef": ["dans", "Zweven", "gewoon"], "muts": ["hoed", "Wollen muts", "gewoon"], "vuur": ["spoor", "Vuur", "gewoon"], "bolhoed": ["hoed", "Bolhoed", "gewoon"], "schuifel": ["dans", "Schuifeldans", "gewoon"], "koptelefoon": ["hoed", "Koptelefoon", "gewoon"], "krans": ["hoed", "Bloemenkrans", "groep"], "badeend": ["hoed", "Badeendje", "groep"], "discobril": ["bril", "Discobril", "groep"], "confetti": ["spoor", "Confetti", "groep"], "buiging": ["dans", "Diepe buiging", "groep"], "feestbeest": ["titel", "Feestbeest", "groep"], "aureool": ["hoed", "Aureool", "legende"], "vlammenkroon": ["hoed", "Vlammenkroon", "legende"], "regenboog": ["spoor", "Regenboog", "legende"], "bliksem": ["spoor", "Bliksem", "legende"], "raket": ["dans", "Raketstart", "legende"], "goud": ["tegel", "Gouden tegels", "legende"], "legende": ["titel", "Vijverlegende", "legende"], "rivaal": ["titel", "Riks rivaal", "baas"], "monocle": ["bril", "Monocle", "baas"], "veer": ["hoed", "Reigerveer", "baas"], "reigerpas": ["dans", "Reigerpas", "baas"], "rikkroon": ["hoed", "Kroon van Rik", "baas"], "meesterspion": ["titel", "Meesterspion", "opdracht"], "laatstereiger": ["titel", "Laatste reiger", "opdracht"], "rikverslager": ["titel", "Rikverslager", "opdracht"], "landheer": ["titel", "Landheer", "opdracht"], "scherpschutter": ["titel", "Scherpschutter", "opdracht"], "speurneus": ["titel", "Speurneus", "opdracht"], "sprinter": ["titel", "Sprinter", "opdracht"], "geheimzinnig": ["titel", "Geheimzinnig", "opdracht"], "vijvermeester": ["titel", "Vijvermeester", "opdracht"], "s1t": ["titel", "Nieuwjaarsduiker", "seizoen"], "s1s": ["spoor", "Vuurwerk", "seizoen"], "s1h": ["hoed", "Vuurwerkhoed", "seizoen"], "s2t": ["titel", "IJsdanser", "seizoen"], "s2s": ["spoor", "Sneeuwvlokken", "seizoen"], "s2h": ["hoed", "IJskroon", "seizoen"], "s3t": ["titel", "Lentekriebel", "seizoen"], "s3s": ["spoor", "Bloesem", "seizoen"], "s3h": ["hoed", "Bloesemtak", "seizoen"], "s4t": ["titel", "Plasstamper", "seizoen"], "s4s": ["spoor", "Regendruppels", "seizoen"], "s4h": ["hoed", "Paraplu", "seizoen"], "s5t": ["titel", "Bezige bij", "seizoen"], "s5s": ["spoor", "Honing", "seizoen"], "s5h": ["hoed", "Bijenkorf", "seizoen"], "s6t": ["titel", "Zonneklopper", "seizoen"], "s6s": ["spoor", "Zonnestralen", "seizoen"], "s6h": ["hoed", "Strohoed", "seizoen"], "s7t": ["titel", "Golfbreker", "seizoen"], "s7s": ["spoor", "Golven", "seizoen"], "s7h": ["hoed", "Kapiteinspet", "seizoen"], "s8t": ["titel", "Strandheld", "seizoen"], "s8s": ["spoor", "IJslolly", "seizoen"], "s8h": ["hoed", "IJshoorntje", "seizoen"], "s9t": ["titel", "Appelplukker", "seizoen"], "s9s": ["spoor", "Appelblaadjes", "seizoen"], "s9h": ["hoed", "Appel", "seizoen"], "s10t": ["titel", "Griezel", "seizoen"], "s10s": ["spoor", "Spookjes", "seizoen"], "s10h": ["hoed", "Pompoen", "seizoen"], "s11t": ["titel", "Mistloper", "seizoen"], "s11s": ["spoor", "Herfstwind", "seizoen"], "s11h": ["hoed", "Paddenstoel", "seizoen"], "s12t": ["titel", "Sneeuwreiger", "seizoen"], "s12s": ["spoor", "Lichtjes", "seizoen"], "s12h": ["hoed", "Kerstmuts", "seizoen"]}, "seizoenen": ["Nieuwjaar", "Vriesvijver", "Lentekriebels", "Aprilse grillen", "Bijenmaand", "Zomerzon", "Golven", "Vakantie", "Oogstfeest", "Griezelvijver", "Paddenstoelen", "Winterfeest"], "seizoen_doel": [[10, "t"], [25, "s"], [45, "h"]], "pad": [[2, "item"], [3, "karakter"], [5, "item"], [6, "wereld"], [8, "item"], [9, "karakter"], [11, "item"], [12, "wereld"], [14, "item"], [15, "karakter"], [17, "item"], [18, "wereld"], [20, "item"], [21, "karakter"], [23, "item"], [24, "wereld"], [26, "item"], [27, "karakter"], [29, "item"], [30, "wereld"], [32, "item"], [33, "karakter"], [35, "item"], [36, "wereld"], [39, "item"], [42, "karakter"], [46, "item"], [50, "karakter"], [54, "item"], [58, "karakter"], [62, "item"], [66, "karakter"], [70, "item"], [74, "karakter"], [78, "item"], [82, "karakter"], [84, "item"], [87, "item"], [90, "meester"]], "baas": [[15, 12], [30, 18], [45, 24], [60, 31], [80, 38]], "kist": {"w": [400, "Vind {} woorden"], "l": [20, "Vind {} woorden van 7 letters of meer"], "g": [10, "Win {} rondes"]}, "mijl": [["rik", 3, 1, "Haal niveau 3 tegen Rik", null], ["rik", 5, 3, "Haal niveau 5 tegen Rik", "rikverslager"], ["reiger", 1, 1, "Word de laatste reiger", null], ["reiger", 3, 2, "Word 3 keer de laatste reiger", "laatstereiger"], ["spion", 1, 1, "Ontsnap als spion", null], ["spion", 3, 3, "Ontsnap 3 keer als spion", "meesterspion"], ["speur", 3, 1, "Wijs 3 keer de juiste spion aan", null], ["gebied", 3, 2, "Win 3 keer de gebiedsstrijd", "landheer"], ["kans", 3, 2, "Heb 3 keer het langste woord bij Eén kans", "scherpschutter"], ["eigen", 10, 2, "Vind 10 verstopte woorden", "speurneus"], ["estafette", 3, 2, "Win 3 keer de estafette", "sprinter"]], "keus": [["lang", 8, "Vind {} woorden van 5 letters of meer"], ["woorden", 35, "Vind {} woorden"], ["punten", 50, "Verdien {} punten met woorden"], ["rondes", 4, "Speel {} rondes"], ["uniek", 12, "Vind {} woorden die niemand anders heeft"], ["winst", 2, "Win {} rondes tegen anderen"], ["kort", 20, "Vind {} woorden van 3 letters"], ["zeven", 3, "Vind {} woorden van 7 letters of meer"], ["vormen", 3, "Speel {} verschillende spelvormen"]], "geheim": [["spiegel", "Vind een woord van minstens 4 letters dat je ook achterstevoren kunt lezen"], ["tweeling", "Vind een woord van minstens 6 letters met dezelfde eerste en laatste letter"], ["klinkers", "Vind een woord met drie klinkers na elkaar"], ["medeklinkers", "Vind een woord met vier medeklinkers na elkaar"], ["nipt", "Vind een woord in de laatste 3 seconden"], ["dertien", "Eindig een ronde met precies 13 punten"], ["reeks", "Vind in een ronde 5 woorden met dezelfde beginletter"]]}''')
DATA['items'].update(dieptes.ITEMS)
ITEMS, PAD = DATA['items'], DATA['pad']
KLEUREN = 12                                         # tegelkleuren die iedereen vrij mag kiezen
MIJLPALEN = [('rondes', 1, 1, 'Speel je eerste ronde'), ('rondes', 5, 1, 'Speel 5 rondes'), ('rondes', 15, 2, 'Speel 15 rondes'), ('rondes', 40, 3, 'Speel 40 rondes'),
             ('woorden', 10, 1, 'Vind 10 woorden'), ('woorden', 75, 1, 'Vind 75 woorden'), ('woorden', 250, 2, 'Vind 250 woorden'), ('woorden', 750, 3, 'Vind 750 woorden'),
             ('langste', 5, 1, 'Vind een woord van 5 letters'), ('langste', 6, 1, 'Vind een woord van 6 letters'), ('langste', 7, 2, 'Vind een woord van 7 letters'), ('langste', 8, 3, 'Vind een woord van 8 letters'),
             ('uniek', 10, 1, 'Vind 10 unieke woorden'), ('uniek', 30, 2, 'Vind 30 unieke woorden'), ('uniek', 100, 3, 'Vind 100 unieke woorden'),
             ('winst', 1, 1, 'Win een ronde tegen anderen'), ('winst', 5, 2, 'Win 5 rondes'), ('winst', 15, 3, 'Win 15 rondes'),
             ('opdr', 3, 2, 'Haal 3 dag- of weekuitdagingen'), ('opdr', 10, 3, 'Haal 10 dag- of weekuitdagingen')]
MIJLPALEN = [(*m, None) for m in MIJLPALEN] + [tuple(m) for m in DATA['mijl']]
# Werelden. De voorwaarde geldt enkel nog voor profielen van voor het Vijverpad.
WERELDEN = {'vijver': ('Lelievijver', 'rondes', 0, 'Vanaf het begin beschikbaar'), 'strand': ('Schelpenstrand', 'rondes', 5, 'Speel 5 rondes'),
            'bos': ('Herfstbos', 'woorden', 75, 'Vind 75 woorden'), 'bakkerij': ('Koekjesbakkerij', 'uniek', 30, 'Vind 30 woorden die niemand anders heeft'),
            'ruimte': ('Sterrenruimte', 'langste', 7, 'Vind een woord van 7 letters of meer'), 'winter': ('IJsmeer', 'winst', 5, 'Win 5 rondes tegen anderen'),
            'schat': ('Schatkamer', 'opdr', 5, 'Haal 5 dag- of weekuitdagingen')}
LEEG = {'naam': '', 'dier': 'eend', 'kleur': 0, 'woorden': 0, 'punten': 0, 'tijd': 0, 'rondes': 0, 'winst': 0, 'reeks': 0,
        'topreeks': 0, 'verslagen': 0, 'tegen': 0, 'langste': '', 'schelpen': 0, 'dag': None, 'week': None, 'tel': None, 'thema': 'vijver',
        'open': None, 'mijl': [], 'beloond': 0, 'keuzes': 0, 'eigen': [], 'diep': 0, 'basis': 0, 'her': 0, 'sw': None, 'tv': None}      # sw: het level in Stille Waters, zie level.py. tv: dat in Tekenvijver, zie tekenlevels.py


def vul_aan(v):
    """Nieuw of ouder profiel met alle velden die het spel nu verwacht."""
    p = {**LEEG, 'mijl': [], 'eigen': [], 'items': [], 'geheim': [], 'stijl': {}, 'kist': {'w': 0, 'l': 0, 'g': 0, 'n': 0}, 'keus': {'r': 0, 'i': None, 'n': 0, 'v': []}, 'baas': 0, 'seizoen': None, 'geclaimd': None, 'dicht': [], 'kisten': 0, 't': 0,
         'dclaim': [], 'dtel': [], 'pop': {}, 'goud': [], 'mat': [], **v}
    if p['geclaimd'] is None:
        p['geclaimd'] = [3 * i for i in range(1, p['beloond'] + 1)]
    return p


def laad_scores():
    try:
        with open(SCOREBESTAND, encoding='utf-8') as f:
            return {c: vul_aan(v) for c, v in json.load(f).items()}
    except FileNotFoundError:
        return {}
    except (ValueError, AttributeError, TypeError):    # beschadigd: bewaar het oude bestand en begin opnieuw
        os.replace(SCOREBESTAND, SCOREBESTAND + '.kapot')
        return {}


PROFIELEN = laad_scores()
OPSLAG = None                                          # online database, zie opslag.py. Zonder database werkt alles met scores.json


def bewaar_scores(*codes):
    """codes: de profielen die veranderd zijn."""
    if OPSLAG:
        OPSLAG.bewaar(codes)
    try:
        with open(SCOREBESTAND + '.tmp', 'w', encoding='utf-8') as f:
            json.dump({c: v for c, v in PROFIELEN.items() if v['schelpen'] or v['rondes'] or v['dag'] or v['her'] or v['sw'] or v['tv']}, f, ensure_ascii=False)
        os.replace(SCOREBESTAND + '.tmp', SCOREBESTAND)
    except OSError as e:
        print('Scores bewaren lukte niet:', e, flush=True)


def nieuw_profiel():
    while True:
        code = ''.join(secrets.choice('BCDFGHJKLMNPQRSTVWXZ23456789') for _ in range(8))
        if code not in PROFIELEN:
            PROFIELEN[code] = vul_aan({'id': secrets.token_hex(4)})
            return code


def cijfers(v):
    """Vijverscore = vorm x ervaring + volume (de uitleg staat ook in het spel)."""
    m = v['tijd'] / 60
    wpm, ppm = (v['woorden'] / m, v['punten'] / m) if m else (0, 0)
    versl = v['verslagen'] / v['tegen'] if v['tegen'] else 0
    vorm = 40 * wpm + 25 * ppm + 100 * versl
    score = vorm * m / (m + 20) + 50 * math.log10(1 + v['woorden'])
    return {'id': v['id'], 'naam': v['naam'], 'dier': v['dier'], 'kleur': v['kleur'], 'niv': niveau(v), 'look': look(v), 'score': round(score), 'wpm': round(wpm, 2),
            'ppm': round(ppm, 2), 'versl': round(100 * versl), 'woorden': v['woorden'], 'tijd': round(v['tijd']), 'rondes': v['rondes'],
            'winst': v['winst'], 'topreeks': v['topreeks'], 'langste': v['langste']}


def teller(v):
    if v['tel'] is None:                               # oudere profielen beginnen met wat ze al behaalden
        v['tel'] = {'rondes': v['rondes'], 'woorden': v['woorden'], 'langste': len(v['langste']), 'winst': v['winst'], 'uniek': 0, 'opdr': 0}
    for k in ('rik', 'reiger', 'spion', 'speur', 'gebied', 'kans', 'eigen', 'estafette'):
        v['tel'].setdefault(k, 0)
    return v['tel']


def look(v, dier=None):
    """Wat anderen van je stijl zien: hoed, bril, winnaarsdans, titel, embleem en of het poppetje van goud is."""
    dier = dier or v['dier']
    return [*(v['stijl'].get(k) for k in ('hoed', 'bril', 'dans', 'titel')), dieptes.embleem(v), dier in v['goud'] and dier not in v['mat']]


def seizoen(v):
    d = time.localtime()
    if not v['seizoen'] or v['seizoen']['id'] != f'{d.tm_year}-{d.tm_mon}':
        v['seizoen'] = {'id': f'{d.tm_year}-{d.tm_mon}', 'm': d.tm_mon, 'n': 0}
    return v['seizoen']


def stappen(v, n):
    v['schelpen'] += n
    seizoen(v)['n'] += n


def krijg(v, item, bron):
    if not item or item in v['items']:
        return []
    v['items'].append(item)
    return [{'soort': 'item', 'id': item, 'bron': bron}]


TEMPO = {1: 1.8, 2: 1, 3: .4}                          # rustig, normaal, snel


def toontijden(lijst, spel):
    """Seconden per onthuld woord op normaal tempo. Lange woorden en bonussen krijgen meer tijd, veel woorden samen wat minder."""
    w = [0 if not x[0] else 4.5 if spel == 'kans' else 2.8 if len(x) > 2 else 2.4 if len(x[0]) > 6 else 1.7 if len(x[0]) > 4 else 1.3 for x in lijst]
    f = max(.6, min(1.3, 60 / max(1, sum(w)))) if spel != 'kans' else min(1, 50 / max(1, sum(w)))
    uit, n = [round(n * f, 2) or 4 for n in w], sum(1 for x in lijst if x[0])
    if spel != 'kans' and n > 45:                      # grote groep: de kleine woorden vliegen voorbij, de beste 40 krijgen tijd
        r = toontijden(lijst[n - 40:], spel)
        uit = [min(.2, 12 / (n - 40)) if len(x) < 3 else 2 for x in lijst[:n - 40]] + r
    return uit


def geef_kist(v, item, bron):
    """Een vrijgespeelde kist komt dicht in de galerij. De speler opent ze zelf."""
    if not item:
        return []
    v['kisten'] += 1
    v['dicht'].append([item, bron, v['kisten']])
    return [{'soort': 'kist', 'bron': bron, 'nr': v['kisten']}]


def open_kist(v, nr):
    k = next((k for k in v['dicht'] if k[2] == nr), None)
    if not k:
        raise Fout('Deze kist is al open.')
    v['dicht'].remove(k)
    krijg(v, k[0], k[1])
    return {'id': k[0], 'bron': k[1]}


def uit_pot(v, zeldzaam, volgorde=False):
    weg = {*v['items'], *(k[0] for k in v['dicht'])}      # wat al in een dichte kist zit, valt niet nog eens
    over = [i for i, x in ITEMS.items() if x[2] == zeldzaam and i not in weg]
    return (over[0] if volgorde else random.choice(over)) if over else None


def kistdoel(v):
    return {k: round(d * (1 + .25 * v['kist']['n'])) for k, (d, _) in DATA['kist'].items()}


def aanbod(v):
    """Drie opdrachten om uit te kiezen. Ze blijven gelijk tot er een gehaald is."""
    return random.Random(f"{v['id']}k{v['keus']['r']}").sample(range(len(DATA['keus'])), 3)


def geheimen(woorden, ronde, laat):
    begin = [w[0] for w in woorden]
    return [k for k, ok in (('spiegel', any(len(w) > 3 and w == w[::-1] for w in woorden)), ('tweeling', any(len(w) > 5 and w[0] == w[-1] for w in woorden)),
                            ('klinkers', any(re.search('[aeiou]{3}', w) for w in woorden)), ('medeklinkers', any(re.search('[bcdfghjklmnpqrstvwxz]{4}', w) for w in woorden)),
                            ('nipt', laat), ('dertien', ronde == 13), ('reeks', any(begin.count(c) > 4 for c in set(begin)))) if ok]


def na_ronde(v, w, uniek, won, spel, ronde, laat, samen):
    """Werkt gekozen opdracht, geheime opdrachten en persoonlijke kist bij. Enkel rondes met anderen vullen de kist."""
    uit, k, lang = [], v['keus'], sum(len(x) > 6 for x in w)
    if k['i'] is not None:
        wat, doel, tekst = DATA['keus'][k['i']]
        if wat == 'vormen':
            k['v'] = sorted({*k['v'], spel})
            k['n'] = len(k['v'])
        else:
            k['n'] += {'lang': sum(len(x) > 4 for x in w), 'woorden': len(w), 'punten': sum(map(punten, w)), 'rondes': 1, 'uniek': uniek, 'winst': int(won), 'kort': sum(len(x) == 3 for x in w), 'zeven': lang}[wat]
        if k['n'] >= doel:
            stappen(v, 3)
            uit.append({'soort': 'opdracht', 'tekst': 'Jouw keuze: ' + tekst.format(doel), 'stappen': 3})
            v['keus'] = {'r': k['r'] + 1, 'i': None, 'n': 0, 'v': []}
    for g in geheimen(w, ronde, laat):
        if g not in v['geheim']:
            v['geheim'].append(g)
            stappen(v, 1)
            uit.append({'soort': 'opdracht', 'tekst': 'Geheime opdracht: ' + dict(DATA['geheim'])[g], 'stappen': 1})
    if len(v['geheim']) == len(DATA['geheim']):
        uit += krijg(v, 'geheimzinnig', 'opdracht')
    if samen and uit_pot(v, 'legende'):
        q, doel = v['kist'], kistdoel(v)
        for x, n in (('w', len(w)), ('l', lang), ('g', int(won))):
            q[x] = min(doel[x], q[x] + n)
        if all(q[x] >= doel[x] for x in doel):
            uit += geef_kist(v, uit_pot(v, 'legende'), 'kist')
            v['kist'] = {'w': 0, 'l': 0, 'g': 0, 'n': q['n'] + 1}
    return uit


def zet_stijl(v, wat, x):
    """Iedere speler kiest zelf achtergrond, tegels, letters, spoor en kledij."""
    ok = x is None
    if wat == 'vorm':
        ok = ok or x in open_werelden(v)
    elif wat == 'kleur':
        ok = ok or type(x) is int and 0 <= x < KLEUREN or x == 'goud' and 'goud' in v['items']
    elif wat == 'letter':
        ok = type(x) is int and 0 <= x < 4
    elif wat in ('hoed', 'bril', 'dans', 'spoor', 'titel'):
        ok = ok or isinstance(x, str) and x in v['items'] and ITEMS[x][0] == wat
    else:
        ok = False
    if not ok:
        raise Fout('Dit heb je nog niet vrijgespeeld.')
    v['stijl'][wat] = x


def open_werelden(v):
    if v['open'] is None:
        v['open'] = [k for k, (_, wat, doel, _) in WERELDEN.items() if teller(v)[wat] >= doel]
    return v['open']


def vooruit(v):
    """Kent nieuwe mijlpalen en beloningen toe, en geeft terug wat er veranderde."""
    uit, werelden = [], open_werelden(v)
    for wat, doel, st, tekst, item in MIJLPALEN:
        if f'{wat}{doel}' not in v['mijl'] and teller(v)[wat] >= doel:
            v['mijl'].append(f'{wat}{doel}')
            stappen(v, st)
            uit.append({'soort': 'opdracht', 'tekst': tekst, 'stappen': st})
            uit += krijg(v, item, 'opdracht')
    for plaats, wat in PAD:
        if plaats in v['geclaimd'] or v['schelpen'] < plaats:
            continue
        v['geclaimd'].append(plaats)
        dicht = [k for k in WERELDEN if k not in werelden]
        if wat == 'item':
            uit += geef_kist(v, uit_pot(v, 'gewoon', True), 'pad')
        elif wat == 'meester':
            uit += krijg(v, 'vijvermeester', 'pad')
        elif wat == 'wereld' and dicht:
            werelden.append(dicht[0])
            uit.append({'soort': 'wereld', 'id': dicht[0]})
        elif sum(d in EXTRA for d in v['eigen']) + v['keuzes'] < len(EXTRA):
            v['keuzes'] += 1
    for wat, x in dieptes.beloningen(v):
        if wat == 'item':
            uit += geef_kist(v, x, 'diep')
        elif wat == 'wereld':
            werelden.append(x)
            uit.append({'soort': 'wereld', 'id': x})
        else:
            v['eigen'].append(x)
            uit.append({'soort': 'dier', 'id': x})
    z = seizoen(v)
    for doel, wat in DATA['seizoen_doel']:
        if z['n'] >= doel:
            uit += krijg(v, f"s{z['m']}{wat}", 'seizoen')
    return uit


def keuze(v):
    """Drie personages om uit te kiezen. Het aanbod blijft gelijk tot de speler kiest."""
    rest = [d for d in EXTRA if d not in v['eigen']]
    random.Random(f"{v['id']}{len(EXTRA) - len(rest)}").shuffle(rest)
    return rest[:3] if v['keuzes'] > 0 else []


def profielbeeld(v, heb):
    n = niveau(v)
    b = {'id': v['id'], 'stap': dieptes.stap(v), 'alles': v['schelpen'], 'diep': v['diep'], 'duik': dieptes.mag_duiken(v), 'dtel': v['dtel'], 'pop': v['pop'], 'goud': v['goud'], 'mat': v['mat'], 'niv': n, 'titel': NIVEAUS[n][1], 'thema': v['thema'], 'open': open_werelden(v), 'eigen': v['eigen'], 'keuze': keuze(v),
         'pad': PAD, 'opdr': [opdracht(v, 'dag'), opdracht(v, 'week')],
         'mijl': [[tekst, min(teller(v)[wat], doel), doel, st, f'{wat}{doel}' in v['mijl']] for wat, doel, st, tekst, _ in MIJLPALEN]}
    z, k = seizoen(v), v['keus']
    b.update(items=v['items'], dicht=[[nr, bron] for _, bron, nr in v['dicht']], stijl=v['stijl'], seizoen=[z['m'], z['n']], geheim=[[t if g in v['geheim'] else None] for g, t in DATA['geheim']],
             kist=[v['kist'], kistdoel(v)] if uit_pot(v, 'legende') else None, keus=[aanbod(v), k['i'], k['n']], baas=v['baas'])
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


# Reservekopieen: elk toestel bewaart ook de profielen van medespelers, versleuteld zodat niemand de codes kan lezen.
# Na een herstart brengt het eerste toestel zo de scores van de hele groep terug.
GEWIST = set()


def maak_pak(code):
    b = json.dumps([code, None if code in GEWIST else PROFIELEN[code]], ensure_ascii=False, separators=(',', ':')).encode()
    n = secrets.token_bytes(12)
    b = n + bytes(x ^ y for x, y in zip(b, hashlib.shake_256(SLEUTEL + b'pak' + n).digest(len(b))))
    return handtekening(b) + base64.b64encode(b).decode()


def lees_pak(pak):
    if not isinstance(pak, str) or not 60 < len(pak) < 14000 or not pak.isascii():
        return
    try:
        b = base64.b64decode(pak[32:], validate=True)
    except ValueError:
        return
    if not hmac.compare_digest(handtekening(b), pak[:32]):
        return
    code, v = json.loads(bytes(x ^ y for x, y in zip(b[12:], hashlib.shake_256(SLEUTEL + b'pak' + b[:12]).digest(len(b) - 12))))
    if v is None:
        if not s_alle(code):
            wis_profiel(code)
        GEWIST.add(code)
    else:
        neem_over(code, v)


def wis_profiel(code):
    """Weg uit het geheugen en uit de database."""
    if OPSLAG and code not in GEWIST:
        OPSLAG.wis(code)
        tekenvijver.wis(code)
    GEWIST.add(code)
    PROFIELEN.pop(code, None)


def vergeet(code):                                     # stond in de database als gewist
    if not s_alle(code):
        PROFIELEN.pop(code, None)
        GEWIST.add(code)


BLIJFT = ('id', 'naam', 'kleur', 'woorden', 'punten', 'tijd', 'rondes', 'winst', 'reeks', 'topreeks', 'verslagen', 'tegen', 'langste', 'sw', 'tv')


def begin_opnieuw(v):
    """Alles wat je verzamelt begint weer van nul. Je naam, scores en geschiedenis blijven."""
    nieuw = vul_aan({**{k: v[k] for k in BLIJFT}, 'dier': v['dier'] if v['dier'] in DIEREN else 'eend', 'her': v['her'] + 1, 't': time.time(),
                     'tel': dict.fromkeys(('rondes', 'woorden', 'langste', 'winst', 'uniek', 'opdr'), 0)})
    v.clear()                                          # zelfde object houden: lopende spelers verwijzen ernaar
    v.update(nieuw)


def versheid(v):
    """Welke van twee kopieen de laatste is. Een kopie van voor een nieuw begin verliest altijd."""
    return v.get('her', 0), v.get('t', 0), (v.get('tel') or {}).get('rondes', 0)


def neem_over(code, v):
    oud = PROFIELEN.get(code)
    if code in GEWIST or OPSLAG and OPSLAG.is_gewist(code):
        return
    tv = tekenlevels.beste(v.get('tv'), oud and oud['tv'])
    if oud is None or versheid(v) > versheid(oud):
        if oud is None:
            PROFIELEN[code] = vul_aan(v)
        else:                                          # zelfde object houden: lopende spelers verwijzen ernaar
            sw = level.beste(oud['sw'], v.get('sw'))
            oud.clear()
            oud.update(vul_aan({**v, 'sw': sw, 'tv': tv}))
            if tv != v.get('tv'):                      # samengevoegd: nieuwer dan elk van de twee, zodat het ook bewaard wordt
                oud['t'] = time.time()
        if OPSLAG:                                     # kwam het van een toestel, dan staat het voortaan ook in de database
            OPSLAG.bewaar([code])
    elif tv and tv['xp'] > (oud['tv'] or {'xp': 0})['xp']:      # een oudere kopie met meer xp voor Tekenvijver: enkel die xp telt
        oud['tv'], oud['t'] = tekenlevels.beste(oud['tv'], tv), time.time()
        if OPSLAG:
            OPSLAG.bewaar([code])


def lees_kaart(kaart):
    if not isinstance(kaart, str) or not 32 < len(kaart) < 12000 or not kaart.isascii():
        return
    b = kaart[32:].encode()
    if not hmac.compare_digest(handtekening(b), kaart[:32]):
        return
    code, v = json.loads(base64.b64decode(b))
    neem_over(code, v)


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
            stappen(v, o['loon'])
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
        self.toestel, self.beheer = '', False          # beheer: dit grote scherm mag spelers van boord zetten
        self.klaar = False                             # klaar voor de volgende ronde
        self.emo = 0                                   # wanneer deze speler laatst een emoji gooide
        self.laat, self.duel = False, None             # vond een woord op de valreep, en lopend duel met Rik


def hintlijst(oplos):
    """Woorden om te tonen in een oefenronde: eerst makkelijke, dan van kort naar lang."""
    return sorted((w for w in oplos if w not in GEEN_HINT), key=lambda w: (w not in MAKKELIJK, len(w), random.random()))[:80]


class Sessie:
    def __init__(self, code):
        self.code, self.spelers, self.host, self.inst = code, {}, None, dict(STANDAARD)
        self.fase, self.ronde, self.uitslag, self.teller = 'lobby', 0, None, 0
        self.onthul, self.per = 0, 0                   # begin van de onthulling, en seconden per woord
        self.bord, self.oplos, self.goud, self.start, self.eind = [], set(), -1, 0, 0
        self.gemaakt = time.time()
        self.vondsten, self.vnr = [], 0                # laatste vondsten [nummer, dier, lengte], voor het geluid op het scherm
        self.gkist = {'n': 0, 'doel': 150, 'keer': 0}   # groepskist: vult zich met alle woorden van de avond
        self.stem, self.sinds_stem = None, 0           # lopende stemming, en rondes sinds de vorige
        self.eigen_lijst, self.rik_niveau = [], 1
        self.voor_oefen, self.bewaard, self.oefenuit = 'klassiek', None, None      # een oefenronde laat het spel zoals het was
        self.m = {}                                    # gegevens van de spelvorm tijdens een ronde
        self.naam, self.hersteld, self.host_terug = bootnaam(code), False, False
        self.ban, self.op_slot, self.bekend, self.weg = [], False, set(), {}      # [nr, naam, profiel, toestel], en waarom iemand weg is
        self.emo, self.enr, self.achter = [], 0, {}    # gegooide emoji's, en grootste achterstand per speler in dit spel
        self.afgebroken = False                        # de host stopt een lopende ronde om weg te varen
        self.historie, self.wie = [], {}               # score per ronde over de hele sessie, ook na een nieuw spel
        self.sleutel, self.over, self.toegang = None, None, {}      # voor een spel op een andere server, zie overstap.py
        self.avond = avond.Avond()                     # punten van deze avond over alle spellen, zie avond.py
        self.naar, self.teken = None, None             # pagina van een ander spel waar de boot nu ligt, en de stand van Tekenvijver

    def actief(self, p):
        return time.time() - p.gezien < WEG_NA

    def speelt(self, p):
        return not p.kijker and (p.id != self.host or self.inst['mee'])

    def deur(self, prof, toestel):
        """Wie van boord gezet is, blijft eraf. Op slot kunnen enkel bekende spelers terug."""
        if any(prof == b[2] or toestel and toestel == b[3] for b in self.ban):
            raise Fout('De host zette je van boord. Vraag of je weer aan boord mag.', weg=True)
        if self.op_slot and prof not in self.bekend and toestel not in self.bekend:
            raise Fout('Deze boot is op slot. Vraag de host om ze te openen.', weg=True)

    def van_boord(self, wie):
        p = self.spelers.pop(wie, None)
        if p:
            self.ban.append([secrets.token_hex(3), p.naam, p.prof, p.toestel])
            self.weg[p.id] = 'De host zette je van boord.'
            self.tik()

    def erbij(self, naam, dier, prof=None, kijker=False):
        oud = next((q for q in self.spelers.values() if q.prof == prof), None) if prof in PROFIELEN else None
        if oud and not kijker:                         # zelfde account komt terug of wisselt van toestel: score blijft behouden
            oud.token, oud.gezien = secrets.token_urlsafe(16), time.time()
            if naam:
                oud.naam = self.vrije_naam(naam, oud)
            if dier in DIEREN + PROFIELEN[prof]['eigen']:
                oud.dier = dier
            return oud
        if len(self.spelers) >= MAX_SPELERS:
            raise Fout('Deze boot zit vol.')
        p = Speler(self.vrije_naam(naam), dier if dier in DIEREN else random.choice(DIEREN), self.teller % 12)
        self.teller += 1
        self.spelers[p.id] = p
        p.kijker = kijker
        if not kijker:                                 # de eerste die meedoet, op gsm of pc, is de host
            self.host = self.host or p.id
        p.prof = prof if prof in PROFIELEN and not oud else nieuw_profiel()
        v = PROFIELEN[p.prof]
        if dier in v['eigen']:
            p.dier = dier
        if 'kleur' not in v['stijl']:                  # iedereen begint met een eigen tegelkleur
            bezet = {PROFIELEN[q.prof]['stijl'].get('kleur') for q in self.spelers.values() if q is not p}
            v['t'] = time.time()
            v['stijl']['kleur'] = random.choice([k for k in range(KLEUREN) if k not in bezet] or list(range(KLEUREN)))
        self.in_team(p)
        return p

    def vrije_naam(self, naam, zelf=None):
        naam = ''.join(c for c in str(naam or '') if c.isprintable()).strip()[:16] or 'Speler'
        bezet, uit, n = {p.naam.lower() for p in self.spelers.values() if p is not zelf}, naam, 2
        while uit.lower() in bezet:
            uit, n = f'{naam} {n}', n + 1
        return uit

    def teams(self):
        """Hoeveel teams er nu zijn. Sommige spelvormen kiezen dat zelf."""
        spel, t = self.inst['spel'], self.inst['teams']
        return 2 if spel == 'gebied' else t or 2 if spel == 'estafette' else 0 if spel in ('reiger', 'rik', 'spion', 'vlotten', 'veiling', 'oefen') else t

    def verdeel(self):
        """Zet iedereen in een team als de teams niet kloppen of te ongelijk zijn."""
        t, mee = self.teams(), [p for p in self.spelers.values() if self.speelt(p) and self.actief(p)]
        tel = [sum(p.team == k for p in mee) for k in range(t)]
        if t and (any(not 0 <= p.team < t for p in mee) or max(tel) - min(tel) > (1 if self.inst['spel'] in ('gebied', 'estafette') else len(mee))):
            for p in self.spelers.values():
                p.team = -1
            for p in self.spelers.values():
                self.in_team(p)

    def in_team(self, p):
        t = self.teams()
        if t:
            tel = [sum(q.team == k and q is not p and self.speelt(q) for q in self.spelers.values()) for k in range(t)]
            p.team = tel.index(min(tel))

    def tik(self):
        nu = time.time()
        if self.fase == 'veiling':
            self.tik_veiling(nu)
        if self.fase == 'spel':
            self.tik_spel(nu)
        if self.fase == 'spel' and nu >= self.eind:
            self.klaar()
        if self.fase in ('spel', 'wijs') and self.inst['spel'] == 'spion' and self.m['spion'] not in self.spelers:
            self.m['duur'] = self.m.get('duur') or min(nu, self.eind)      # zonder spion valt er niets te raden
            self.rond_af()
        if self.fase == 'wijs' and (nu >= self.eind or all(p.id in self.m['stem'] for p in self.m['mee'] if self.actief(p))):
            self.rond_af()
        if self.stem and not self.stem['klaar'] and not self.onthult():
            st = self.stem
            st['eind'] = st['eind'] or nu + STEM_TIJD
            kan = [p for p in self.spelers.values() if self.speelt(p) and self.actief(p)]
            if kan and all(p.id in st['stemmen'] for p in kan):
                st['eind'] = min(st['eind'], nu + 2)
            if nu >= st['eind']:
                self.sluit_stemming()
        h = self.spelers.get(self.host)
        if h is None or nu - h.gezien > HOST_WEG:      # host verdwenen: de volgende in de rij neemt over
            nieuw = next((p for p in self.spelers.values() if self.actief(p) and not p.kijker), None)
            if nieuw:
                self.host, self.inst['mee'] = nieuw.id, True

    def kan_spelen(self, spel):
        return sum(self.speelt(p) and self.actief(p) for p in self.spelers.values()) >= MODI[spel]

    def open_stemming(self):
        kan = [k for k in MODI if k not in ('klassiek', 'oefen') and self.kan_spelen(k)]      # Klassiek staat er altijd bij
        self.stem = {'keuze': ['klassiek'] + random.sample(kan, min(3, len(kan))), 'stemmen': {}, 'eind': 0, 'klaar': False, 'door': ''}

    def kies_spel(self, spel, door):
        if spel == 'oefen':                            # oefenen is geen echte ronde: de stemming en de teams blijven
            if self.inst['spel'] != 'oefen':
                self.voor_oefen, self.inst['spel'] = self.inst['spel'], spel
            return
        self.inst['spel'] = spel
        if self.stem:
            self.stem.update(klaar=True, door=door)
        self.verdeel()

    def sluit_stemming(self):
        tel = [list(self.stem['stemmen'].values()).count(k) for k in self.stem['keuze']]
        self.kies_spel(random.choice([k for k, n in zip(self.stem['keuze'], tel) if n == max(tel)]), 'stem')

    def begin(self):
        if not any(self.speelt(p) for p in self.spelers.values()):
            raise Fout('Er is nog geen speler. Laat iemand de QR-code scannen of speel zelf mee.')
        self.oefenuit = None
        if self.inst['spel'] == 'oefen':
            return self.begin_oefen()
        if self.stem and not self.stem['klaar']:
            self.sluit_stemming()
        spel, n = self.inst['spel'], self.inst['bord']
        if not self.kan_spelen(spel):
            raise Fout(f'Deze spelvorm heeft minstens {MODI[spel]} spelers nodig. Kies een andere.')
        if self.fase == 'einde':
            niveau_nu = self.rik_niveau
            self.opnieuw()
            self.rik_niveau = niveau_nu
        self.verdeel()
        mee = [p for p in self.spelers.values() if self.speelt(p) and self.actief(p)]
        self.m, duur = {'gedaan': set()}, self.inst['tijd']
        if spel == 'eigen':
            namen = self.eigen_lijst or [w for w in dict.fromkeys(schoon(p.naam) for p in mee) if len(w) > 2] or ['vijver']
            self.bord, self.oplos, erin = maak_eigen_bord(n, self.inst['min'], namen)
            self.m['namen'] = set(erin)
        else:
            self.bord, self.oplos = maak_bord(n, self.inst['min'])
        self.goud = random.randrange(n * n) if self.inst['goud'] and spel not in ('gebied', 'kans', 'veiling') else -1
        for p in self.spelers.values():
            p.woorden, p.ronde, p.nieuw, p.laatst, p.hint, p.laat, p.klaar = {}, 0, [], 0, '', False, False
        if spel == 'kans':
            duur = 60
        elif spel == 'reiger':
            self.m.update(per=math.ceil((len(mee) - 1) / 6), leeft=[p.id for p in mee], uit=[], gok={}, stap=1)
            duur = REIGER_STAP * math.ceil((len(mee) - 1) / self.m['per'])
        elif spel == 'rik':
            alles = sum(map(punten, self.oplos))
            self.m['doel'] = max(5, round(min(alles * .7, duur / 60 * 6 * len(mee) ** .7 * (.7 + .3 * self.rik_niveau))))
            self.m['punten'] = 0
        elif spel == 'gebied':
            self.m['bezit'] = [-1] * (n * n)
        elif spel == 'estafette':
            self.m['ploeg'] = [random.sample(x, len(x)) for x in ([p.id for p in mee if p.team == t] for t in range(self.teams()))]
        elif spel == 'spion':
            self.m.update(spion=random.choice(mee).id, vals=valse_woorden(self.bord, n), stem={}, mee=mee)
            echt = [w for w in self.oplos if 4 <= len(w) <= 6] or list(self.oplos)
            self.m['tips'] = {p.id: self.m['vals'] if p.id == self.m['spion'] else random.sample(echt, min(4, len(echt))) for p in mee}
        elif spel == 'vlotten':
            self.m['vlot'] = self.maak_vlotten(mee)
        elif spel == 'ketting':
            self.m['begin'], self.m['ketting'] = {}, {}
            for w in self.oplos:
                self.m['begin'].setdefault(tegels(w)[0], set()).add(w)
        self.ronde += 1
        self.sinds_stem += 1
        self.fase, self.uitslag, self.stem = 'spel', None, None
        self.start = time.time() + (AFTEL if spel == 'klassiek' else 8)
        self.eind = self.start + duur
        if spel == 'veiling':                          # eerst samen de tijd kiezen, dan kijken en bieden
            self.m.update(stap='tijd', tijd={}, duur_=60, hoog=None, wie=None, bod=0, gok={}, mee=[p.id for p in mee])
            self.fase, self.start, self.eind = 'veiling', 0, time.time() + V_TIJD + 3

    # ---- Oefenronde: niets telt mee, en daarna staat alles weer zoals ervoor ----
    OEFENVELDEN = ('woorden', 'ronde', 'nieuw', 'laatst', 'hint', 'laat', 'klaar', 'mis')

    def begin_oefen(self):
        self.bewaard = ({k: getattr(self, k) for k in ('fase', 'uitslag', 'stem', 'm', 'bord', 'oplos', 'goud')},
                        {p.id: {k: getattr(p, k) for k in self.OEFENVELDEN} for p in self.spelers.values()})
        for p in self.spelers.values():
            p.woorden, p.ronde, p.nieuw, p.laatst, p.hint, p.laat, p.klaar = {}, 0, [], 0, '', False, False
        self.bord, self.oplos = maak_bord(self.inst['bord'], self.inst['min'])
        self.m, self.goud = {'gedaan': set(), 'hints': hintlijst(self.oplos)}, -1
        self.fase, self.uitslag, self.stem = 'spel', None, None
        self.start = time.time() + 8
        self.eind = self.start + OEFENTIJD

    def rond_oefen_af(self):
        mee = [p for p in self.spelers.values() if self.speelt(p)]
        self.oefenuit = {'nr': secrets.token_hex(4), 'tot': time.time() + 60, 'samen': len({w for p in mee for w in p.woorden}), 'aantal': len(self.oplos),
                         'wie': {p.id: [len(p.woorden), p.ronde, [w for w in self.m['hints'] if w not in p.woorden][:6]] for p in mee}}
        spel, spelers = self.bewaard
        for k, v in spel.items():
            setattr(self, k, v)
        for p in self.spelers.values():
            for k, v in spelers.get(p.id, {'woorden': {}, 'ronde': 0, 'nieuw': [], 'laatst': 0, 'hint': '', 'laat': False, 'klaar': False, 'mis': 0}).items():
                setattr(p, k, v)
        if self.stem and not self.stem['klaar']:       # de stemming krijgt opnieuw haar volle tijd
            self.stem['eind'] = 0
        self.bewaard, self.inst['spel'] = None, self.voor_oefen
        self.verdeel()

    def beeld_oefen(self, p):
        o = self.oefenuit
        if o and time.time() < o['tot']:
            return {'nr': o['nr'], 'samen': o['samen'], 'aantal': o['aantal'], 'mijn': o['wie'].get(p.id)}

    @staticmethod
    def maak_vlotten(mee):
        """Duo's: wie voorop staat, vaart met wie achteraan staat. Bij een oneven aantal vaart er een vlot met drie."""
        rij = [p.id for p in sorted(mee, key=lambda p: (-p.totaal, random.random()))]
        n = len(rij)
        uit = [[rij[i], rij[n - 1 - i]] for i in range(n // 2)]
        if n % 2 and uit:
            uit[-1].append(rij[n // 2])
        return uit

    def vlot(self, p):
        return next((v for v in self.m.get('vlot', []) if p.id in v), [p.id])

    def nu_punten(self, q):
        """Punten van deze ronde zoals iedereen ze mag zien: op een vlot tellen ze samen."""
        if self.fase == 'spel' and self.inst['spel'] == 'vlotten':
            return sum(self.spelers[i].ronde for i in self.vlot(q) if i in self.spelers)
        return q.ronde

    def tik_veiling(self, nu):
        m = self.m
        kan = [i for i in m['mee'] if i in self.spelers and self.actief(self.spelers[i])]
        if m['stap'] == 'tijd':
            if kan and all(i in m['tijd'] for i in kan):
                self.eind = min(self.eind, nu + 1.5)
            if nu >= self.eind:
                k = list(m['tijd'].values()) or [60]
                m['duur_'] = random.choice([x for x in V_KEUZE if k.count(x) == max(map(k.count, k))])
                m['stap'], self.eind = 'kijk', nu + V_KIJK
        elif m['stap'] == 'kijk' and nu >= self.eind:
            m['stap'], self.eind = 'bied', nu + V_BIED
        elif m['stap'] == 'bied' and nu >= self.eind:
            hoog = m['hoog'] if m['hoog'] and m['hoog'][0] in self.spelers else None
            if not hoog and not kan:
                return self.klaar()
            if not hoog:                               # niemand bood: Rik duidt de laatste in de stand aan
                m['rik'] = True
                hoog = [min(kan, key=lambda i: (self.spelers[i].totaal, random.random())), min(3, len(self.oplos))]
            m['stap'], (m['wie'], m['bod']) = 'speel', hoog
            self.fase, self.start = 'spel', nu + 5
            self.eind = self.start + m['duur_']

    def bied(self, p, n):
        m, nu = self.m, time.time()
        if self.fase != 'veiling' or m['stap'] != 'bied' or nu >= self.eind or p.id not in m['mee']:
            raise Fout('Bieden kan nu niet.')
        hoog = m['hoog'] or [None, 0]
        if type(n) is not int or n < 1:
            raise Fout('Kies een aantal woorden.')
        if n <= hoog[1]:
            raise Fout(f'Er is al {hoog[1]} geboden. Ga hoger.')
        if n > len(self.oplos):
            raise Fout('Zoveel woorden zitten er niet in.')
        if hoog[0] == p.id:
            raise Fout('Jij hebt al het hoogste bod.')
        m['hoog'], self.eind = [p.id, n], max(self.eind, nu + 6)      # altijd nog even tijd om te overbieden

    # ---- Spelvormen tijdens een ronde ----
    def tik_spel(self, nu):
        m, spel = self.m, self.inst['spel']
        if spel == 'reiger':
            m['leeft'] = [i for i in m['leeft'] if i in self.spelers]
            while len(m['leeft']) > 1 and nu >= self.start + REIGER_STAP * m['stap']:
                # eerst de minste punten, dan de minste woorden, dan wie zijn score het laatst haalde
                rij = sorted(m['leeft'], key=lambda i: (self.spelers[i].ronde, len(self.spelers[i].woorden), -self.spelers[i].laatst, random.random()))
                weg = rij[:min(m['per'], len(rij) - 1)]
                m['uit'] += weg
                m['leeft'] = [i for i in m['leeft'] if i not in weg]
                m['stap'] += 1
            if len(m['leeft']) < 2 <= m['stap'] or not m['leeft']:
                self.eind = min(self.eind, nu)
        elif spel == 'veiling' and self.m['wie'] not in self.spelers:
            self.eind = min(self.eind, nu)
        elif spel == 'kans' and nu > self.start:
            kan = [p for p in self.spelers.values() if self.speelt(p) and self.actief(p)]
            if kan and all(p.woorden for p in kan):
                self.eind = min(self.eind, nu)

    def ketting_letter(self, p):
        """Waarmee het volgende woord moet beginnen. Leeg als alles mag, ook als er geen woord met die letter meer over is."""
        k = self.m['ketting'].get(p.id)
        return k['na'] if k and k['na'] and self.m['begin'].get(k['na'], set()) - set(p.woorden) else ''

    def aan_beurt(self, nu):
        uit = []
        for ploeg in self.m['ploeg']:
            k = max(0, int((nu - self.start) // BEURT))
            rij = [ploeg[(k + j) % len(ploeg)] for j in range(len(ploeg))]             # wie weg is, wordt overgeslagen
            uit.append(next((i for i in rij if i in self.spelers and self.actief(self.spelers[i])), rij[0] if rij else ''))
        return uit

    def mag(self, p, nu):
        """Waarom een speler nu geen woord mag indienen, of niets als het wel mag."""
        spel = self.inst['spel']
        if spel == 'reiger' and p.id not in self.m['leeft']:
            return 'Je ligt eruit' if p.id in self.m['uit'] else 'Je doet volgende ronde mee'
        if spel == 'kans' and p.woorden:
            return 'Je kans is al gebruikt'
        if spel == 'estafette' and p.id not in self.aan_beurt(nu) + self.aan_beurt(nu - .8):
            return 'Je bent niet aan de beurt'
        if spel == 'vlotten' and not any(p.id in v for v in self.m['vlot']):
            return 'Je doet volgende ronde mee'
        if spel == 'veiling' and p.id != self.m['wie']:
            return 'Enkel de hoogste bieder speelt'
        return ''

    def woord(self, p, pad):
        nu, n = time.time(), self.inst['bord']
        if self.fase != 'spel' or not self.start <= nu < self.eind or not self.speelt(p):
            return {'ok': False, 'waarom': 'De ronde is niet bezig'}
        B = buren(n)
        if (not isinstance(pad, list) or not 0 < len(pad) <= n * n or any(type(i) is not int or not 0 <= i < n * n for i in pad)
                or len(set(pad)) != len(pad) or any(b not in B[a] for a, b in zip(pad, pad[1:]))):
            return {'ok': False, 'waarom': 'Ongeldige selectie'}
        w, spel, m = ''.join(self.bord[i] for i in pad), self.inst['spel'], self.m
        nee = self.mag(p, nu)
        if nee:
            return {'ok': False, 'waarom': nee}
        eigen, vals = w in m.get('namen', ()), spel == 'spion' and p.id == m['spion'] and w in m['vals']
        if len(w) < self.inst['min'] and not eigen:
            return {'ok': False, 'waarom': f"Minstens {self.inst['min']} letters"}
        goud = self.goud in pad
        pt = 10 if eigen else (punten_om(w, self.inst['min']) if spel == 'omgekeerd' else punten(w)) * (2 if goud or vals else 1)
        if w in p.woorden:
            if pt > p.woorden[w] and spel != 'ketting':                      # zelfde woord, nu via de gouden lelie
                p.ronde += pt - p.woorden[w]
                p.woorden[w] = pt
                return {'ok': True, 'woord': w, 'punten': pt, 'goud': True, 'beter': True}
            return {'ok': False, 'al': True, 'waarom': f'{w} had je al'}
        if w not in self.oplos and not eigen and not vals:
            p.mis += 1
            return {'ok': False, 'waarom': f'{w} staat niet in de lijst'}
        if spel in ('gebied', 'estafette'):             # een woord telt een keer per team
            if (p.team, w) in m['gedaan']:
                return {'ok': False, 'al': True, 'waarom': 'Je team had dit al'}
            m['gedaan'].add((p.team, w))
        if spel == 'vlotten' and any(w in self.spelers[i].woorden for i in self.vlot(p) if i in self.spelers):
            return {'ok': False, 'al': True, 'waarom': 'Je vlot had dit al'}
        if spel == 'ketting':
            na, delen = self.ketting_letter(p), tegels(w)
            if na and delen[0] != na:
                return {'ok': False, 'waarom': f'Begin met een {na.upper()}'}
            k = m['ketting'].setdefault(p.id, {'n': 0, 'na': '', 'nu': [], 'beste': []})
            pt += min(k['n'], 5)
            k['n'], k['na'], k['nu'] = k['n'] + 1, delen[-1], [*k['nu'], w]
            if len(k['nu']) > len(k['beste']):
                k['beste'] = k['nu']
        if spel == 'gebied':
            for i in pad:
                m['bezit'][i] = p.team
        if spel == 'rik' and w not in m['gedaan']:
            m['gedaan'].add(w)
            m['punten'] += pt
            if m['punten'] >= m['doel']:
                self.eind = min(self.eind, nu)
        p.woorden[w] = pt
        p.ronde += pt
        p.laatst, p.hint = nu, ''
        if spel == 'veiling' and len(p.woorden) >= m['bod']:
            self.eind = min(self.eind, nu)             # bod gehaald
        p.laat = p.laat or self.eind - nu <= 3 and w in self.oplos
        self.vnr += 1
        self.vondsten = [*self.vondsten[-19:], [self.vnr, p.dier, len(w)]]
        return {'ok': True, 'woord': w, 'punten': pt, 'goud': goud, 'eigen': eigen}

    def telt_mee(self):
        return self.inst['spel'] == 'klassiek' and self.inst['bord'] == 4 and self.inst['min'] == 3

    def naar_ranglijst(self, mee, tot):
        echt = {p.id: [w for w in p.woorden if w in self.oplos] for p in mee}      # geen namen of valse woorden
        actief = [p for p in mee if echt[p.id] and tot - max(self.start, p.sinds) >= (30 if self.inst['spel'] == 'klassiek' else 2)]
        for p in mee:                                  # telt de ronde niet mee, dan is er ook niets bijgekomen
            p.voor, p.nieuw = PROFIELEN[p.prof]['schelpen'], []
        prest, spel = self.m.get('prest', {}), self.inst['spel']
        self.gkist['doel'] = max(self.gkist['doel'], round(max(150, 60 * len(actief)) * (1 + .5 * self.gkist['keer'])))
        self.gkist['n'] += sum(len(echt[p.id]) for p in actief)
        vol = self.gkist['n'] >= self.gkist['doel'] and len(actief) > 1
        top = max((p.ronde for p in actief), default=0)
        tel = {}
        for p in actief:
            for w in echt[p.id]:
                tel[w] = tel.get(w, 0) + 1
        for p in actief:
            v = PROFIELEN[p.prof]
            t, p.voor, v['t'] = teller(v), v['schelpen'], time.time()
            p.nieuw = werk_opdrachten_bij(v, echt[p.id])
            t['rondes'] += 1
            t['woorden'] += len(echt[p.id])
            t['langste'] = max(t['langste'], max(map(len, echt[p.id])))
            p.won = won = len(actief) > 1 and top > 0 and (p.ronde == top or spel in ('gebied', 'estafette') and spel in prest.get(p.id, {}))
            uniek = sum(tel[w] == 1 for w in echt[p.id]) if len(actief) > 1 else 0
            t['winst'] += won
            t['uniek'] += uniek
            for k, n in prest.get(p.id, {}).items():
                t[k] = max(t[k], n) if k == 'rik' else t[k] + n
            p.nieuw += na_ronde(v, echt[p.id], uniek, won, spel, p.ronde, p.laat, len(actief) > 1)
            klaar, goud = dieptes.tel_ronde(v, p.dier, echt[p.id], uniek, won, spel, sum(map(punten, echt[p.id])))
            for wat, doel, st in klaar:
                stappen(v, st)
                p.nieuw.append({'soort': 'opdracht', 'tekst': dieptes.tekst(wat, doel, SPELNAAM), 'stappen': st})
            if goud:
                stappen(v, 3)
                p.nieuw.append({'soort': 'goud', 'id': p.dier})
            if vol:
                x = geef_kist(v, uit_pot(v, 'groep'), 'groep')
                if not x:
                    stappen(v, 2)
                p.nieuw += x or [{'soort': 'opdracht', 'tekst': 'De groepskist is vol', 'stappen': 2}]
            p.nieuw += vooruit(v)
        if vol:
            self.gkist = {'n': 0, 'doel': 0, 'keer': self.gkist['keer'] + 1}
            self.gkist['doel'] = round(max(150, 60 * len(actief)) * (1 + .5 * self.gkist['keer']))
        if self.telt_mee() and len(actief) > 1:
            for p in actief:
                v = PROFIELEN[p.prof]
                v['woorden'] += len(echt[p.id])
                v['punten'] += sum(map(punten, echt[p.id]))
                v['tijd'] += tot - max(self.start, p.sinds)
                v['rondes'] += 1
                v['tegen'] += len(actief) - 1
                v['verslagen'] += sum(q.ronde < p.ronde for q in actief)
                won = p.ronde == top and top > 0
                v['winst'] += won
                v['reeks'] = v['reeks'] + 1 if won else 0
                v['topreeks'] = max(v['topreeks'], v['reeks'])
                v['langste'] = max([v['langste'], *sorted(echt[p.id])], key=len)
        for p in actief:
            PROFIELEN[p.prof].update(naam=p.naam, dier=p.dier, kleur=p.kleur)
        if actief:
            bewaar_scores(*(p.prof for p in actief))
        return {p.prof for p in actief if p.won}

    def geef_hint(self, p):
        """Na 15 seconden zonder nieuw woord: een zo kort mogelijk woord dat de speler nog niet heeft."""
        nu = time.time()
        if self.fase != 'spel' or not self.speelt(p) or self.inst['spel'] in ('kans', 'estafette', 'veiling', 'oefen') or self.mag(p, nu) or nu >= self.eind or nu - max(self.start, p.laatst, p.sinds) < 14:
            return ''
        if not p.hint:
            na = self.ketting_letter(p) if self.inst['spel'] == 'ketting' else ''
            over = [w for w in self.oplos if w not in p.woorden and w not in GEEN_HINT and (not na or tegels(w)[0] == na)]
            kort = min(map(len, over), default=0)
            p.hint = random.choice([w for w in over if len(w) == kort]) if over else ''
        return p.hint

    def onthult(self):
        return self.uitslag is not None and time.time() < self.onthul + self.per * sum(self.uitslag['gew'])

    def klaar(self):
        if self.fase == 'veiling':                     # gestopt voor er gespeeld werd
            self.start = self.m['duur'] = time.time()
        if self.inst['spel'] == 'spion' and self.fase == 'spel':      # eerst wijst iedereen de spion aan
            self.eind = min(time.time(), self.eind)
            self.m['duur'], self.fase = self.eind, 'wijs'
            self.m['mee'] = [p for p in self.m['mee'] if p.id in self.spelers]
            lijsten = []
            for p in self.m['mee']:
                vals = [w for w in p.woorden if w not in self.oplos]
                rest = sorted((w for w in p.woorden if w in self.oplos), key=lambda w: (-len(w), random.random()))
                toon = (random.sample(vals, min(2, len(vals))) + rest)[:6]
                lijsten.append([p.id, len(p.woorden), random.sample(toon, len(toon))])
            self.m['lijsten'] = lijsten
            self.eind = time.time() + WIJS_TIJD
            return
        self.rond_af()

    def bonussen(self, mee):
        """Extra punten en een zin over de afloop, per spelvorm. Een bonus is [tekst, [[speler, punten], ...]]."""
        m, spel, uit = self.m, self.inst['spel'], []
        af = m['afloop'] = {}                          # de afloop in losse stukjes, zodat het scherm de winnaar groot kan tonen
        prest = m['prest'] = {}                        # wat iemand in deze spelvorm presteerde, voor de opdrachten
        naam = {p.id: p.naam for p in mee}
        if spel == 'reiger':
            over = sorted(m['leeft'], key=lambda i: -self.spelers[i].ronde if i in self.spelers else 0)
            if len(naam) > 1 and over and over[0] in naam:
                win = over[0]
                af.update(wie=[win], uit=[i for i in m['uit'] if i in naam])
                prest[win] = {'reiger': 1}
                goed = [i for i, g in m['gok'].items() if g == win and i in naam]
                if goed:
                    uit.append(['Juist voorspeld', [[i, 5] for i in goed]])
                uit.append(['Laatste reiger', [[win, max([10] + [p.ronde + 6 - self.spelers[win].ronde for p in mee if p.id != win])]]])
                return uit, f'{naam[win]} is de laatste reiger!'
        elif spel == 'rik':
            n, ok = self.rik_niveau, m['punten'] >= m['doel']
            af.update(wie=[p.id for p in mee] if ok else [], ok=ok, niveau=n, punten=m['punten'], doel=m['doel'])
            if ok:
                prest.update({p.id: {'rik': n} for p in mee})
                self.rik_niveau += 1
                uit.append([f'Niveau {n} gehaald', [[p.id, 5] for p in mee]])
            return uit, f"Niveau {n} gehaald! Volgende keer legt Rik de lat hoger." if ok else f"Rik wint: {m['punten']} van de {m['doel']} punten. Jullie proberen niveau {n} opnieuw."
        elif spel == 'gebied':
            a, b = m['bezit'].count(0), m['bezit'].count(1)
            af.update(teams=[a, b], ploeg=-1 if a == b else int(b > a))
            if a != b:
                w = int(b > a)
                prest.update({p.id: {'gebied': 1} for p in mee if p.team == w})
                uit.append(['Meeste tegels', [[p.id, 10] for p in mee if p.team == w]])
                return uit, f'De {TEAMNAAM[w]} winnen met {max(a, b)} tegen {min(a, b)} tegels!'
            return uit, f'Gelijkspel: elk team heeft {a} tegels.'
        elif spel == 'kans':
            lang = max((len(w) for p in mee for w in p.woorden), default=0)
            top = [p for p in mee if any(len(w) == lang for w in p.woorden)]
            if top:
                top.sort(key=lambda p: p.laatst)       # even lang: wie eerst indiende, wint
                win, rest = top[0], top[1:]
                af.update(wie=[win.id], woorden=[next(w for w in win.woorden if len(w) == lang)], gelijk=[p.id for p in rest])
                if len(mee) > 1:
                    prest[win.id] = {'kans': 1}
                uit.append(['Langste woord', [[win.id, 10]]])
                return uit, f"{win.naam} heeft het langste woord: {lang} letters{', en was sneller dan ' + samen([p.naam for p in rest]) if rest else ''}."
        elif spel == 'eigen':
            prest.update({p.id: {'eigen': sum(w in m['namen'] for w in p.woorden)} for p in mee})
            gev = {w for p in mee for w in p.woorden} & m['namen']
            af.update(namen=[[w, [p.id for p in mee if w in p.woorden]] for w in sorted(m['namen'])])
            return uit, f"Verstopt in deze vijver: {', '.join(sorted(m['namen'])) or 'niets'}. Jullie vonden er {len(gev)} van de {len(m['namen'])}."
        elif spel == 'estafette':
            tel = [sum(p.ronde for p in mee if p.team == t) for t in range(self.teams())]
            af.update(teams=tel, ploeg=tel.index(max(tel)) if max(tel) > 0 and tel.count(max(tel)) == 1 else -1)
            if max(tel) > 0 and tel.count(max(tel)) == 1:
                w = tel.index(max(tel))
                prest.update({p.id: {'estafette': 1} for p in mee if p.team == w})
                uit.append(['Winnende ploeg', [[p.id, 10] for p in mee if p.team == w]])
                return uit, f'De {TEAMNAAM[w]} winnen de estafette met {tel[w]} punten!'
            return uit, 'De estafette eindigt gelijk.'
        elif spel == 'spion' and m['spion'] in naam:
            sp, st = m['spion'], [v for v in m['stem'].values()]
            tel = {i: st.count(i) for i in naam}
            betrapt = tel[sp] > 0 and tel[sp] > max([0] + [n for i, n in tel.items() if i != sp])
            goed = [[i, 5] for i, v in m['stem'].items() if v == sp and i in naam]
            prest.update({i: {'speur': 1} for i, _ in goed})
            if not betrapt:
                prest[sp] = {'spion': 1}
            if goed:
                uit.append(['Spion ontmaskerd' if betrapt else 'Juist geraden', goed])
            if not betrapt:
                uit.append(['Spion ontsnapt', [[sp, 10]]])
            af.update(spion=sp, betrapt=betrapt, vals=list(m['vals']), stemmen=[[i, v] for i, v in m['stem'].items() if i in naam and v in naam],
                      wie=[i for i in naam if i != sp] if betrapt else [sp])
            vals = ', '.join(m['vals'])
            return uit, f"{naam[sp]} was de spion en {'is betrapt' if betrapt else 'ontsnapt'}! Valse woorden: {vals}."
        elif spel == 'vlotten':
            vl = sorted(([[i for i in v if i in naam], sum(p.ronde for p in mee if p.id in v)] for v in m['vlot']), key=lambda x: -x[1])
            vl = [x for x in vl if x[0]]
            af['vlot'] = vl
            top = [v for v, n in vl if n == vl[0][1] > 0]
            af['wie'] = [i for v in top for i in v]
            if top:
                n, een = vl[0][1], samen([naam[i] for i in top[0]])
                return uit, f'Het vlot van {een} wint met {n} punten!' if len(top) == 1 else f'{len(top)} vlotten winnen samen met {n} punten.'
        elif spel == 'ketting':
            k = sorted(([i, x['beste']] for i, x in m['ketting'].items() if i in naam), key=lambda x: -len(x[1]))
            top = [x for x in k if len(x[1]) == len(k[0][1]) > 1]
            if top:
                af.update(ketting=[[i, w] for i, w in top], lang={i: len(w) for i, w in k})
                uit.append(['Langste ketting', [[i, 10] for i, _ in top]])
                return uit, f"{samen([naam[i] for i, _ in top])} {'maakten' if len(top) > 1 else 'maakte'} de langste ketting: {len(top[0][1])} woorden."
        elif spel == 'veiling':
            wie, bod = m['wie'], m['bod']
            if wie not in naam:
                af['weg'] = True
                return uit, 'De bieder is van boord.' if wie else 'De veiling is gestopt.'
            n = len(self.spelers[wie].woorden)
            ok = n >= bod
            af.update(wie=[wie] if ok else [i for i in naam if i != wie], bieder=wie, bod=bod, n=n, ok=ok, duur=m['duur_'], rik=bool(m.get('rik')))
            goed = [[i, 3] for i, g in m['gok'].items() if g == ok and i in naam and i != wie]
            af['goed'] = [i for i, _ in goed]
            uit.append(['Bod gehaald', [[wie, max(5, bod)]]] if ok else ['Bod niet gehaald', [[i, 5] for i in naam if i != wie]] if len(naam) > 1 else ['Bod niet gehaald', [[wie, 0]]])
            if goed:
                uit.append(['Juist voorspeld', goed])
            return uit, f"{naam[wie]} bood {bod} en vond er {n}. {'Gehaald!' if ok else 'Niet gehaald!'}"
        elif spel == 'spion':
            af.update(spionweg=True, vals=list(m['vals']))
            return uit, 'De spion is van boord. Deze ronde tellen gewoon de punten.'
        return uit, ''

    def rond_af(self):
        if self.inst['spel'] == 'oefen':
            return self.rond_oefen_af()
        tot = self.m.get('duur') or min(time.time(), self.eind)
        spel = self.inst['spel']
        mee = [p for p in self.spelers.values() if self.speelt(p)]
        bonus, kop = self.bonussen(mee)
        if spel == 'spion' and any(t == 'Spion ontmaskerd' for t, _ in bonus):      # betrapt: valse woorden leveren niets op
            for p in mee:
                p.woorden = {w: pt if w in self.oplos else 0 for w, pt in p.woorden.items()}
        if spel == 'veiling' and self.m['afloop'].get('ok') is False:      # bod niet gehaald: de woorden leveren niets op
            for p in mee:
                p.woorden = dict.fromkeys(p.woorden, 0)
        vlot = {p.id: [i for i in self.vlot(p) if any(q.id == i for q in mee)] for p in mee}      # wie de punten van deze speler krijgt
        extra = {}
        for _, wie in bonus:
            for i, pt in wie:
                extra[i] = extra.get(i, 0) + pt
        tel, vooraf = {}, {p.id: p.totaal for p in mee}
        for p in mee:
            self.achter[p.id] = max(self.achter.get(p.id, 0), max(vooraf.values()) - p.totaal)
        eigen = {p.id: sum(p.woorden.values()) for p in mee}
        for p in mee:
            for w in p.woorden:
                tel[w] = tel.get(w, 0) + 1
        for p in mee:
            if self.inst['modus'] == 'uniek' and spel in ('klassiek', 'eigen'):
                p.woorden = {w: pt if tel[w] == 1 else 0 for w, pt in p.woorden.items()}
            p.ronde = (sum(eigen[i] for i in vlot[p.id]) if spel == 'vlotten' else sum(p.woorden.values())) + extra.get(p.id, 0)
            p.totaal += p.ronde
            p.alles += [w for w in p.woorden if w in self.oplos]
            p.uniek += sum(tel[w] == 1 and w in self.oplos for w in p.woorden)
        self.historie.append({PROFIELEN[p.prof]['id']: p.ronde for p in mee})
        gewonnen = self.naar_ranglijst(mee, tot)
        if spel == 'veiling':
            gewonnen = {p.prof for p in mee if self.m['afloop'].get('ok') and p.id == self.m['wie']}
        if OPSLAG and mee and not (spel == 'veiling' and 'bieder' not in self.m['afloop']):
            echt = {p.id: [w for w in p.woorden if w in self.oplos] for p in mee}
            for p in mee:                              # ook wie niets vond, staat met naam en dier in de database
                PROFIELEN[p.prof].update(naam=p.naam, dier=p.dier, kleur=p.kleur)
            OPSLAG.ronde({'boot': self.code, 'bootnaam': self.naam, 'nummer': self.ronde, 'spelvorm': spel, 'zijde': self.inst['bord'], 'rooster': ' '.join(self.bord),
                          'minimum': self.inst['min'], 'duur': max(0, round(tot - self.start)), 'comeback': self.comeback(mee)},
                         [(p.prof, p.ronde, len(echt[p.id]), max(echt[p.id], key=len, default=''), p.prof in gewonnen, echt[p.id]) for p in mee])
        for p in mee:
            oud, echt = self.wie.get(PROFIELEN[p.prof]['id'], {}), [w for w in p.woorden if w in self.oplos]
            self.wie[PROFIELEN[p.prof]['id']] = {'w': oud.get('w', 0) + len(echt), 'uq': oud.get('uq', 0) + sum(tel[w] == 1 for w in echt), 'lang': max([oud.get('lang', ''), *echt], key=len), 'naam': p.naam, 'dier': p.dier, 'kleur': p.kleur, 'niv': niveau(PROFIELEN[p.prof]), 'look': look(PROFIELEN[p.prof], p.dier)}
        lang = sorted(self.oplos - set(tel), key=lambda w: (-len(w), w))
        # elk gevonden woord met wie het vond en hoeveel punten die kreeg, eerst gedeelde, dan unieke woorden
        lijst = sorted(([w, [[i, p.woorden[w]] for p in mee if w in p.woorden for i in (vlot[p.id] if spel == 'vlotten' else [p.id])]] for w in tel), key=lambda x: (tel[x[0]] == 1, punten(x[0]), len(x[0]), x[0]))
        if spel == 'kans':                             # van kort naar lang, dus het winnende woord komt als laatste
            lijst.sort(key=lambda x: (len(x[0]), x[0]))
        for x in lijst:                                # vals woord of verstopte naam krijgt een eigen etiket
            if x[0] not in self.oplos or x[0] in self.m.get('namen', ()):
                x.append('Vals woord' if spel == 'spion' else 'Verstopt woord')
        self.uitslag = {'nr': secrets.token_hex(4), 'aantal': len(self.oplos), 'samen': len(self.oplos & set(tel)), 'gemist': lang[:24],
                        'langst': sorted(self.oplos, key=lambda w: (-len(w), w))[:12], 'bord': self.bord, 'vooraf': vooraf, 'lijst': lijst, 'spel': spel, 'kop': kop, 'afloop': self.m.get('afloop', {}), 'nwoord': len(lijst), 'gedeeld': sum(tel[x[0]] > 1 for x in lijst)}
        lijst += [['', wie, tekst] for tekst, wie in bonus]
        self.uitslag['gew'] = toontijden(lijst, spel)
        # dikke vissen: gevonden woorden uit de lijst van langste woorden. Hun animatie krijgt tijd, die van het langste woord het meest.
        echte = [x[0] for x in lijst[:len(lijst) - len(bonus)] if len(x) < 3]
        top = [w for w in echte if len(w) == max(map(len, echte)) and len(w) > 4]
        self.uitslag['topvis'] = top if len(top) < 4 else []
        for i, x in enumerate(lijst):
            if len(x) < 3 and (x[0] in self.uitslag['topvis'] or x[0] in self.uitslag['langst']):
                self.uitslag['gew'][i] = max(self.uitslag['gew'][i], 4.5 if x[0] in self.uitslag['topvis'] else 2.6)
        self.onthul, self.per = time.time() + 4.5, TEMPO[self.inst['tempo']]      # eerst staan de aantallen woorden even stil
        self.fase = 'einde' if self.ronde >= self.inst['rondes'] else 'uitslag'
        if self.fase == 'einde':
            self.uitslag['prijzen'] = self.prijzen(mee)
            if not self.afgebroken:
                avond.tel(self, 'lettervijver', [(p, p.totaal) for p in mee if p.totaal > 0 or self.actief(p)])
        if self.sinds_stem >= STEM_NA:
            self.sinds_stem = 0
            self.open_stemming()

    def comeback(self, mee):
        """Wie het spel won na een achterstand: [profiel, hoeveel punten achter]. Enkel op het einde, met een winnaar."""
        top = max((p.totaal for p in mee), default=0)
        win = [p for p in mee if p.totaal == top > 0]
        if self.ronde >= self.inst['rondes'] > 1 and len(win) == 1 and self.achter.get(win[0].id, 0) > 0:
            return [win[0].prof, self.achter[win[0].id]]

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
        self.fase, self.ronde, self.uitslag, self.stem, self.rik_niveau, self.achter = 'lobby', 0, None, None, 1, {}
        for p in self.spelers.values():
            p.totaal = p.ronde = p.uniek = p.mis = 0
            p.alles, p.woorden, p.klaar = [], {}, False

    def breek_af(self):
        """De host wil weg uit een lopende ronde: ze eindigt meteen, zoals bij Ronde stoppen, en zonder onthulling."""
        self.afgebroken = True                         # telt niet mee voor de avondstand
        if self.fase in ('spel', 'wijs', 'veiling'):
            self.klaar()
        if self.fase == 'wijs':                        # de spion wordt niet meer aangewezen
            self.rond_af()
        self.onthul, self.afgebroken = 0, False

    def sessiestand(self):
        hoog = [max(h.values(), default=0) for h in self.historie]
        lijst = [{**w, 'id': i, 'scores': [h.get(i) for h in self.historie], 'totaal': sum(h.get(i, 0) for h in self.historie),
                  'winst': sum(h.get(i, 0) == t > 0 for h, t in zip(self.historie, hoog))} for i, w in self.wie.items()]
        return sorted(lijst, key=lambda x: (-x['totaal'], x['naam'].lower()))

    def zet_tempo(self, t):
        nu = time.time()
        gedaan = (nu - self.onthul) / self.per          # zover staat de onthulling al
        self.inst['tempo'], self.per = t, TEMPO[t]
        self.onthul = nu - gedaan * self.per

    def beeld_spel(self, p, nu):
        """Wat deze speler over de lopende spelvorm mag weten."""
        m, spel, begonnen = self.m, self.inst['spel'], nu >= self.start
        if self.fase == 'wijs':
            return {'over': max(0, self.eind - nu), 'lijsten': m['lijsten'], 'mijn': m['stem'].get(p.id), 'n': len(m['stem']), 'van': sum(self.actief(q) for q in m['mee']), 'mee': any(q is p for q in m['mee'])}
        if self.fase == 'veiling':
            k = list(m['tijd'].values())
            return {'stap': m['stap'], 'over': max(0, self.eind - nu), 'keuze': V_KEUZE, 'tel': [k.count(x) for x in V_KEUZE], 'mijn': m['tijd'].get(p.id), 'duur': m['duur_'],
                    'hoog': m['hoog'], 'mee': p.id in m['mee'], 'bord': self.bord if m['stap'] == 'kijk' else None}
        if self.fase != 'spel':
            return None
        if spel == 'vlotten':
            return {'vlot': m['vlot'], 'mijn': self.vlot(p) if p.id in sum(m['vlot'], []) else [], 'pt': self.nu_punten(p), 'n': sum(len(self.spelers[i].woorden) for i in self.vlot(p) if i in self.spelers)}
        if spel == 'oefen':
            return {'oefen': True}
        if spel == 'omgekeerd':
            return {}
        if spel == 'ketting':
            k, top = m['ketting'].get(p.id), max(((len(x['beste']), i) for i, x in m['ketting'].items() if i in self.spelers), default=(0, ''))
            return {'na': self.ketting_letter(p), 'n': k['n'] if k else 0, 'max': len(k['beste']) if k else 0, 'nu': k['nu'][-3:] if k else [], 'top': [top[1], top[0]]}
        if spel == 'veiling':
            q, g = self.spelers.get(m['wie']), list(m['gok'].values())
            return {'wie': m['wie'], 'bod': m['bod'], 'n': len(q.woorden) if q else 0, 'duur': m['duur_'], 'rik': bool(m.get('rik')), 'gok': m['gok'].get(p.id), 'gokken': [g.count(True), g.count(False)], 'mag': p.id in m['mee'] and p.id != m['wie']}
        if spel == 'reiger':
            return {'uit': m['uit'], 'leeft': m['leeft'], 'gok': m['gok'].get(p.id), 'over': max(0, self.start + REIGER_STAP * m['stap'] - max(nu, self.start)), 'per': min(m['per'], max(0, len(m['leeft']) - 1))}
        if spel == 'rik':
            return {'doel': m['doel'], 'punten': m['punten'], 'niveau': self.rik_niveau}
        if spel == 'gebied':
            return {'bezit': m['bezit']} if begonnen else {}
        if spel == 'kans':
            return {'n': sum(bool(q.woorden) for q in self.spelers.values() if self.speelt(q)), 'van': sum(self.speelt(q) and self.actief(q) for q in self.spelers.values())}
        if spel == 'eigen':
            return {'n': len(m['namen']), 'ik': sum(w in m['namen'] for w in p.woorden)}
        if spel == 'estafette':
            t = max(nu, self.start)
            return {'beurt': self.aan_beurt(t), 'straks': self.aan_beurt(t + BEURT), 'over': BEURT - (t - self.start) % BEURT}
        if spel == 'spion':
            return {'spion': p.id == m['spion'], 'tips': m['tips'].get(p.id, [])}
        return None

    def beeld_stem(self, p):
        st = self.stem
        if not st or self.onthult():
            return None
        k = list(st['stemmen'].values())
        return {'keuze': st['keuze'], 'tel': [k.count(x) for x in st['keuze']], 'mijn': st['stemmen'].get(p.id), 'over': max(0, st['eind'] - time.time()) if st['eind'] else STEM_TIJD, 'klaar': st['klaar'], 'door': st['door']}

    def beeld(self, p, heb=None, hebp=None):
        nu, begonnen = time.time(), self.fase == 'spel' and time.time() >= self.start
        live, v = self.fase == 'spel', PROFIELEN[p.prof]
        baas = p.id == self.host or p.beheer
        groot = any(q.kijker and self.actief(q) for q in self.spelers.values())
        return {'naar': self.naar, 'vaart': overstap.beeld(self, p), 'avond': avond.merk(self, p), 'boot': self.naam, 'vlag': (VAST.get(self.code) or {}).get('vlag'), 'db': bool(OPSLAG), 'jaar': jaar_nu(), 'emo': self.emo if self.onthult() and (p.kijker or not self.speelt(p) or not groot) else [], 'slot': self.op_slot, 'ban': [b[:2] for b in self.ban] if baas else [], 'code': self.code, 'fase': self.fase, 'ronde': self.ronde, 'inst': self.inst, 'teams': self.teams(), 'spel': self.beeld_spel(p, nu), 'stem': self.beeld_stem(p), 'gkist': self.gkist, 'naarstem': STEM_NA - self.sinds_stem, 'oefenuit': self.beeld_oefen(p), 'eigen': self.eigen_lijst if p.id == self.host else None, 'host': self.host, 'ik': p.id,
                'aftel': max(0, self.start - nu) if live else 0, 'over': max(0, self.eind - max(nu, self.start)) if live else 0,
                'bord': self.bord if begonnen else None, 'goud': self.goud if begonnen else -1, 'oplos': len(self.oplos),
                'mijn': list(p.woorden.items()) if live else [], 'uitslag': {'nr': heb} if self.uitslag and self.uitslag['nr'] == heb else self.uitslag,
                'onthul': {'sinds': nu - self.onthul, 'per': self.per} if self.onthult() else None, 'extern': EXTERN, 'ips': IPS, 'vondst': [] if self.speelt(p) else self.vondsten, 'poort': POORT, 'telt': self.telt_mee(), 'nieuw': [] if self.onthult() else p.nieuw,
                'tvthema': PROFIELEN[self.spelers[self.host].prof]['thema'] if self.host in self.spelers else 'vijver',
                'voor': max(0, p.voor - v['basis']), 'prof': profielbeeld(v, hebp),
                'spelers': [{'id': q.id, 'naam': q.naam, 'dier': q.dier, 'kleur': q.kleur, 'niv': niveau(PROFIELEN[q.prof]), 'look': look(PROFIELEN[q.prof], q.dier), 'team': q.team, 'totaal': self.nu_punten(q) if live and self.inst['spel'] == 'oefen' else q.totaal + (self.nu_punten(q) if live else 0),
                             'ronde': 0 if self.fase == 'wijs' else self.nu_punten(q), 'n': len(q.woorden), 'alles': len(q.alles), 'aan': self.actief(q), 'kijkt': q.kijker, 'speelt': self.speelt(q), 'beheer': q.beheer, 'klaar': q.klaar} for q in self.spelers.values()]}


HOOFD, EXTERN = None, False      # de gedeelde sessie, en of er al een ander toestel binnenkwam
SESSIES, SLOT, IPS, POORT = {}, threading.RLock(), [], 8000


BIJV = 'Vrolijke Dappere Gouden Snelle Slimme Zotte Stoere Gezellige Wilde Blije Luie Zilveren Vliegende Natte Sluwe Roze'.split()
SCHIP = 'Eend Kikker Snoek Reiger Otter Zwaan Karper Schildpad Libel Bever Waterlelie IJsvogel Slak Krab Dolfijn Walvis'.split()


def jaar_nu():
    """Het jaar van het jaaroverzicht: te zien in december en januari."""
    d = time.localtime()
    return d.tm_year if d.tm_mon == 12 else d.tm_year - 1 if d.tm_mon == 1 else None


# Vaste boten: een groep kiest zelf een naam en een vlag. De code blijft dan voor altijd van hen.
VASTBESTAND, VAST = SCOREBESTAND + '.boten', {}
try:
    with open(VASTBESTAND, encoding='utf-8') as f:
        VAST.update(json.load(f))
except (OSError, ValueError):
    pass


def doop(s, naam, vlag):
    naam = ' '.join(''.join(c for c in str(naam or '') if c.isprintable()).split())[:24]
    if len(schoon(naam)) < 2:
        raise Fout('Geef de boot een naam van minstens 2 letters.')
    if GROF.search(schoon(naam)):
        raise Fout('Kies een vriendelijkere naam.')
    if not (isinstance(vlag, list) and len(vlag) == 4 and all(type(x) is int for x in vlag) and 0 <= vlag[0] < 12 and 0 <= vlag[1] < 12 and 0 <= vlag[2] < 6 and -1 <= vlag[3] < len(DIEREN)):
        raise Fout('Deze vlag bestaat niet.')
    s.naam = naam
    VAST[s.code] = {'naam': naam, 'vlag': vlag, 't': time.time()}
    if OPSLAG:
        OPSLAG.boot(s.code)
    try:
        with open(VASTBESTAND + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(VAST, f, ensure_ascii=False)
        os.replace(VASTBESTAND + '.tmp', VASTBESTAND)
    except OSError as e:
        print('Boot bewaren lukte niet:', e, flush=True)


def bootnaam(code):
    if code in VAST:
        return VAST[code]['naam']
    n = zlib.crc32(code.encode())                      # dezelfde code geeft altijd dezelfde naam, ook na een herstart
    return f'De {BIJV[n % 16]} {SCHIP[n // 16 % 16]}'


def zoek_boot(code, maak=False):
    code = str(code or '').upper()
    s = SESSIES.get(code)
    if s and not s.spelers and s.ronde + len(s.historie):
        s = None                                       # iedereen is weg: de volgende groep begint met een lege stand
    if s is None and maak and re.fullmatch('[BCDFGHKLMNPRSTVWZ]{4}', code):
        ruim_op()
        s = SESSIES[code] = Sessie(code)
        s.hersteld = True
    return s


def ruim_op():
    nu = time.time()
    for c, s in list(SESSIES.items()):
        if nu - max([p.gezien for p in s.spelers.values()] or [s.gemaakt]) > (4 * 3600 if s.over and s.over['stap'] == 'weg' else 3600):      # wie elders speelt, vindt zijn boot terug
            del SESSIES[c]
    if len(SESSIES) >= 200:
        raise Fout('Er varen nu te veel boten. Probeer het straks opnieuw.')


def nieuwe_sessie():
    ruim_op()
    while True:
        code = ''.join(random.choices('BCDFGHKLMNPRSTVWZ', k=4))
        if code not in SESSIES and code not in VAST:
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


def s_alle(prof):
    return [p for s in SESSIES.values() for p in s.spelers.values() if p.prof == prof]


LEES = {}                                              # antwoorden van de database, een halve minuut bewaard


def lees_opslag(actie, s, p):
    """Geeft een functie terug: die mag pas lopen als het slot weer vrij is, zodat het spel nooit op de database wacht."""
    if not OPSLAG:
        raise Fout('Hiervoor is de online database nodig.')
    prof, jaar, code = p.prof, jaar_nu(), s.code
    if actie == 'jaar' and not jaar:
        raise Fout('Het jaaroverzicht komt in december terug.')
    profs = sorted({q.prof for q in s.spelers.values() if not q.kijker})
    vast, t = code in VAST, teller(PROFIELEN[prof])
    totaal = [t['woorden'], t['rondes']]
    sleutel = (actie, code if vast else tuple(profs)) if actie == 'records' else (actie, prof, jaar)

    def haal():
        x = LEES.get(sleutel)
        if not x or time.time() - x[0] > 30:
            try:
                x = time.time(), OPSLAG.records(code if vast else None, profs) if actie == 'records' else OPSLAG.jaar(prof, jaar) if actie == 'jaar' else OPSLAG.geschiedenis(prof)
            except Exception as e:
                print('Lezen uit de database lukte niet:', type(e).__name__, flush=True)
                raise Fout('De database antwoordt nu niet. Probeer het zo nog eens.')
            if len(LEES) > 300:
                LEES.clear()
            LEES[sleutel] = x
        uit = dict(x[1])
        if actie == 'jaar' and jaar == 2026:           # de game bestond in 2026 al even voor de database er was
            uit.update(woorden=max(uit['woorden'], totaal[0]), rondes=max(uit['rondes'], totaal[1]))
        if actie == 'records':
            uit['vast'] = vast
        return uit
    return haal


# De spellen waar een boot naartoe kan, met hun pagina. None is Lettervijver zelf.
SPELLEN = {'lettervijver': None, 'tekenvijver': tekenvijver.PAD}


def leg_stil(s, stop):
    """Maakt de boot klaar om naar een ander spel te varen. Wat nog loopt, stopt enkel als de host dat bevestigde."""
    if s.naar:
        return tekenvijver.verlaat(s, stop)
    loopt = s.fase in ('spel', 'wijs', 'veiling') or s.onthult()
    if loopt and not stop:
        raise Fout('Er loopt nog een ronde.')
    gestopt = loopt and s.inst['spel'] != 'oefen'
    s.breek_af()
    if gestopt or s.fase == 'einde':                   # wie later terugkomt, begint in de lobby
        s.opnieuw()


def wissel(s, p, spel, stop):
    """De host brengt de hele boot naar een ander spel. Iedereen houdt zijn plaats, naam en poppetje, en de host blijft host.
    De andere toestellen zien de nieuwe pagina bij hun volgende vraag om de stand en gaan er vanzelf heen."""
    if not (p.id == s.host or p.beheer):
        raise Fout('Enkel de host kan de boot naar een ander spel brengen.')
    if spel in overstap.ANDER:
        leg_stil(s, stop)
        overstap.vertrek(s, spel)
        return {'wacht': True}                         # de stand vertelt hoe het verder gaat
    if spel not in SPELLEN:
        raise Fout('Dit spel ken ik niet.')
    if overstap.bezig(s):
        raise Fout('De boot vertrekt net naar een ander spel.')
    if SPELLEN[spel] != s.naar:
        leg_stil(s, stop)
        s.naar = SPELLEN[spel]
    return {'naar': s.naar or '/'}


def verwerk(actie, d):
    if actie in ('nieuw', 'join', 'instap'):
        lees_kaart(d.get('kaart'))
    if actie == 'nieuw':
        s = nieuwe_sessie()
        p = s.erbij(d.get('naam') or 'Host', d.get('dier'), str(d.get('profiel')))
        return {'id': p.id, 'token': p.token, 'profiel': p.prof, 'beeld': s.beeld(p)}
    if actie == 'boot':                                # een nieuwe, lege boot met een eigen code
        s = nieuwe_sessie()
        return {'code': s.code, 'boot': s.naam}
    if actie == 'archief':                             # reservekopieen van medespelers
        for x in d['pakken'][:20] if isinstance(d.get('pakken'), list) else []:
            lees_pak(x)
        return {}
    if actie == 'wacht' and 'code' in d:
        s = zoek_boot(d['code'])
        if s:
            s.tik()
        h = s.spelers.get(s.host) if s else None
        code = str(d['code']).upper()[:4]
        return {'code': code, 'er': s is not None or code in VAST, 'vlag': (VAST.get(code) or {}).get('vlag'), 'boot': bootnaam(code), 'n': len(s.spelers) if s else 0, 'host': h.naam if h else '', 'slot': bool(s and s.op_slot), 'ips': IPS, 'poort': POORT, 'extern': EXTERN}
    if actie == 'wacht':
        s = hoofdsessie()
        h = s.spelers.get(s.host)
        return {'code': s.code, 'n': len(s.spelers), 'host': h.naam if h else '', 'ips': IPS, 'poort': POORT, 'extern': EXTERN}
    if actie == 'wisaccount':                          # wie de code heeft, mag het account wissen
        code = re.sub('[^A-Z0-9]', '', str(d.get('profiel')).upper())
        for s in SESSIES.values():
            for p in [p for p in s.spelers.values() if p.prof == code]:
                s.weg[p.id] = 'Dit account is verwijderd.'
                del s.spelers[p.id]
            s.tik()
        pak = None
        if code in PROFIELEN or OPSLAG and not OPSLAG.geladen:
            wis_profiel(code)
            pak = maak_pak(code)                       # zegt andere toestellen dat dit account weg is
            bewaar_scores()
        return {'gewist': True, 'pak': pak}
    if actie == 'koppel':                              # een persoonlijk geheim, waarmee Stille Waters het level bij dit account bewaart
        lees_kaart(d.get('kaart'))
        return {'koppel': level.koppel(re.sub('[^A-Z0-9]', '', str(d.get('profiel')).upper()))}
    if actie == 'level':                               # enkel voor de server van Stille Waters
        return level.verwerk(d)
    if actie == 'account':                             # gegevens bij een profielcode, om een account op een ander toestel te kiezen
        lees_kaart(d.get('kaart'))
        code = re.sub('[^A-Z0-9]', '', str(d.get('profiel')).upper())
        v = PROFIELEN.get(code)
        if not v:
            raise Fout('Deze code is niet gevonden. Kijk ze na, of speel eerst nog eens op je andere toestel.')
        naam, dier, kleur = next(((p.naam, p.dier, p.kleur) for p in s_alle(code)), (v['naam'], v['dier'], v['kleur']))
        return {'account': {'code': code, 'naam': naam or 'Speler', 'dier': dier, 'kleur': kleur, 'niv': niveau(v), 'look': look(v, dier), 'stap': dieptes.stap(v), 'diep': v['diep'], 'eigen': v['eigen']}}
    s = zoek_boot(d.get('code'), actie == 'join' and not d.get('streng'))
    if not s:
        raise Fout('Er is geen boot met deze code.' if actie == 'join' else 'De boot is opnieuw gestart.', terug=actie != 'join')
    s.tik()
    if actie == 'join':
        toestel, prof = str(d.get('toestel') or '')[:40], str(d.get('profiel'))
        s.deur(prof, toestel)
        leeg = not s.spelers and not s.historie
        p = s.erbij('Groot scherm' if d.get('kijker') is True else d.get('naam'), d.get('dier'), str(d.get('profiel')), d.get('kijker') is True)
        p.toestel = toestel
        s.bekend |= {x for x in (p.prof, toestel) if x}
        vroeg = d.get('was') if s.hersteld and time.time() - s.gemaakt < 900 else None      # na een herstart krijgt iedereen zijn rol terug
        p.beheer = p.beheer or p.kijker and (leeg or vroeg == 'beheer')
        if vroeg == 'host' and not p.kijker and not s.host_terug:
            s.host_terug, s.host = True, p.id
            for k, v in d['inst'].items() if s.fase == 'lobby' and isinstance(d.get('inst'), dict) else []:
                if k in OPTIES and any(v == o and type(v) is type(o) for o in OPTIES[k]):
                    s.inst[k] = v
        return {'id': p.id, 'token': p.token, 'profiel': p.prof, 'beeld': s.beeld(p)}
    if actie == 'instap':                              # terug van een spel op een andere server, met een eigen link
        p = overstap.stap_in(s, d)
        return {'id': p.id, 'token': p.token, 'profiel': p.prof, 'kijkt': p.kijker, 'beeld': s.beeld(p)}
    p = s.spelers.get(str(d.get('id')))
    if not p:
        waarom = s.weg.get(str(d.get('id')))
        raise Fout(waarom, weg=True) if waarom else Fout('De boot is opnieuw gestart.', terug=True)
    if not secrets.compare_digest(p.token, str(d.get('token'))):
        raise Fout('Je speelt nu verder op een ander toestel.', weg=True)
    p.gezien, extra = time.time(), {}
    if actie == 'wissel':
        return wissel(s, p, str(d.get('spel')), d.get('stop') is True)
    if actie in ('start', 'teken_start'):
        if overstap.bezig(s):
            raise Fout('De boot vertrekt net naar een ander spel.')
        if p.id == s.host:                             # wie hier een spel begint, is niet meer elders
            s.over = None
    if actie in ('avond', 'avondklaar', 'avondverder', 'avondnieuw'):
        return avond.doe(actie, s, p)
    if actie in ('galerij', 'lach'):
        return avond.doe_tek(actie, s, p, d)
    if actie.startswith('teken_'):
        return tekenvijver.verwerk(actie[6:], d, s, p)
    if s.naar and actie == 'start':
        raise Fout('De boot vaart nu in een ander spel.')
    if actie in ('thema', 'stijl', 'open', 'keus', 'duelklaar', 'karakter', 'duik', 'glans'):
        PROFIELEN[p.prof]['t'] = time.time()
    if actie == 'woord':
        extra['antwoord'] = s.woord(p, d.get('pad'))
    elif actie == 'hint':
        extra['hint'] = s.geef_hint(p)
        if s.fase == 'spel' and s.inst['spel'] == 'oefen' and time.time() >= s.start:
            extra['hints'] = s.m['hints']
    elif actie == 'oefen':                              # los oefenraster in de lobby, zonder punten
        if s.fase != 'lobby':
            raise Fout('Oefenen kan enkel in de lobby.')
        b, o = maak_bord(4, 3)
        return {'oefen': {'bord': b, 'woorden': sorted(o), 'hints': hintlijst(o)}}
    elif actie == 'ik':
        if 'naam' in d:
            p.naam = s.vrije_naam(d['naam'], p)
        if d.get('dier') in DIEREN + PROFIELEN[p.prof]['eigen']:
            p.dier = d['dier']
        if s.fase == 'lobby' and type(d.get('team')) is int and 0 <= d['team'] < s.teams():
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
        bewaar_scores(p.prof)
    elif actie == 'stijl':
        zet_stijl(PROFIELEN[p.prof], d.get('wat'), d.get('waarde'))
        bewaar_scores(p.prof)
    elif actie == 'open':                              # een kist uit de galerij openen
        extra['open'] = open_kist(PROFIELEN[p.prof], d.get('nr'))
        bewaar_scores(p.prof)
    elif actie == 'keus':
        v, i = PROFIELEN[p.prof], d.get('i')
        if v['keus']['i'] is None and type(i) is int and i in aanbod(v):
            v['keus']['i'] = i
            bewaar_scores(p.prof)
    elif actie == 'duel':                              # eindbaas: een soloronde tegen Rik van 60 seconden
        v = PROFIELEN[p.prof]
        if s.fase != 'lobby' or v['baas'] >= len(DATA['baas']) or v['schelpen'] < DATA['baas'][v['baas']][0]:
            raise Fout('Dit duel is nog niet beschikbaar.')
        b, o = maak_bord(4, 3)
        p.duel = o, time.time()
        return {'duel': {'bord': b, 'woorden': sorted(o), 'doel': DATA['baas'][v['baas']][1]}}
    elif actie == 'duelklaar':
        v, w = PROFIELEN[p.prof], d.get('woorden')
        if not p.duel or not isinstance(w, list) or time.time() - p.duel[1] > 600:
            raise Fout('Dit duel is al voorbij.')
        pt = sum(punten(x) for x in {str(x) for x in w[:300]} & p.duel[0])
        p.duel, p.voor = None, v['schelpen']
        extra['duel'] = {'punten': pt, 'ok': pt >= DATA['baas'][v['baas']][1], 'nieuw': []}
        if extra['duel']['ok']:
            pot = uit_pot(v, 'baas', True)
            v['baas'] += 1
            stappen(v, 3)
            extra['duel']['nieuw'] = [{'soort': 'opdracht', 'tekst': 'Je versloeg Rik', 'stappen': 3}, *geef_kist(v, pot, 'baas'), *vooruit(v)]
            bewaar_scores(p.prof)
    elif actie == 'duik':                              # onderduiken naar het volgende pad: alles blijft, enkel de stappen beginnen opnieuw
        v = PROFIELEN[p.prof]
        if s.fase in ('spel', 'wijs', 'veiling') or not dieptes.mag_duiken(v):
            raise Fout('Onderduiken kan nu nog niet.')
        dieptes.duik(v)
        p.voor, p.nieuw = v['schelpen'], []
        bewaar_scores(p.prof)
    elif actie == 'wisalles':                          # alles wat je verzamelde wissen, pas na een dubbele bevestiging
        if d.get('zeker') != 'opnieuw':
            raise Fout('Typ eerst het woord opnieuw.')
        if any(b.fase in ('spel', 'wijs', 'veiling') and any(q.prof == p.prof for q in b.spelers.values()) for b in SESSIES.values()):
            raise Fout('Dat kan niet tijdens een ronde. Probeer het straks nog eens.')
        begin_opnieuw(PROFIELEN[p.prof])
        for q in s_alle(p.prof):
            q.dier, q.duel, q.voor, q.nieuw = PROFIELEN[p.prof]['dier'], None, 0, []
        bewaar_scores(p.prof)
    elif actie == 'glans':                             # een gouden poppetje mag ook zijn gewone kleuren dragen
        v, x = PROFIELEN[p.prof], d.get('dier')
        if x not in v['goud']:
            raise Fout('Dit poppetje is nog niet van goud.')
        v['mat'] = [m for m in v['mat'] if m != x] + ([] if d.get('aan') is True else [x])
        bewaar_scores(p.prof)
    elif actie == 'karakter':
        v = PROFIELEN[p.prof]
        if d.get('dier') not in keuze(v):
            raise Fout('Dit personage kan je nu niet kiezen.')
        v['eigen'].append(d['dier'])
        v['keuzes'] -= 1
        p.dier = v['dier'] = d['dier']
        bewaar_scores(p.prof)
    elif actie == 'emoji':                             # reactie tijdens de onthulling
        e = d.get('e')
        if s.onthult() and type(e) is int and 0 <= e < EMOJI and time.time() - p.emo > .35:
            p.emo, s.enr = time.time(), s.enr + 1
            s.emo = [*s.emo[-23:], [s.enr, e, p.naam]]
        return {}
    elif actie == 'breek':                             # nieuwe ketting beginnen
        if s.fase == 'spel' and s.inst['spel'] == 'ketting' and p.id in s.m['ketting']:
            s.m['ketting'][p.id].update(n=0, na='', nu=[])
            p.hint = ''
    elif actie == 'vtijd':
        if s.fase == 'veiling' and s.m['stap'] == 'tijd' and p.id in s.m['mee'] and d.get('tijd') in V_KEUZE:
            s.m['tijd'][p.id] = d['tijd']
            s.tik()
    elif actie == 'bod':
        s.bied(p, d.get('n'))
    elif actie == 'vgok':                              # lukt het de bieder of niet?
        if s.fase == 'spel' and s.inst['spel'] == 'veiling' and p.id in s.m['mee'] and p.id != s.m['wie'] and p.id not in s.m['gok'] and type(d.get('ja')) is bool and time.time() < s.start + 10:
            s.m['gok'][p.id] = d['ja']
    elif actie in ('geschiedenis', 'jaar', 'records'):      # leest de database, buiten het slot
        return lees_opslag(actie, s, p)
    elif actie == 'stem':
        st = s.stem
        if st and not st['klaar'] and not s.onthult() and s.speelt(p) and d.get('spel') in st['keuze']:
            st['stemmen'][p.id] = d['spel']
    elif actie == 'klaar':                             # klaar voor de volgende ronde
        if s.fase in ('uitslag', 'einde') and not s.onthult() and s.speelt(p):
            p.klaar = d.get('aan') is True
    elif actie == 'gok':                               # wie eruit ligt, voorspelt een keer de winnaar
        if s.fase == 'spel' and s.inst['spel'] == 'reiger' and p.id in s.m['uit'] and p.id not in s.m['gok'] and d.get('wie') in s.m['leeft'] and len(s.m['leeft']) > 1:
            s.m['gok'][p.id] = d['wie']
    elif actie == 'wijs':
        if s.fase == 'wijs' and any(q is p for q in s.m['mee']) and d.get('wie') != p.id and any(q.id == d.get('wie') for q in s.m['mee']):
            s.m['stem'][p.id] = d['wie']
    elif actie in ('tempo', 'overslaan') and (p.kijker or p.id == s.host):
        if s.onthult() and actie == 'overslaan':
            s.onthul = 0
        elif s.onthult() and d.get('tempo') in OPTIES['tempo']:
            s.zet_tempo(d['tempo'])
    elif actie in ('verwijder', 'toelaten', 'slot') and (p.beheer or p.id == s.host):      # ook tijdens een ronde, en vanop een groot scherm met beheer
        wie = str(d.get('wie'))
        if actie == 'slot':
            s.op_slot = d.get('aan') is True
        elif actie == 'toelaten':
            s.ban = [b for b in s.ban if b[0] != wie]
        elif wie == s.host and wie in s.spelers and s.actief(s.spelers[wie]):
            raise Fout('De host kan je niet van boord zetten.')
        elif wie != p.id:
            s.van_boord(wie)
    elif actie == 'archief2':                          # verse reservekopieen van iedereen aan boord, na een ronde
        rij = [q for q in s.spelers.values() if not q.kijker and (PROFIELEN[q.prof]['schelpen'] or PROFIELEN[q.prof]['her'])]
        rij = rij[:60] if p.kijker or p.id == s.host else random.sample(rij, min(8, len(rij)))      # de host en het grote scherm bewaren iedereen
        return {'pakken': [[PROFIELEN[q.prof]['id'], maak_pak(q.prof)] for q in rij] + [['w' + hashlib.sha256(c.encode()).hexdigest()[:8], maak_pak(c)] for c in sorted(GEWIST)[:10]]}
    elif actie == 'weg':
        s.weg[p.id] = 'Je ging van boord.'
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
                if k in ('teams', 'mee'):                  # teams opnieuw verdelen
                    for q in s.spelers.values():
                        q.team = -1
                    for q in s.spelers.values():
                        s.in_team(q)
        elif actie == 'spel' and s.fase in ('lobby', 'uitslag', 'einde') and not s.onthult():
            if d.get('spel') in MODI:                  # de host kiest zelf, ook tegen de stemming in
                s.kies_spel(d['spel'], 'host')
        elif actie == 'eigen' and s.fase in ('lobby', 'uitslag', 'einde'):
            v = d.get('woorden')
            s.eigen_lijst = [w for w in dict.fromkeys(map(schoon, v[:40])) if 3 <= len(w) <= 10][:20] if isinstance(v, list) else []
        elif actie == 'start' and s.fase in ('lobby', 'uitslag', 'einde') and not s.onthult():
            s.begin()
        elif actie == 'doop':
            doop(s, d.get('boot'), d.get('vlag'))
        elif actie == 'stop' and s.fase in ('spel', 'wijs', 'veiling'):
            s.klaar()
        elif actie == 'opnieuw' and s.fase in ('einde', 'uitslag'):
            s.opnieuw()
        elif actie == 'geefhost' and s.fase not in ('spel', 'wijs', 'veiling'):
            q = s.spelers.get(str(d.get('wie')))
            if not q or not s.actief(q) or q.kijker:
                raise Fout('Deze speler is niet verbonden.')
            s.host, s.inst['mee'] = q.id, True
        elif actie == 'beheer':
            q = s.spelers.get(str(d.get('wie')))
            if q and q.kijker:
                q.beheer = not q.beheer
    return {**extra, 'beeld': s.beeld(p, d.get('heb'), d.get('hebp'))}


BEHEER, MIS = os.environ.get('LV_BEHEER', '').strip(), []      # wachtwoord voor de reservekopie, en foute pogingen
if len(BEHEER) < 12:                                   # te kort is te makkelijk te raden: dan bestaat de pagina niet
    BEHEER = ''
BEHEERPAGINA = """<!DOCTYPE html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Lettervijver: reservekopie</title>
<style>body{font:18px system-ui;max-width:26rem;margin:12vh auto;padding:0 1rem;background:#e4f5f2;color:#0c3338}input,button{font:inherit;width:100%;box-sizing:border-box;padding:.7rem;margin:.4rem 0;border-radius:12px;border:2px solid #0c3338}button{background:#0c3338;color:#fff}</style>
<h1>Reservekopie</h1><p>Download alle accounts, rondes en scores naar je computer.</p><form method="post"><label>Beheerwachtwoord<input type="password" name="ww" required autocomplete="current-password"></label><button>Download reservekopie</button></form><p role="alert">{}</p></html>"""


def figuren(pagina):
    """De poppetjes met hun kledij uit index.html, zodat andere spellen ze tekenen zonder kopie."""
    m = re.search(rb'^const \$=i=>.*?^const dier=p=>[^\n]*\n', pagina, re.S | re.M)
    return m.group(0) if m else b''


class Handler(BaseHTTPRequestHandler):
    protocol_version, wbufsize, timeout, disable_nagle_algorithm = 'HTTP/1.1', -1, 60, True

    def log_message(self, *a):
        pass

    def stuur(self, code, body, soort='application/json; charset=utf-8', extra=None):
        gz = len(body) > 600 and 'gzip' in self.headers.get('Accept-Encoding', '')      # scheelt veel dataverbruik op 4G
        if gz:
            body = gzip.compress(body, 1 if soort.startswith('application/json') else 6, mtime=0)
        self.send_response(code)
        if gz:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Type', soort)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def beheer(self):
        """Reservekopie downloaden, enkel met het beheerwachtwoord uit LV_BEHEER."""
        global MIS
        n = int(self.headers.get('Content-Length') or 0)
        if not 0 <= n <= 1000:
            self.close_connection = True
            return self.stuur(413, b'Te groot', 'text/plain')
        ww = (parse_qs(self.rfile.read(n).decode('utf-8', 'replace')).get('ww') or [''])[0].strip()
        with SLOT:
            MIS = [t for t in MIS if time.time() - t < 900]
            vol = len(MIS) >= 10
            ok = not vol and hmac.compare_digest(ww.encode(), BEHEER.encode())
            if not ok and not vol:
                MIS.append(time.time())
        if not ok:
            return self.pagina('Te veel pogingen. Wacht een kwartier.' if vol else 'Dit wachtwoord klopt niet.', 403)
        if not OPSLAG:
            return self.pagina('Er is geen database gekoppeld.', 503)
        with SLOT:
            lijst = sorted((cijfers(v) for v in PROFIELEN.values() if v['rondes']), key=lambda c: -c['score'])
        try:
            b = OPSLAG.kopie(lijst)
        except Exception as e:
            print('Reservekopie lukte niet:', type(e).__name__, flush=True)
            return self.pagina('De database antwoordt nu niet. Probeer het over een paar minuten opnieuw.', 503)
        self.stuur(200, b, 'application/zip', {'Content-Disposition': time.strftime('attachment; filename="lettervijver-%Y-%m-%d.zip"')})

    def pagina(self, tekst='', code=200):
        self.stuur(code, BEHEERPAGINA.replace('{}', tekst).encode(), 'text/html; charset=utf-8')

    def adres(self):
        """Van wie een vraag komt, enkel om te tellen. Op een webhost staat dat in deze regel, en die is te vervalsen: daarom is er ook een grens voor iedereen samen."""
        return (self.headers.get('X-Forwarded-For') or self.client_address[0]).split(',')[0].strip()[:60]

    def basis(self):
        return os.environ.get('RENDER_EXTERNAL_URL', '').rstrip('/') or f"http://{self.headers.get('Host') or f'localhost:{POORT}'}"

    def do_GET(self):
        global EXTERN
        if self.client_address[0] not in ('127.0.0.1', '::1', *IPS):
            EXTERN = True
        if BEHEER and self.path.split('?')[0] == '/beheer':
            return self.pagina()
        b = BESTAND.get(self.path.split('?')[0])
        if not b:
            return self.stuur(404, b'Niet gevonden', 'text/plain')
        with open(os.path.join(MAP, b[0]), 'rb') as f:
            t = f.read().replace(b'"@DIEP@"', DIEPBYTES)
        self.stuur(200, figuren(t) if b[1].startswith('text/javascript') and b[0] == 'index.html' else t, b[1])

    def do_HEAD(self):                                 # controle door de webhost
        self.send_response(200 if self.path.split('?')[0] in BESTAND else 404)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_POST(self):
        if BEHEER and self.path == '/beheer':
            return self.beheer()
        try:
            n = int(self.headers.get('Content-Length', 0))
            if not 0 <= n <= {'/api/overstap': 65536, '/api/tekeningen': 4000000}.get(self.path, 16384):      # met een boot reizen ook de avondstand en de tekeningen mee
                self.close_connection = True
                return self.stuur(413, b'{"fout":"Te groot"}')
            d = json.loads(self.rfile.read(n) or b'{}')
            if not isinstance(d, dict) or not self.path.startswith('/api/'):
                raise ValueError
            with SLOT:
                uit = overstap.ontvang(d, self.adres(), self.basis()) if self.path == '/api/overstap' else overstap.tekeningen(d, self.adres()) if self.path == '/api/tekeningen' else verwerk(self.path[5:], d)
                code = 200
            if callable(uit):
                uit = uit()
        except Fout as e:
            uit, code = {'fout': str(e), **e.extra}, 409
        except (ValueError, TypeError):
            uit, code = {'fout': 'Ongeldige vraag'}, 400
        self.stuur(code, json.dumps(uit, ensure_ascii=False, separators=(',', ':')).encode())


class Server(ThreadingHTTPServer):
    daemon_threads, request_queue_size, allow_reuse_address = True, 128, os.name != 'nt'

    def handle_error(self, request, client_address):
        # wie de verbinding zelf verbreekt (ook de controle van Render) is geen fout van het spel
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def open_opslag():
    """Koppelt de database als er een ingesteld is. Lukt dat niet, dan speelt het spel gewoon verder zonder."""
    global OPSLAG
    if not os.environ.get('DATABASE_URL', '').strip():
        return
    if not (os.environ.get('LV_SLEUTEL') or os.environ.get('RENDER_SERVICE_ID')):
        return print('Database niet gekoppeld: stel eerst een vaste LV_SLEUTEL in.', flush=True)
    try:
        import opslag
    except ImportError:
        return print('Database niet gekoppeld: het pakket psycopg ontbreekt.', flush=True)
    url = opslag.zoek_url(os.environ['DATABASE_URL'])
    if not url:
        return print('Database niet gekoppeld: DATABASE_URL begint niet met postgresql://', flush=True)
    OPSLAG = opslag.Opslag(url, SLEUTEL, SLOT, PROFIELEN, neem_over, vergeet, VAST)
    OPSLAG.begin()


overstap.S = tekenvijver.S = level.S = avond.S = sys.modules[__name__]                  # Tekenvijver leest hier de spelers, profielen en opslag


def stop(*_):
    raise KeyboardInterrupt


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
    signal.signal(signal.SIGTERM, stop)                # zo sluit een webhost de server af
    try:
        open_opslag()
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    if OPSLAG:
        tekenvijver.sluit()
        OPSLAG.sluit()
