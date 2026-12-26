"""De avondstand: punten voor één avond over Lettervijver, Tekenvijver en Stille Waters samen. Geeft nooit xp, stappen of beloningen.

Elk uitgespeeld spel is een potje en geeft 2 tot 10 punten. Per spel tellen enkel je beste 3 potjes, zodat geen enkel spel doorweegt.
De stand reist mee met de boot, in het veld avond van /api/overstap. Stille Waters doet hetzelfde in lib/avond.js:
  {id, t, wie: [[sleutel, naam], ...], potjes: [[id, spel, [[plaats in wie, punten], ...]], ...], snoeken: [[potje, plaats in wie, kikkers opgehapt, gewonnen, nooit gepakt], ...]}
De sleutel van een speler is hier het openbare nummer van zijn profiel. id en t wijzigen als de host een nieuwe avond begint.

De tekeningen van de avond (galerij.js) horen er ook bij. Ze zijn te groot voor de overstap zelf en reizen er vlak na, via /api/tekeningen:
  [id, sleutel van de tekenaar, naam, woord, juist geraden, aantal raders, opdrachten als tekst, [sleutels van wie erom lachte]]
Sluit de host de avond af, dan maakt elk toestel een foto (verslag.js) met de winnaar, de gekste tekening en de beste Snoek.
"""
import json, secrets, time

S = None                                               # de spelserver, gekoppeld in server.py
SPEL = ('lettervijver', 'tekenvijver', 'stillewaters')
BESTE, MIN, MAX, POTJES, MENSEN = 3, 2, 10, 60, 150
TEKENINGEN, TEKENS, PER_BLAD, SNOEKEN = 120, 1500000, 90000, 180      # hoogstens zoveel tekeningen, tekens samen en per tekening, zodat een avond nooit de server vult


class Avond:
    def __init__(self):
        self.id, self.t = secrets.token_hex(6), time.time()
        self.namen, self.potjes = {}, []               # sleutel: naam, en {id, spel, pt: {sleutel: punten}}
        self.tek, self.snoeken = [], []                # tekeningen, en [potje, sleutel, opgehapt, gewonnen, nooit gepakt] uit Stille Waters
        self.klaar = None                              # merkteken zolang de winnaar van de avond in beeld staat
        self.net = None                                # potje van Lettervijver waarvan de onthulling nog kan lopen

    def bij(self, spel, pt):
        self.potjes = [*self.potjes, {'id': secrets.token_hex(4), 'spel': spel, 'pt': pt}][-POTJES:]
        self.klaar = None

    def hernoem(self, oud, nieuw):
        """Wie in Stille Waters instapte en hier pas een account krijgt, houdt zijn punten."""
        if oud == nieuw or oud not in self.namen:
            return
        self.namen.setdefault(nieuw, self.namen.pop(oud))
        for x in self.potjes:
            if oud in x['pt']:
                x['pt'][nieuw] = max(x['pt'].pop(oud), x['pt'].get(nieuw, 0))
        for x in self.snoeken:
            x[1] = nieuw if x[1] == oud else x[1]
        for x in self.tek:
            x['wie'] = nieuw if x['wie'] == oud else x['wie']
            if oud in x['lach']:
                x['lach'] = x['lach'] - {oud} | {nieuw}


def sleutel(p):
    return S.PROFIELEN[p.prof]['id']


def verdeel(scores):
    """Van scores naar punten: de beste krijgt 10, de laatste 2, de rest zit daar gelijk tussen. Gelijke scores delen."""
    n = len(scores) - 1
    return [int(MIN + (MAX - MIN) * (sum(y < x for y in scores) + (scores.count(x) - 1) / 2) / n + .5) for x in scores]


def tel(s, spel, lijst):
    """Een uitgespeeld spel, met lijst: [(speler, score), ...]. Zonder tegenstander of zonder punten telt het niet."""
    if len(lijst) < 2 or not any(x > 0 for _, x in lijst):
        return
    s.avond.bij(spel, {sleutel(p): pt for (p, _), pt in zip(lijst, verdeel([x for _, x in lijst]))})
    s.avond.namen.update((sleutel(p), p.naam) for p, _ in lijst)
    s.avond.net = s.avond.potjes[-1]['id'] if spel == 'lettervijver' else None


# ---- Meereizen met de boot ----
def pak(a):
    wie = {k: i for i, k in enumerate(a.namen)}
    return {'id': a.id, 't': a.t, 'wie': [[k, n] for k, n in a.namen.items()], 'potjes': [[x['id'], x['spel'], [[wie[k], n] for k, n in x['pt'].items()]] for x in a.potjes],
            **({'snoeken': [[i, wie[k], *r] for i, k, *r in a.snoeken if k in wie]} if a.snoeken else {})}


def tekst(x, n):
    if not isinstance(x, str) or not 0 < len(x) <= n or not x.isprintable():
        raise ValueError
    return x


def lees(d):
    """Een meegereisde stand, of None als er iets niet klopt: dan reist de boot gewoon zonder."""
    try:
        a = Avond()
        a.id, a.t = tekst(d['id'], 40), min(time.time(), float(d['t']))
        if len(d['wie']) > MENSEN or len(d['potjes']) > POTJES or a.t != a.t:
            return None
        wie = [tekst(k, 60) for k, _ in d['wie']]
        a.namen = {k: tekst(n, 20) for k, (_, n) in zip(wie, d['wie'])}
        for i, spel, pt in d['potjes']:
            if spel not in SPEL or not all(type(j) is int and 0 <= j < len(wie) and type(n) is int and 0 <= n <= MAX for j, n in pt):
                return None
            a.potjes.append({'id': tekst(i, 40), 'spel': spel, 'pt': {wie[j]: n for j, n in pt}})
        for i, j, hap, won, vrij in d.get('snoeken', [])[-SNOEKEN:]:
            if not all(type(n) is int for n in (j, hap, won, vrij)) or not 0 <= j < len(wie) or not 0 <= hap <= 99:
                return None
            a.snoeken.append([tekst(i, 40), wie[j], hap, int(won > 0), int(vrij > 0)])
        return a
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def neem_op(s, d):
    """De boot komt terug: voeg toe wat ginds gespeeld is. Een nieuwere avond vervangt de oude."""
    a, b = s.avond, lees(d)
    if not b:
        return
    if a.id != b.id:
        if not (a.potjes or a.tek) or b.t > a.t:
            s.avond = b
        return
    heb = {x['id'] for x in a.potjes}
    nieuw = [x for x in b.potjes if x['id'] not in heb]
    if nieuw:
        a.potjes, a.klaar = [*a.potjes, *nieuw][-POTJES:], None
    a.namen = {**b.namen, **a.namen}
    al = {(x[0], x[1]) for x in a.snoeken}
    a.snoeken = [*a.snoeken, *(x for x in b.snoeken if (x[0], x[1]) not in al)][-SNOEKEN:]


# ---- De tekeningen van de avond ----
def teken_bij(s, p, woord, goed, van, ops):
    """Een afgewerkte tekening uit Tekenvijver. van: hoeveel mensen konden raden, of 0 als de tekening werd afgebroken."""
    x = {'id': secrets.token_hex(5), 'wie': sleutel(p), 'naam': p.naam, 'woord': woord, 'goed': goed, 'van': van, 'ops': ops, 'lach': set()}
    zet_tek(s.avond, [x])
    return x['id']


def zet_tek(a, nieuw):
    heb = {x['id']: x for x in a.tek}
    for x in nieuw:
        if x['id'] in heb:
            heb[x['id']]['lach'] |= x['lach']
        elif len(x['ops']) <= PER_BLAD:
            a.tek.append(x)
    while len(a.tek) > TEKENINGEN or sum(len(x['ops']) for x in a.tek) > TEKENS:      # vol: eerst de oudste weg waar niemand om lachte
        a.tek.remove(next((x for x in a.tek if not x['lach']), a.tek[0]))


def pak_tek(a):
    return [[x['id'], x['wie'], x['naam'], x['woord'], x['goed'], x['van'], x['ops'], sorted(x['lach'])] for x in a.tek]


def goede_ops(t):
    """Enkel echte opdrachten, want deze tekst gaat naar elk toestel."""
    ops = json.loads(t)
    return isinstance(ops, list) and all(isinstance(o, list) and o and (o in (['u'], ['w']) or o[0] == 'l' and len(o) == 3 and all(type(n) is int for n in o[1:]) and 0 <= o[1] < S.tekenvijver.KLEUREN and 0 <= o[2] < len(S.tekenvijver.DIKTES)
                                         or len(o) % 2 == 0 and all(type(n) is int and 0 <= n <= 1000 for n in o)) for o in ops)


def neem_tek(s, d):
    """De tekeningen komen terug van de andere server. Bij een andere avond of iets vreemds: niets."""
    if d.get('avond') != s.avond.id:
        return
    try:
        uit = []
        for i, wie, naam, woord, goed, van, ops, lach in d['tekeningen'][:TEKENINGEN]:
            if not (type(goed) is int and type(van) is int and 0 <= goed <= 200 and 0 <= van <= 200 and len(ops) <= PER_BLAD and len(lach) <= MENSEN and goede_ops(ops)):
                return
            uit.append({'id': tekst(i, 40), 'wie': tekst(wie, 60), 'naam': tekst(naam, 20), 'woord': tekst(woord, 80), 'goed': goed, 'van': van, 'ops': ops, 'lach': {tekst(k, 60) for k in lach}})
        heb = {x['id'] for x in s.avond.tek}           # wat hier nog ligt, is het juiste: iemand kan zijn lach intussen hebben ingetrokken
        s.avond.tek = [x for x in uit if x['id'] not in heb] + s.avond.tek
        zet_tek(s.avond, [])
    except (KeyError, TypeError, ValueError, RecursionError):
        return


def gekste(tek):
    """De tekening waar het meest om gelachen is. Lachte niemand, dan die welke het minst geraden werd. Dezelfde keuze als in lib/avond.js van Stille Waters."""
    kan = [x for x in tek if x['lach']] or [x for x in tek if x['van']]
    return max(enumerate(kan), key=lambda t: (len(t[1]['lach']), -t[1]['goed'] / max(1, t[1]['van']), t[0]))[1] if kan else None


def beste_snoek(snoeken):
    """Meeste kikkers opgehapt in een spel. Bij gelijke stand telt winnen, en daarna nooit gepakt worden."""
    kan = [x for x in snoeken if x[2] or x[3]]
    return max(kan, key=lambda x: x[2:]) if kan else None


def verslag(s):
    uit, a = {}, s.avond
    t, z = gekste(a.tek), beste_snoek(a.snoeken)
    if t:
        uit['tekening'] = {**{k: t[k] for k in ('naam', 'woord', 'goed', 'van', 'ops')}, 'n': len(t['lach'])}
    if z:
        p = next((p for p in s.spelers.values() if not p.kijker and sleutel(p) == z[1]), None)
        uit['snoek'] = {'naam': p.naam if p else a.namen.get(z[1], 'Speler'), 'wie': p.id if p else None, 'hap': z[2], 'won': z[3], 'vrij': z[4]}
    return uit


def lachers(tek, ik):
    return {x['id']: [len(x['lach']), ik in x['lach']] for x in tek}


def doe_tek(actie, s, p, d):
    """galerij: alle tekeningen, met de lijnen enkel van wat het toestel nog niet heeft. lach: lachen om een tekening, of toch niet."""
    ik, tek = None if p.kijker else sleutel(p), s.avond.tek
    if actie == 'lach':
        x = next((x for x in tek if x['id'] == d.get('wat')), None)
        if x and ik and x['wie'] != ik:
            x['lach'] = x['lach'] | {ik} if d.get('aan') is True else x['lach'] - {ik}
        return {'lach': lachers(tek, ik)}
    heb = set(h for h in d['heb'] if isinstance(h, str)) if isinstance(d.get('heb'), list) else set()
    return {'avond': s.avond.id, 'lijst': [{**{k: x[k] for k in ('id', 'naam', 'woord', 'goed', 'van', *(() if x['id'] in heb else ('ops',)))}, 'eigen': x['wie'] == ik} for x in tek], 'lach': lachers(tek, ik)}


# ---- Wat spelers zien ----
def zichtbaar(s):
    """Tijdens de onthulling in Lettervijver zou de avondstand de winnaar al verklappen."""
    p = s.avond.potjes
    return p[:-1] if p and p[-1]['id'] == s.avond.net and not s.naar and s.onthult() else p


def stand(s):
    potjes, per = zichtbaar(s), {}
    for x in potjes:
        for k, n in x['pt'].items():
            per.setdefault(k, {g: [] for g in SPEL})[x['spel']].append(n)
    hier = {sleutel(p): p for p in s.spelers.values() if not p.kijker}
    rij = []
    for k, v in per.items():
        pt = [sum(sorted(v[g])[-BESTE:]) for g in SPEL]
        p = hier.get(k)
        rij.append({'naam': p.naam if p else s.avond.namen.get(k, 'Speler'), 'wie': p.id if p else None, 'pt': pt, 'tot': sum(pt), 'bij': potjes[-1]['pt'].get(k)})
    rij.sort(key=lambda x: (-x['tot'], x['naam'].lower()))
    for x in rij:
        x['plek'] = 1 + sum(y['tot'] > x['tot'] for y in rij)
    return rij


def merk(s, p):
    """Kort, want dit gaat elke seconde mee: genoeg om te weten of er iets nieuws is, en voor de regel op het eindscherm."""
    potjes = zichtbaar(s)
    if not potjes:
        return None
    rij = stand(s)
    ik = next((x for x in rij if x['wie'] == p.id), None)
    top = [x['naam'] for x in rij if x['plek'] == 1]
    gek = gekste(s.avond.tek) if s.avond.klaar else None      # staat de foto in beeld, dan verandert ze mee als er nog gelachen wordt
    return {'v': f"{s.avond.id}.{potjes[-1]['id']}.{len(potjes)}" + (f".{gek['id']}.{len(gek['lach'])}" if gek else ''), 'klaar': s.avond.klaar, 'top': top[:3], 'meer': max(0, len(top) - 3), 'tot': rij[0]['tot'], 'ik': [ik['plek'], ik['tot']] if ik else None}


def bezig(s):
    if s.naar:
        return bool(s.teken and s.teken.fase not in ('lobby', 'einde'))
    return s.fase in ('spel', 'wijs', 'veiling') or s.onthult()


def doe(actie, s, p):
    """avond: de stand opvragen. avondklaar, avondverder en avondnieuw zijn voor de host."""
    if actie != 'avond':
        if not (p.id == s.host or p.beheer):
            raise S.Fout('Alleen de host kan dit.')
        if bezig(s):
            raise S.Fout('Speel eerst dit spel uit.')
        if actie == 'avondklaar':
            if not s.avond.potjes:
                raise S.Fout('Er is nog geen spel uitgespeeld.')
            s.avond.klaar = s.avond.klaar or secrets.token_hex(4)
        elif actie == 'avondverder':
            s.avond.klaar = None
        else:
            s.avond = Avond()
    potjes = zichtbaar(s)
    return {**({'verslag': verslag(s)} if s.avond.klaar else {}), 'boot': s.naam, 'tek': len(s.avond.tek), 'rij': stand(s), 'n': [sum(x['spel'] == g for x in potjes) for g in SPEL], 'laatst': potjes[-1]['spel'] if potjes else None, 'merk': merk(s, p)}
