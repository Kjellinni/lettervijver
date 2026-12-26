"""Levels van Tekenvijver: xp voor goed raden en goed tekenen, en om de 5 levels iets om te dragen.

Dit staat los van de andere spellen: het raakt enkel het vakje tv van een profiel, en de beloningen zijn enkel in Tekenvijver te zien.
  xp    alles wat je ooit verdiende. Daalt nooit, ook niet als Lettervijver opnieuw begint.
  hoed  welke hoed je hier draagt. None: gewoon je kledij van Lettervijver.
  ding  welk tekengerief naast je staat, of None
De tekeningen en namen van de beloningen staan in tekenlevels.js, met dezelfde sleutels.
"""
PUNTEN = {'raad': ('Woorden geraden', 15), 'eerst': ('Als eerste geraden', 5), 'teken': ('Goed getekend', 30), 'bedacht': ('Jouw woord geraden', 5),
          'win': ('Gewonnen', 25), 'mee': ('Meegespeeld', 10), 'penseel': ('Gouden Penseel', 25)}      # teken: zoveel als iedereen het vond, anders een deel
HOEDEN = ('baret', 'verfpot', 'potloodpunt', 'krantenhoed', 'inktvis', 'potlodenkroon', 'schetsboek', 'palethoed', 'lampje', 'penselenkroon')
DINGEN = ('krijt', 'gom', 'penseel', 'potlood', 'palet', 'inktpot', 'verfroller', 'spuitbus', 'ezel', 'toverpenseel')
KLEUREN = 10                                           # na level 100 komt het tekengerief telkens terug in een nieuwe kleur
STAP, LAATSTE = 5, 20 + len(DINGEN) * KLEUREN


def nodig(l):
    """Xp om van level l naar het volgende te gaan: eerst snel, daarna altijd 200."""
    return min(200, 90 + 10 * l)


def niveau(xp):
    l = 1
    while l < 11 and xp >= nodig(l):
        xp, l = xp - nodig(l), l + 1
    if l == 11:
        l, xp = l + xp // 200, xp % 200
    return {'l': l, 'xp': xp, 'nodig': nodig(l)}


def beloning(n):
    """De zoveelste beloning, 1 komt op level 5: [soort, sleutel, level]. Om de beurt een hoed en tekengerief."""
    if n <= 20:
        soort, sleutel = ('hoed', HOEDEN[n // 2]) if n % 2 else ('ding', DINGEN[n // 2 - 1])
    else:
        soort, sleutel = 'ding', f'{DINGEN[(n - 21) % len(DINGEN)]}{(n - 21) // len(DINGEN) + 1}'
    return [soort, sleutel, n * STAP]


def tussen(van, tot):
    """Wat je krijgt na level van, tot en met level tot."""
    return [beloning(n) for n in range(van // STAP + 1, min(tot // STAP, LAATSTE) + 1)]


def tv(v):
    return v['tv'] or {'xp': 0, 'hoed': None, 'ding': None}


def level(v):
    return niveau(tv(v)['xp'])['l']


def stand(v):
    n = niveau(tv(v)['xp'])
    k = n['l'] // STAP + 1
    return {**n, 'hoed': tv(v)['hoed'], 'ding': tv(v)['ding'], 'volgend': beloning(k) if k <= LAATSTE else None}


def kast(v):
    return {**stand(v), 'heeft': tussen(0, level(v))}


def draag(v, soort, sleutel):
    """Zet iets op of doet het af. Geeft False als je dat nog niet verdiende."""
    if soort not in ('hoed', 'ding') or sleutel is not None and [soort, sleutel] not in [b[:2] for b in tussen(0, level(v))]:
        return False
    v['tv'] = {**tv(v), soort: sleutel}
    return True


def verdien(v, xp):
    v['tv'] = {**tv(v), 'xp': tv(v)['xp'] + xp}


def beste(nieuw, oud):
    """Twee kopieen van hetzelfde account: de kledij van de nieuwste, en xp gaat nooit achteruit."""
    if not nieuw or not oud:
        return nieuw or oud
    return {**nieuw, 'xp': max(nieuw['xp'], oud['xp'])}
