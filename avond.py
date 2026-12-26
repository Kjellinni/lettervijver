"""De avondstand: punten voor één avond over Lettervijver, Tekenvijver en Stille Waters samen. Geeft nooit xp, stappen of beloningen.

Elk uitgespeeld spel is een potje en geeft 2 tot 10 punten. Per spel tellen enkel je beste 3 potjes, zodat geen enkel spel doorweegt.
De stand reist mee met de boot, in het veld avond van /api/overstap. Stille Waters doet hetzelfde in lib/avond.js:
  {id, t, wie: [[sleutel, naam], ...], potjes: [[id, spel, [[plaats in wie, punten], ...]], ...]}
De sleutel van een speler is hier het openbare nummer van zijn profiel. id en t wijzigen als de host een nieuwe avond begint.
"""
import secrets, time

S = None                                               # de spelserver, gekoppeld in server.py
SPEL = ('lettervijver', 'tekenvijver', 'stillewaters')
BESTE, MIN, MAX, POTJES, MENSEN = 3, 2, 10, 60, 150


class Avond:
    def __init__(self):
        self.id, self.t = secrets.token_hex(6), time.time()
        self.namen, self.potjes = {}, []               # sleutel: naam, en {id, spel, pt: {sleutel: punten}}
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
    return {'id': a.id, 't': a.t, 'wie': [[k, n] for k, n in a.namen.items()], 'potjes': [[x['id'], x['spel'], [[wie[k], n] for k, n in x['pt'].items()]] for x in a.potjes]}


def lees(d):
    """Een meegereisde stand, of None als er iets niet klopt: dan reist de boot gewoon zonder."""
    def tekst(x, n):
        if not isinstance(x, str) or not 0 < len(x) <= n or not x.isprintable():
            raise ValueError
        return x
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
        return a
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def neem_op(s, d):
    """De boot komt terug: voeg toe wat ginds gespeeld is. Een nieuwere avond vervangt de oude."""
    a, b = s.avond, lees(d)
    if not b:
        return
    if a.id != b.id:
        if not a.potjes or b.t > a.t:
            s.avond = b
        return
    heb = {x['id'] for x in a.potjes}
    nieuw = [x for x in b.potjes if x['id'] not in heb]
    if nieuw:
        a.potjes, a.klaar = [*a.potjes, *nieuw][-POTJES:], None
    a.namen = {**b.namen, **a.namen}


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
    return {'v': f"{s.avond.id}.{potjes[-1]['id']}.{len(potjes)}", 'klaar': s.avond.klaar, 'top': top[:3], 'meer': max(0, len(top) - 3), 'tot': rij[0]['tot'], 'ik': [ik['plek'], ik['tot']] if ik else None}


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
    return {'rij': stand(s), 'n': [sum(x['spel'] == g for x in potjes) for g in SPEL], 'laatst': potjes[-1]['spel'] if potjes else None, 'merk': merk(s, p)}
