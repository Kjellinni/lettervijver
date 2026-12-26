"""Speelt een avond over drie spellen na:  python test_avond.py"""
import json, os, tempfile, time

os.environ['LV_SCORES'] = tempfile.mktemp()
import server as S
import avond as A
import overstap as O


def doe(actie, ik, **d):
    return S.verwerk(actie, {**ik, **d})


def mis(f, *a, **k):
    try:
        f(*a, **k)
    except S.Fout as e:
        return str(e)
    raise AssertionError('had geweigerd moeten worden')


def boot(n):
    code = S.verwerk('boot', {})['code']
    uit = []
    for i in range(n):
        j = S.verwerk('join', {'code': code, 'naam': f'Speler {i}', 'dier': 'eend', 'toestel': f't{code}{i}'})
        uit.append({'code': code, 'id': j['id'], 'token': j['token'], 'prof': j['profiel']})
    return S.SESSIES[code], uit


def letters(s, ik, scores):
    """Een spel Lettervijver van een ronde, met deze punten."""
    s.stem, s.inst['spel'], s.inst['rondes'] = None, 'klassiek', 1      # anders kiest een stemming soms een andere spelvorm
    doe('start', ik[0])
    for i, n in zip(ik, scores):
        s.spelers[i['id']].woorden = {f'woord{k}': 1 for k in range(n)}
    s.klaar()


rij = lambda s, ik: {x['naam']: x for x in doe('avond', ik[0])['rij']}

# De verdeling: altijd gemiddeld 6, gelijke scores delen
assert A.verdeel([30, 20, 10]) == [10, 6, 2] and A.verdeel([5, 1]) == [10, 2] and A.verdeel([4, 4]) == [6, 6]
assert A.verdeel([9, 9, 1]) == [8, 8, 2] and A.verdeel([50, 0, 0, 0, 0]) == [10, 5, 5, 5, 5]
print('ok  verdeling')

# Lettervijver: pas zichtbaar na de onthulling
s, ik = boot(3)
assert doe('stand', ik[0])['beeld']['avond'] is None and doe('avond', ik[0])['rij'] == []
voor = {i['prof']: dict(S.PROFIELEN[i['prof']]) for i in ik}
letters(s, ik, [5, 3, 0])
assert s.fase == 'einde' and s.onthult() and doe('stand', ik[1])['beeld']['avond'] is None and doe('avond', ik[1])['rij'] == []
s.onthul = 0
b = doe('stand', ik[1])['beeld']['avond']
assert b['top'] == ['Speler 0'] and b['tot'] == 10 and b['ik'] == [2, 6] and b['klaar'] is None
assert [x['tot'] for x in doe('avond', ik[0])['rij']] == [10, 6, 2]
# Hoogstens drie keer per spel, en elke keer is een nieuwe kans
for _ in range(4):
    letters(s, ik, [1, 4, 0])
    s.onthul = 0
r = rij(s, ik)
assert r['Speler 1']['pt'] == [30, 0, 0] and r['Speler 0']['pt'] == [22, 0, 0] and r['Speler 2']['tot'] == 6
# Halverwege gestopt telt niet, en een spel zonder punten ook niet
n = len(s.avond.potjes)
s.inst['rondes'] = 1
doe('start', ik[0])
s.spelers[ik[0]['id']].woorden = {'woord': 1}
doe('wissel', ik[0], spel='tekenvijver', stop=True)
assert len(s.avond.potjes) == n and not s.afgebroken
print('ok  lettervijver')

# Tekenvijver: enkel een spel dat helemaal uitgespeeld is
t = s.teken or S.tekenvijver.bij(s)
t.inst['lengte'] = 1
for stop in (True, False):
    doe('teken_start', ik[0])
    while t.fase not in ('einde', 'lobby'):
        doe('teken_verder', ik[0], nr=t.nr)
        t.punten = {ik[2]['id']: 8, ik[0]['id']: 3}
        if stop and t.nr == 2:
            doe('teken_stop', ik[0])
    assert len(s.avond.potjes) == n + (not stop), stop
r = rij(s, ik)
assert r['Speler 2']['pt'] == [6, 10, 0] and r['Speler 0']['pt'] == [22, 6, 0] and r['Speler 1']['pt'] == [30, 2, 0]
assert doe('teken_stand', ik[1])['beeld']['avond']['top'] == ['Speler 1']
print('ok  tekenvijver')

# Naar Stille Waters en terug
pak = A.pak(s.avond)
sl = [S.PROFIELEN[i['prof']]['id'] for i in ik]
ginds = {**pak, 'wie': [*pak['wie'], ['nieuw-1', 'Extra']], 'potjes': [*pak['potjes'], ['sw1', 'stillewaters', [[0, 3], [1, 9], [2, 9], [3, 9]]]]}
s.sleutel = 'k' * 20
vraag = {'spel': 'lettervijver', 'boot': s.code, 'sleutel': s.sleutel, 'avond': ginds,
         'spelers': [*({'id': i['id'], 'naam': 'x', 'host': i is ik[0], 'avond': k} for i, k in zip(ik, sl)), {'naam': 'Extra', 'avond': 'nieuw-1'}]}


def terug(v):
    O.VRAGEN.clear()
    links = O.ontvang(v, 'a', 'https://hier.test')['links']
    return [S.verwerk('instap', {'code': l.split('#')[0][-4:], 'o': l.split('#o=')[1], 'toestel': f'q{i}', 'profiel': ik[i]['prof'] if i < 3 else ''}) for i, l in enumerate(links)]


O.ontvang(vraag, 'a', 'https://hier.test')              # twee keer hetzelfde ontvangen telt maar een keer
j = terug(vraag)
r = rij(s, ik)
assert r['Speler 2']['pt'] == [6, 10, 9] and r['Speler 0']['pt'][2] == 3 and r['Extra']['tot'] == 9 and r['Extra']['wie'] in {x['id'] for x in j}
# Server herstart: de boot is weg, de punten komen mee terug
code = s.code
del S.SESSIES[code]
ik2 = [{'code': x['beeld']['code'], 'id': x['id'], 'token': x['token']} for x in terug(vraag)]
assert S.SESSIES[code] is not s
r2 = rij(S.SESSIES[code], ik2)
assert sorted((x['tot'], x['wie'] is not None) for x in r2.values()) == sorted((x['tot'], True) for x in r.values())
print('ok  heen en terug')

# Kapotte of vreemde gegevens houden de boot nooit tegen
s = S.SESSIES[code]
goed = len(s.avond.potjes)
for fout in (None, 5, [], {}, {**ginds, 'wie': 3}, {**ginds, 'wie': [['a']]}, {**ginds, 't': 'nan'}, {**ginds, 'potjes': [['z', 'schaken', []]]},
             {**ginds, 'potjes': [['z', 'tekenvijver', [[0, 999]]]]}, {**ginds, 'potjes': [['z', 'tekenvijver', [[99, 5]]]]}, {**ginds, 'potjes': [['z', 'tekenvijver', [[0, True]]]]}, {**ginds, 'wie': [['a', 'x' * 99]]},
             {**ginds, 'potjes': [['z', ['tekenvijver'], []]]}):
    assert len(O.ontvang({**vraag, 'avond': fout}, f'b{fout}'[:9], 'https://hier.test')['links']) == 4
    O.VRAGEN.clear()
    assert len(s.avond.potjes) == goed, fout
print('ok  rare gegevens')

# De avond afsluiten, verder spelen en opnieuw beginnen
assert 'host' in mis(doe, 'avondklaar', ik2[1])
doe('avondklaar', ik2[0])
k = doe('stand', ik2[2])['beeld']['avond']['klaar']
assert k and doe('avondklaar', ik2[0])['merk']['klaar'] == k
doe('avondverder', ik2[0])
assert doe('stand', ik2[2])['beeld']['avond']['klaar'] is None
doe('avondklaar', ik2[0])
letters(s, ik2[:3], [1, 2, 3])
assert 'uit' in mis(doe, 'avondklaar', ik2[0]) and s.avond.klaar is None
s.onthul = 0
oud = A.pak(s.avond)
doe('avondnieuw', ik2[0])
assert doe('stand', ik2[0])['beeld']['avond'] is None and 'nog geen' in mis(doe, 'avondklaar', ik2[0])
letters(s, ik2[:3], [1, 2, 3])
A.neem_op(s, oud)                                      # de oude avond komt niet terug
assert len(s.avond.potjes) == 1
A.neem_op(s, {**oud, 'id': 'later', 't': time.time()})      # maar een nieuwe die ginds begon wel
assert s.avond.id == 'later'
print('ok  afsluiten')

# De tekeningen van de avond, de gekste en de beste Snoek
s, ik = boot(3)
t = S.tekenvijver.bij(s)
s.naar, t.inst['lengte'] = S.tekenvijver.PAD, 1
doe('teken_start', ik[0])
while t.fase != 'einde':
    if t.fase == 'kies':
        t.kies(0)
        maker = next(i for i in ik if i['id'] == t.tekenaar)
        doe('teken_lijn', maker, nr=t.nr, van=0, ops=[['l', 1, 0], [10, 10, 500, 500], ['u'], ['l', 4, 2], [1, 2]])
        if t.nr == 2:                                  # een tekening wordt geraden, de andere niet
            for i in ik:
                doe('teken_gok', i, tekst=t.toonwoord())
        if t.fase == 'teken':
            t.klaar('tijd')
    else:
        t.volgende()
g = doe('galerij', ik[1])
assert len(g['lijst']) == 3 and all(A.goede_ops(x['ops']) for x in g['lijst']) and sum(x['eigen'] for x in g['lijst']) == 1
assert 'ops' not in doe('galerij', ik[1], heb=[x['id'] for x in g['lijst']])['lijst'][0]
assert A.gekste(s.avond.tek)['id'] == g['lijst'][2]['id'] and g['lijst'][1]['goed'] == 2      # niemand lachte: het minst geraden
mijn, ander = next(x for x in g['lijst'] if x['eigen'])['id'], g['lijst'][1]['id']
lacher = next(i for i in ik if not next(x for x in doe('galerij', i)['lijst'] if x['id'] == ander)['eigen'])
assert doe('lach', ik[1], wat=mijn, aan=True)['lach'][mijn] == [0, False]      # niet om je eigen tekening
assert doe('lach', lacher, wat=ander, aan=True)['lach'][ander] == [1, True] == doe('lach', lacher, wat=ander, aan=True)['lach'][ander]
assert A.gekste(s.avond.tek)['id'] == ander and doe('teken_stand', lacher)['beeld']['lach'][ander] == [1, True]
if 'verslag' in doe('avond', ik[0]):
    raise AssertionError('pas als de avond is afgesloten')
sl = [A.sleutel(p) for p in s.spelers.values()]
s.avond.namen.update((k, f'Speler {i}') for i, k in enumerate(sl))
heen = {**A.pak(s.avond), 'snoeken': []}
w = [k for k, _ in heen['wie']]
heen['snoeken'] = [['sw1', w.index(sl[0]), 2, 1, 1], ['sw2', w.index(sl[1]), 4, 0, 0], ['sw3', w.index(sl[2]), 4, 1, 0], ['sw4', w.index(sl[0]), 0, 0, 1]]
A.neem_op(s, heen)
A.neem_op(s, heen)
assert len(s.avond.snoeken) == 4 and A.pak(s.avond)['snoeken'] == heen['snoeken']
v = doe('avondklaar', ik[0])['verslag']
assert v['snoek'] == {'naam': 'Speler 2', 'wie': ik[2]['id'], 'hap': 4, 'won': 1, 'vrij': 0} and v['tekening']['n'] == 1
m = doe('avond', ik[0])['merk']['v']
doe('lach', lacher, wat=ander, aan=False)
assert doe('avond', ik[0])['merk']['v'] != m           # de foto verandert mee
doe('lach', lacher, wat=ander, aan=True)

# De tekeningen reizen naar een server die herstartte, en vreemde tekeningen komen er niet in
tek = json.loads(json.dumps(A.pak_tek(s.avond)))
nieuw = S.nieuwe_sessie()
nieuw.sleutel, nieuw.avond = 'z' * 20, A.lees(heen)
O.VRAGEN.clear()
stuur = lambda lijst, **k: O.tekeningen({'sleutel': 'z' * 20, 'avond': heen['id'], 'tekeningen': lijst, **k}, 'a')
for fout in ([[*tek[0][:6], '[["x"]]', []]], [[*tek[0][:6], '[[5000,1]]', []]], [[*tek[0][:6], '{', []]], [[*tek[0][:6], '["l"]', []]], [[*tek[0][:4], 'a', 1, '[]', []]], [[*tek[0][:6], [], []]], [[1]], 7, None):
    stuur(fout)
    assert not nieuw.avond.tek, fout
stuur(tek, avond='andere')
stuur(tek, sleutel='y' * 20)
assert not nieuw.avond.tek
O.VRAGEN.clear()
stuur(tek)
stuur(tek)
assert A.pak_tek(nieuw.avond) == tek
nieuw.avond.hernoem(sl[0], 'nieuw')
assert not any(sl[0] in (x['wie'], *x['lach']) for x in nieuw.avond.tek) and nieuw.avond.snoeken[0][1] == 'nieuw'
# Een volle galerij gooit eerst weg waar niemand om lachte
for i in range(A.TEKENINGEN + 5):
    A.teken_bij(s, s.spelers[ik[0]['id']], 'vis', 1, 2, '[]')
assert len(s.avond.tek) == A.TEKENINGEN and any(x['id'] == ander for x in s.avond.tek)
doe('avondnieuw', ik[0])
assert doe('galerij', ik[0])['lijst'] == []
print('ok  tekeningen en verslag')
print('Alles geslaagd')
