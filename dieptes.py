"""Diepere wateren: na het Vijverpad duikt een speler onder naar vijf nieuwe paden. Hier staan ook de opdrachten waarmee een poppetje van goud wordt.
De server stuurt GEGEVENS mee met de pagina, zodat alles maar op een plaats staat."""

# Per diepte: naam, wereld, drie poppetjes, drie items en de opdrachten [wat, doel, stappen]. Elke diepte is iets zwaarder dan de vorige.
DIEPTES = [
    {'naam': 'Rivier', 'lid': 'de Rivier', 'wereld': 'rivier', 'dieren': ['otter', 'bever', 'ijsvogel'], 'streken': ['Bosbeek', 'Watermolen', 'Waterval'],
     'opdr': [['rondes', 8, 2], ['rondes', 20, 3], ['woorden', 150, 3], ['lang', 30, 3], ['uniek', 40, 3], ['winst', 3, 3], ['punten', 220, 3], ['zeven', 2, 4], ['met:r', 50, 3], ['spel:ketting', 3, 3], ['dubbel', 25, 2]]},
    {'naam': 'Zee', 'lid': 'de Zee', 'wereld': 'zee', 'dieren': ['dolfijn', 'heremiet', 'zeepaardje'], 'streken': ['Haven', 'Zandbank', 'Open zee'],
     'opdr': [['rondes', 10, 2], ['rondes', 24, 3], ['woorden', 180, 3], ['lang', 36, 3], ['uniek', 48, 3], ['winst', 4, 3], ['punten', 270, 3], ['zeven', 3, 4], ['met:z', 6, 3], ['spel:omgekeerd', 4, 3], ['kort', 80, 2]]},
    {'naam': 'Koraalrif', 'lid': 'het Koraalrif', 'wereld': 'koraal', 'dieren': ['octopus', 'clownvis', 'zeeschildpad'], 'streken': ['Wiertuin', 'Koraalstad', 'Schelpengrot'],
     'opdr': [['rondes', 12, 2], ['rondes', 28, 3], ['woorden', 220, 3], ['lang', 45, 3], ['uniek', 58, 3], ['winst', 5, 3], ['punten', 330, 3], ['zeven', 4, 4], ['met:k', 40, 3], ['spel:kans', 5, 3], ['dubbel', 40, 2]]},
    {'naam': 'Diepzee', 'lid': 'de Diepzee', 'wereld': 'diepzee', 'dieren': ['lantaarnvis', 'kwal', 'reuzeninktvis'], 'streken': ['Schemerzone', 'Scheepswrak', 'De trog'],
     'opdr': [['rondes', 14, 2], ['rondes', 32, 3], ['woorden', 260, 3], ['lang', 54, 3], ['uniek', 70, 3], ['winst', 6, 3], ['punten', 400, 3], ['zeven', 5, 4], ['met:d', 60, 3], ['spel:rik', 5, 3], ['kort', 120, 2]]},
    {'naam': 'Atlantis', 'lid': 'Atlantis', 'wereld': 'atlantis', 'dieren': ['zeedraak', 'zeemeermin', 'goudenrik'], 'streken': ['Zuilenlaan', 'Paleistuin', 'Troonzaal'],
     'opdr': [['rondes', 16, 2], ['rondes', 38, 3], ['woorden', 300, 3], ['lang', 65, 3], ['uniek', 85, 3], ['winst', 8, 3], ['punten', 480, 3], ['zeven', 7, 4], ['met:a', 80, 3], ['spel:veiling', 5, 3], ['dubbel', 60, 2]]}]
PAD = [[4, 'wereld'], [9, 'item'], [15, 'dier'], [24, 'item'], [32, 'dier'], [44, 'item'], [60, 'dier']]
EINDE, EERSTE = PAD[-1][0], 90                          # stappen tot het einde van een diepte, en van het gewone Vijverpad
WERELDEN = [d['wereld'] for d in DIEPTES]
DIEREN = {'otter': 'Otter', 'bever': 'Bever', 'ijsvogel': 'IJsvogel', 'dolfijn': 'Dolfijn', 'heremiet': 'Heremietkreeft', 'zeepaardje': 'Zeepaardje', 'octopus': 'Octopus',
          'clownvis': 'Clownvis', 'zeeschildpad': 'Zeeschildpad', 'lantaarnvis': 'Lantaarnvis', 'kwal': 'Kwal', 'reuzeninktvis': 'Reuzeninktvis', 'zeedraak': 'Zeedraak',
          'zeemeermin': 'Zeemeermin', 'goudenrik': 'Gouden Rik'}
ITEMS = {'d1h': ['hoed', 'Bevermuts', 'diep'], 'd1s': ['spoor', 'Stroomversnelling', 'diep'], 'd1t': ['titel', 'Rivierrat', 'diep'],
         'd2h': ['hoed', 'Zeilbootje', 'diep'], 'd2s': ['spoor', 'Ankers', 'diep'], 'd2t': ['titel', 'Zeebonk', 'diep'],
         'd3h': ['hoed', 'Koraalkroon', 'diep'], 'd3s': ['spoor', 'Zeesterren', 'diep'], 'd3t': ['titel', 'Rifridder', 'diep'],
         'd4h': ['hoed', 'Duikhelm', 'diep'], 'd4s': ['spoor', 'Lichtpuntjes', 'diep'], 'd4t': ['titel', 'Diepduiker', 'diep'],
         'd5h': ['hoed', 'Drietandkroon', 'diep'], 'd5s': ['spoor', 'Parels', 'diep'], 'd5t': ['titel', 'Heerser van Atlantis', 'diep']}

TEKST = {'rondes': 'Speel {} rondes', 'woorden': 'Vind {} woorden', 'lang': 'Vind {} woorden van 5 letters of meer', 'zes': 'Vind {} woorden van 6 letters of meer',
         'zeven': 'Vind {} woorden van 7 letters of meer', 'kort': 'Vind {} woorden van 3 letters', 'uniek': 'Vind {} woorden die niemand anders heeft',
         'winst': 'Win {} rondes tegen anderen', 'punten': 'Verdien {} punten met woorden', 'dubbel': 'Vind {} woorden met twee dezelfde letters na elkaar',
         'met': 'Vind {} woorden met een {}', 'begin': 'Vind {} woorden die beginnen met een {}', 'spel': 'Speel {} rondes {}'}

# Elk poppetje: 25 rondes ermee spelen, woorden met zijn eigen beginletter, en twee opdrachten die bij hem passen
DOEL = {'woorden': 200, 'lang': 40, 'zes': 15, 'zeven': 3, 'kort': 100, 'uniek': 60, 'winst': 5, 'punten': 300, 'dubbel': 30}
LETTER = {'r': 25, 'e': 25, 'd': 18, 'k': 15, 'l': 15, 's': 12, 'o': 12, 'b': 10, 'p': 10, 'g': 10, 'v': 8, 'i': 6, 'h': 6, 'z': 3, 'u': 2}
EIGEN = {'eend': 'e woorden kort', 'kikker': 'k kort winst', 'vis': 'v uniek woorden', 'slak': 's lang punten', 'schildpad': 's zes woorden', 'zwaan': 'z uniek lang',
         'vos': 'v winst uniek', 'uil': 'u zeven lang', 'egel': 'e dubbel kort', 'krab': 'k dubbel winst', 'inktvis': 'i punten uniek', 'pinguin': 'p kort punten', 'beer': 'b zes winst',
         'bij': 'b woorden dubbel', 'kat': 'k uniek kort', 'draak': 'd zeven winst', 'robot': 'r punten dubbel', 'spook': 's uniek zeven',
         'otter': 'o woorden winst', 'bever': 'b dubbel lang', 'ijsvogel': 'i kort uniek', 'dolfijn': 'd punten winst', 'heremiet': 'h dubbel uniek', 'zeepaardje': 'z lang winst',
         'octopus': 'o woorden punten', 'clownvis': 'k kort zes', 'zeeschildpad': 's zes punten', 'lantaarnvis': 'l uniek zes', 'kwal': 'k dubbel woorden', 'reuzeninktvis': 'r zeven punten',
         'zeedraak': 'z zeven woorden', 'zeemeermin': 'z zes uniek', 'goudenrik': 'g zeven zes'}
GOUD = {d: [['rondes', 25], ['begin:' + x[0], LETTER[x[0]]], *([w, DOEL[w]] for w in x[1:])] for d, x in ((d, x.split()) for d, x in EIGEN.items())}

GEGEVENS = {'dieptes': DIEPTES, 'pad': PAD, 'eerste': EERSTE, 'dieren': DIEREN, 'items': ITEMS, 'goud': GOUD, 'tekst': TEKST}


def meet(wat, w, uniek, won, spel, punten):
    """Hoeveel een ronde bijdraagt aan een opdracht. w: de gevonden woorden."""
    soort, _, x = wat.partition(':')
    return {'rondes': 1, 'woorden': len(w), 'uniek': uniek, 'winst': int(won), 'punten': punten, 'spel': int(spel == x), 'met': sum(x in q for q in w), 'begin': sum(q[0] == x for q in w),
            'kort': sum(len(q) == 3 for q in w), 'lang': sum(len(q) > 4 for q in w), 'zes': sum(len(q) > 5 for q in w), 'zeven': sum(len(q) > 6 for q in w),
            'dubbel': sum(any(a == b for a, b in zip(q, q[1:])) for q in w)}[soort]


def stap(v):
    """Stappen op het pad waar de speler nu zwemt. Het totaal blijft in schelpen staan."""
    return v['schelpen'] - v['basis']


def mag_duiken(v):
    return v['diep'] < len(DIEPTES) and stap(v) >= (EINDE if v['diep'] else EERSTE)


def duik(v):
    v.update(diep=v['diep'] + 1, basis=v['schelpen'], dclaim=[], dtel=[0] * len(DIEPTES[v['diep']]['opdr']))


def embleem(v):
    """0 = nog niet gedoken, 1 tot 5 = diepte, 6 = Atlantis uitgezwommen."""
    return v['diep'] + (v['diep'] == len(DIEPTES) and stap(v) >= EINDE)


def tel_ronde(v, dier, *ronde):
    """Telt een ronde mee voor de opdrachten van deze diepte en van het poppetje. Geeft de gehaalde opdrachten en of het poppetje goud werd."""
    klaar, goud = [], False
    if v['diep']:
        for i, (wat, doel, st) in enumerate(DIEPTES[v['diep'] - 1]['opdr']):
            oud = v['dtel'][i]
            v['dtel'][i] = min(doel, oud + meet(wat, *ronde))
            if oud < doel == v['dtel'][i]:
                klaar.append((wat, doel, st))
    if dier in GOUD and dier not in v['goud']:
        n = v['pop'].setdefault(dier, [0] * len(GOUD[dier]))
        for i, (wat, doel) in enumerate(GOUD[dier]):
            n[i] = min(doel, n[i] + meet(wat, *ronde))
        if all(a >= doel for a, (_, doel) in zip(n, GOUD[dier])):
            v['goud'].append(dier)
            del v['pop'][dier]
            goud = True
    return klaar, goud


def tekst(wat, doel, spelnaam):
    soort, _, x = wat.partition(':')
    return TEKST[soort].format(doel, spelnaam.get(x, x.upper()))


def beloningen(v):
    """Wat er op het pad van deze diepte nu vrijkomt: (soort, id)."""
    if not v['diep']:
        return []
    d, uit = DIEPTES[v['diep'] - 1], []
    for plaats, wat in PAD:
        nr = sum(w == wat and p < plaats for p, w in PAD)
        if plaats not in v['dclaim'] and stap(v) >= plaats:
            v['dclaim'].append(plaats)
            uit.append((wat, d['wereld'] if wat == 'wereld' else d['dieren'][nr] if wat == 'dier' else f"d{v['diep']}{'hst'[nr]}"))
    return uit
