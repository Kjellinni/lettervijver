"""Met de hele boot naar een spel op een andere server, en terug. Nu enkel Stille Waters.

Enkel de twee servers praten met elkaar, via POST /api/overstap. Elke gsm krijgt daarna haar eigen link.
  vraag     {spel, boot, sleutel, avond, spelers: [{id, naam, host, koppel, avond}]}      koppel: zie level.py, avond: zie avond.py
  antwoord  {links: [...], scherm}   links in de volgorde van spelers, scherm voor een groot scherm
De tekeningen van de avond volgen apart, via POST /api/tekeningen: {sleutel, avond, tekeningen}, zie avond.py. Lukt dat niet, dan vaart de boot gewoon zonder.
De sleutel van een boot gaat nooit naar een gsm. Wie ze niet kent, opent geen bestaande boot.
"""
import collections, hmac, json, os, re, secrets, threading, time, urllib.error, urllib.request

import avond, level

S = None                                               # de spelserver, gekoppeld in server.py
ANDER = {'stillewaters': os.environ.get('STILLE_WATERS_URL', 'https://stille-waters.onrender.com').rstrip('/')}
NAAM = {'stillewaters': 'Stille Waters'}
GEDULD, MEE, HIER, GELDIG = 100, 120, 120, 3600        # wachten op de andere server, vanzelf volgen, wie telt als aan boord, en hoe lang een link werkt
PER_ADRES, SAMEN, VRAGEN = 20, 120, collections.deque()      # vragen per minuut


class Sluis(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):                    # nooit naar een ander adres gestuurd worden
        return None


OPEN = urllib.request.build_opener(Sluis)


# ---- Heen ----
def vertrek(s, spel):
    """Vraagt plaatsen aan de andere server, in een eigen draad: dat kan lang duren als die server nog slaapt."""
    if s.over and s.over['stap'] == 'bezig':
        return
    s.sleutel = s.sleutel or secrets.token_urlsafe(24)
    nu = time.time()
    mee = sorted((p for p in s.spelers.values() if not p.kijker and nu - p.gezien < HIER), key=lambda p: p.id != s.host)
    vraag = {'spel': spel, 'boot': s.code, 'sleutel': s.sleutel, 'avond': avond.pak(s.avond), 'spelers': [{'id': p.id, 'naam': p.naam, 'host': p.id == s.host, 'koppel': level.koppel(p.prof), 'avond': avond.sleutel(p)} for p in mee]}
    s.over = {'stap': 'bezig', 'spel': spel, 't': nu}
    tek = {'sleutel': s.sleutel, 'avond': s.avond.id, 'tekeningen': avond.pak_tek(s.avond)}
    threading.Thread(target=_haal, args=(s, s.over, vraag, tek), daemon=True).start()


def _haal(s, over, vraag, tek):
    basis, tot, fout = ANDER[over['spel']], time.time() + GEDULD, ''
    nieuw = None
    while not nieuw and not fout:
        rest = tot - time.time()
        if rest <= 0:
            fout = f"{NAAM[over['spel']]} antwoordt niet. Probeer het straks nog eens."
            break
        try:
            r = urllib.request.Request(basis + '/api/overstap', json.dumps(vraag).encode(), {'Content-Type': 'application/json', 'User-Agent': 'spelletjeskast'})
            with OPEN.open(r, timeout=max(1, rest)) as f:
                j = json.loads(f.read(200000))
            links = j['links']
            goed = isinstance(links, list) and len(links) == len(vraag['spelers']) and all(map(lambda x: veilig(x, basis), links))
            if not goed:
                raise ValueError
            nieuw = {'links': dict(zip((p['id'] for p in vraag['spelers']), links)), 'scherm': j.get('scherm') if veilig(j.get('scherm'), basis) else None}
        except urllib.error.HTTPError as e:
            if e.code == 409:
                try:
                    fout = str(json.loads(e.read(5000))['fout'])[:200]
                except Exception:
                    fout = 'Dat lukt nu niet.'
            elif e.code in (429, 502, 503, 504):       # de server wordt nog wakker
                time.sleep(3)
            else:
                fout = f"{NAAM[over['spel']]} kan nog niet met de hele boot."
        except (ValueError, KeyError, TypeError):
            fout = f"{NAAM[over['spel']]} gaf een antwoord dat niet klopt."
        except OSError:
            time.sleep(3)
    with S.SLOT:
        if s.over is over:                             # niet intussen afgebroken
            s.over = {**over, 't': time.time(), **({'stap': 'weg', **nieuw} if nieuw else {'stap': 'fout', 'tekst': fout})}
    if nieuw and tek['tekeningen']:
        try:
            OPEN.open(urllib.request.Request(basis + '/api/tekeningen', json.dumps(tek).encode(), {'Content-Type': 'application/json', 'User-Agent': 'spelletjeskast'}), timeout=60).close()
        except (OSError, ValueError):                  # een oudere versie ginds kent dit nog niet
            print('De tekeningen van de avond konden niet mee.', flush=True)


def veilig(link, basis):
    return isinstance(link, str) and len(link) < 500 and link.startswith(basis + '/') and link.isprintable() and not re.search(r'[\s"<>\\]', link)


def beeld(s, p):
    """Wat een toestel over de overstap moet weten: enkel zijn eigen link, nooit die van een ander."""
    o = s.over
    if not o:
        return None
    uit, oud = {'stap': o['stap'], 'naam': NAAM[o['spel']], 'spel': o['spel']}, time.time() - o['t']
    if o['stap'] == 'fout':
        return {**uit, 'tekst': o['tekst']} if oud < 10 and (p.id == s.host or p.beheer) else None
    if o['stap'] == 'weg':                             # eerst gaat iedereen vanzelf mee, wie later wakker wordt, krijgt een knop
        uit.update(link=o['scherm'] if p.kijker else o['links'].get(p.id), nu=oud < MEE)
    return uit


def bezig(s):
    return bool(s.over and s.over['stap'] == 'bezig')


# ---- Terug ----
def druk(adres):
    nu = time.time()
    while VRAGEN and nu - VRAGEN[0][0] > 60:
        VRAGEN.popleft()
    if len(VRAGEN) >= SAMEN or sum(a == adres for _, a in VRAGEN) >= PER_ADRES:
        raise S.Fout('Te veel vragen. Probeer het over een minuut opnieuw.')
    VRAGEN.append((nu, adres))


def ontvang(d, adres, basis):
    """Een groep komt van de andere server. Loopt binnen het slot en wacht nergens op."""
    druk(adres)
    spel, lijst, code, sleutel = d.get('spel'), d.get('spelers'), d.get('boot'), d.get('sleutel')
    if not isinstance(spel, str) or spel not in S.SPELLEN:
        raise S.Fout('Dit spel staat hier niet.')
    if not isinstance(lijst, list) or not 0 < len(lijst) <= S.MAX_SPELERS or not all(isinstance(x, dict) for x in lijst):
        raise S.Fout('De lijst met spelers klopt niet.')
    sleutel = sleutel if isinstance(sleutel, str) and 16 <= len(sleutel) <= 200 else None
    code = code.upper() if isinstance(code, str) else ''
    s = S.SESSIES.get(code)
    eigen = bool(s and sleutel and s.sleutel and hmac.compare_digest(s.sleutel.encode(), sleutel.encode('utf-8', 'replace')))
    if not eigen:                                      # weg na een herstart, of een vreemde sleutel: altijd een nieuwe boot
        s = S.zoek_boot(code, True) if sleutel and not s else None
        s = s or S.nieuwe_sessie()
        s.sleutel, s.hersteld = sleutel or secrets.token_urlsafe(24), False
    nu = time.time()
    S.leg_stil(s, True)
    s.naar, s.over = S.SPELLEN[spel], None
    avond.neem_op(s, d.get('avond'))
    if s.naar:
        S.tekenvijver.bij(s)
    s.toegang = {k: t for k, t in s.toegang.items() if t['tot'] > nu} if len(s.toegang) < 1000 else {}
    links = []
    for x in lijst:
        p = s.spelers.get(x['id']) if eigen and isinstance(x.get('id'), str) else None
        if p:
            p.gezien = nu
            if x.get('host') is True and not p.kijker:
                s.host = p.id
        links.append(_link(s, basis, wie=p.id if p else None, naam=str(x.get('naam') or '')[:16], host=x.get('host') is True and not p, avond=str(x.get('avond') or '')[:60]))
    return {'links': links, 'scherm': _link(s, basis, wie=None, naam='', host=False, kijker=True)}


def tekeningen(d, adres):
    """De tekeningen van een boot die net terugkwam."""
    druk(adres)
    sleutel = d.get('sleutel')
    if isinstance(sleutel, str) and 16 <= len(sleutel) <= 200:
        for s in S.SESSIES.values():
            if s.sleutel and hmac.compare_digest(s.sleutel.encode(), sleutel.encode('utf-8', 'replace')):
                avond.neem_tek(s, d)
    return {}


def _link(s, basis, **wat):
    t = secrets.token_urlsafe(18)
    s.toegang[t] = {'tot': time.time() + GELDIG, 'kijker': False, **wat}
    return f'{basis}/?s={s.code}#o={t}'


def stap_in(s, d):
    """Een toestel opent zijn eigen link. Nog eens openen geeft dezelfde plaats, geen tweede speler."""
    t = s.toegang.get(str(d.get('o')))
    if not t or t['tot'] < time.time():
        raise S.Fout('Deze link werkt niet meer. Scan de QR-code of typ de code van de boot.')
    p = s.spelers.get(t['wie']) if t['wie'] else None
    if t['wie'] and not p and t['wie'] in s.weg:
        raise S.Fout(s.weg[t['wie']], weg=True)
    toestel = str(d.get('toestel') or '')[:40]
    if t['kijker'] and toestel:                        # een toestel dat hier al aan boord was, krijgt zijn plaats terug: eerst als groot scherm, anders als speler
        p = next((q for q in sorted(s.spelers.values(), key=lambda q: not q.kijker) if q.toestel == toestel), None)
    if not p:
        prof = str(d.get('profiel'))
        s.bekend.add(prof)                             # de host nam deze speler mee, dus ook op een boot die op slot is
        s.deur(prof, toestel)
        aan_boord = any(q.prof == prof for q in s.spelers.values())      # zelfde account: de naam blijft zoals ze was
        naam = None if aan_boord else S.PROFIELEN.get(prof, {}).get('naam') or t['naam']      # namen van de andere server zijn soms ingekort
        p = s.erbij('Groot scherm' if t['kijker'] else naam, d.get('dier'), prof, t['kijker'])
        p.toestel = toestel
        s.bekend |= {x for x in (p.prof, toestel) if x}
        if t['host']:
            s.host = p.id
        t.update(wie=None if t['kijker'] else p.id, host=False)
    if t.get('avond') and not p.kijker:
        s.avond.hernoem(t['avond'], avond.sleutel(p))
    p.gezien = time.time()
    return p
