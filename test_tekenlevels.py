"""Xp, levels en beloningen van Tekenvijver:  python test_tekenlevels.py
Met TEST_DB=postgresql://... ook het bewaren. Alles in die testdatabase wordt gewist."""
import copy, os, re, tempfile, time

os.environ['LV_SCORES'] = tempfile.mktemp()
import server as S
import tekenlevels as L


def boot(n, tv=False):
    code = S.verwerk('boot', {})['code']
    ps = [S.verwerk('join', {'code': code, 'naam': f'S{i}', 'dier': 'eend', 'toestel': f't{i}', 'kijker': tv and i == n}) for i in range(n + tv)]
    ik = [{'code': code, 'id': p['id'], 'token': p['token'], 'prof': p['profiel']} for p in ps]
    S.verwerk('teken_open', ik[0])
    return S.SESSIES[code].teken, ik


def stand(i):
    return S.verwerk('teken_stand', i)['beeld']


def mis(actie, d):
    try:
        S.verwerk(actie, d)
    except S.Fout as e:
        return str(e)
    raise AssertionError(f'{actie} had geweigerd moeten worden')


def xp(i):
    return L.tv(S.PROFIELEN[i['prof']])['xp']


def teken(sp, ik, raadt, blad=True):
    """Een tekening: enkel wie in raadt zit, vindt het woord, in die volgorde."""
    t = next(i for i in ik if i['id'] == sp.tekenaar)
    S.verwerk('teken_kies', {**t, 'i': 0, 'nr': sp.nr})
    if blad:
        S.verwerk('teken_lijn', {**t, 'nr': sp.nr, 'van': 0, 'ops': [['l', 1, 1], [5, 5, 500, 500]]})
    sp.gokt = dict.fromkeys(sp.gokt, 0)                    # niet wachten tussen twee gokken
    for i in raadt(t):
        assert S.verwerk('teken_gok', {**i, 'tekst': sp.toonwoord()})['gok'] == 'goed'
    if sp.fase == 'teken':
        S.verwerk('teken_verder', {**ik[0], 'nr': sp.nr})
    S.verwerk('teken_verder', {**ik[0], 'nr': sp.nr})
    return t


# Levels
assert [L.niveau(x)['l'] for x in (0, 99, 100, 209, 210, 459, 460)] == [1, 1, 2, 2, 3, 4, 5]
vorig = 1
for x in range(0, 30000, 7):
    n = L.niveau(x)
    assert 0 <= n['xp'] < n['nodig'] <= 200 and n['l'] - vorig in (0, 1)
    vorig = n['l']
assert L.tussen(0, 4) == [] and L.tussen(4, 5) == [['hoed', 'baret', 5]] and [b[2] for b in L.tussen(5, 21)] == [10, 15, 20]
alle = L.tussen(0, 10**6)
assert len(alle) == L.LAATSTE == len({b[1] for b in alle}) and alle[-1][2] == 600 and alle[20][1] == 'krijt1'
with open(os.path.join(S.MAP, 'tekenlevels.js'), encoding='utf-8') as f:      # elke beloning heeft een tekening
    js = f.read()
assert tuple(re.findall(r'^  (\w+): \[', js.split('const TVDING')[0], re.M)) == L.HOEDEN
assert tuple(re.findall(r'^  (\w+): \[', js.split('const TVDING')[1], re.M)) == L.DINGEN
assert len(re.findall(r"\['\w+', '#\w+', '#\w+'\]", js.split('const TVKLEUR')[1])) == L.KLEUREN
print('ok  levels en beloningen')

# Een heel spel: xp komt pas op het einde
sp, ik = boot(3, tv=True)
spelers, tv = ik[:3], ik[3]
voor = {i['prof']: copy.deepcopy(S.PROFIELEN[i['prof']]) for i in spelers}
S.verwerk('teken_start', ik[0])
eerst = {i['id']: 0 for i in spelers}
for _ in range(3):
    def raadt(t):
        eerst[next(i for i in spelers if i is not t)['id']] += 1
        return [i for i in spelers if i is not t]
    assert not any(xp(i) for i in spelers) and 'oogst' not in stand(ik[0]) and 'level' not in stand(ik[0])
    teken(sp, spelers, raadt)
assert sp.fase == 'einde'
hoog = max(sp.punten.values())
for i in spelers:
    o, wint = stand(i)['oogst'], sp.punten[i['id']] == hoog
    rij = {r[0]: r[1:] for r in o['rijen']}
    assert rij['Woorden geraden'] == [2, 30] and rij['Goed getekend'] == [1, 30] and rij['Meegespeeld'] == [1, 10] and ('Gewonnen' in rij) == wint
    assert rij.get('Als eerste geraden', [0])[0] == eerst[i['id']]
    assert o['bij'] == xp(i) == 70 + 5 * eerst[i['id']] + 25 * wint == sum(r[2] for r in o['rijen']) and o['van'] == 1
assert 'oogst' not in stand(tv) and 'level' not in stand(tv) and 'kast' not in S.verwerk('teken_kast', tv)
assert dict(stand(tv)['hoger']) == {i['id']: 2 for i in spelers if xp(i) >= 100}
# Niets van een ander spel verandert
for i in spelers:
    v = S.PROFIELEN[i['prof']]
    assert {k for k in v if v[k] != voor[i['prof']][k]} == {'tv', 't'}
    met, tv_nu = S.profielbeeld(v, None), v['tv']
    v['tv'] = None
    assert {**S.profielbeeld(v, None), 'kaart': 0} == {**met, 'kaart': 0}
    v['tv'] = tv_nu
print('ok  xp op het einde')

# Gouden Penseel: pas als iedereen stemde, een keer, en daarna ligt het vast
blad = {g['wie']: g['nr'] for g in sp.galerij}
a, b, c = spelers
oud = [xp(i) for i in spelers]
S.verwerk('teken_hart', {**a, 'blad': blad[a['id']]})
assert not sp.harten                                   # niet voor jezelf
S.verwerk('teken_hart', {**a, 'blad': blad[c['id']]})
S.verwerk('teken_hart', {**a, 'blad': blad[b['id']]})
S.verwerk('teken_hart', {**c, 'blad': blad[b['id']]})
assert [xp(i) for i in spelers] == oud and not stand(a)['uitgereikt']
S.verwerk('teken_hart', {**b, 'blad': blad[a['id']]})
assert [xp(i) for i in spelers] == [oud[0], oud[1] + 25, oud[2]] and stand(b)['uitgereikt']
assert ['Gouden Penseel', 1, 25] in stand(b)['oogst']['rijen']
S.verwerk('teken_hart', {**b, 'blad': blad[c['id']]})
assert sp.harten[b['id']] == blad[a['id']]
S.verwerk('teken_lobby', a)
assert xp(b) == oud[1] + 25 and stand(b)['level']['l'] == L.level(S.PROFIELEN[b['prof']])
print('ok  Gouden Penseel')

# Vroeg gestopt: geen xp voor meespelen. Wie van boord ging, krijgt niets. Wie niet stemt, houdt het penseel niet tegen.
sp, ik = boot(4)
S.verwerk('teken_start', ik[0])
t = teken(sp, ik, lambda t: [next(i for i in ik if i is not t)])
goed = next(i for i in ik if i is not t)
assert sp.goeds[t['id']]['teken'] == (1, 10)           # een van de drie vond het
weg = next(i for i in ik[1:] if i is not t and i is not goed)
S.verwerk('weg', weg)
S.verwerk('teken_stop', ik[0])
assert xp(weg) == 0 and all('Meegespeeld' not in str(stand(i).get('oogst')) for i in (t, goed))
S.verwerk('teken_hart', {**goed, 'blad': 1})
n = xp(t)
S.verwerk('teken_start', ik[0])
assert xp(t) == n + 25 and not sp.oogst and not sp.goeds
# Wie niet stemt, houdt het Gouden Penseel niet tegen: na een tijd wordt het toch uitgereikt
sp3, ik3 = boot(3)
S.verwerk('teken_start', ik3[0])
t3 = teken(sp3, ik3, lambda t: [i for i in ik3 if i is not t])
S.verwerk('teken_stop', ik3[0])
S.verwerk('teken_hart', {**next(i for i in ik3 if i is not t3), 'blad': 1})
assert not stand(t3)['uitgereikt'] and stand(t3)['over'] > 0
sp3.eind = 1
assert stand(t3)['uitgereikt'] and ['Gouden Penseel', 1, 25] in stand(t3)['oogst']['rijen']
print('ok  vroeg stoppen')

# Dragen
v = S.PROFIELEN[goed['prof']]
assert 'verdiend' in mis('teken_draag', {**goed, 'soort': 'hoed', 'wat': 'baret'})
v['tv'] = {**L.tv(v), 'xp': 1400}                      # level 10
kast = S.verwerk('teken_kast', goed)['kast']
assert kast['l'] == 10 and kast['heeft'] == [['hoed', 'baret', 5], ['ding', 'krijt', 10]] and kast['volgend'] == ['hoed', 'verfpot', 15]
for d in ({'soort': 'hoed', 'wat': 'verfpot'}, {'soort': 'ding', 'wat': 'baret'}, {'soort': 'xp', 'wat': 'krijt'}, {'soort': 'xp', 'wat': None}, {'soort': ['hoed'], 'wat': 'baret'}, {}):
    assert 'verdiend' in mis('teken_draag', {**goed, **d}), d
lettervijver = S.look(v)
assert S.verwerk('teken_draag', {**goed, 'soort': 'hoed', 'wat': 'baret'})['kast']['hoed'] == 'baret'
S.verwerk('teken_draag', {**goed, 'soort': 'ding', 'wat': 'krijt'})
rij = next(r for r in stand(ik[0])['spelers'] if r[0] == goed['id'])
assert rij[7:] == [10, ['baret', 'krijt']] and rij[5] == lettervijver == S.look(v)
S.verwerk('teken_draag', {**goed, 'soort': 'hoed', 'wat': None})
assert v['tv'] == {'xp': 1400, 'hoed': None, 'ding': 'krijt'}
print('ok  dragen')

# Bewaren: xp gaat nooit achteruit
code = goed['prof']
assert S.laad_scores()[code]['tv'] == v['tv']
S.begin_opnieuw(v)
assert v['tv']['xp'] == 1400
oud = copy.deepcopy(v)
S.neem_over(code, {**oud, 'tv': None, 't': v['t'] + 9})                                  # nieuwer, maar van voor de levels
assert v['tv']['xp'] == 1400
S.neem_over(code, {**oud, 'tv': {'xp': 1700, 'hoed': None, 'ding': None}, 't': 1})      # ouder, maar met meer xp
assert v['tv'] == {'xp': 1700, 'hoed': None, 'ding': 'krijt'}
S.neem_over(code, {**oud, 'tv': {'xp': 40, 'hoed': None, 'ding': None}, 't': 1})
assert v['tv']['xp'] == 1700
S.lees_pak(S.maak_pak(code))
S.verwerk('wisaccount', {'profiel': code})
S.neem_over(code, oud)
assert code not in S.PROFIELEN
print('ok  bewaren')

if os.environ.get('TEST_DB'):
    import opslag
    def db():
        S.OPSLAG = opslag.Opslag(os.environ['TEST_DB'], b'test', S.SLOT, S.PROFIELEN, S.neem_over, S.vergeet, S.VAST)
        S.OPSLAG.begin()
        assert S.OPSLAG.geladen, S.OPSLAG.fout
        return S.OPSLAG
    S.PROFIELEN.clear()
    S.GEWIST.clear()
    o = db()
    with o.verbind() as c:
        c.execute('truncate spelers, gewist cascade')
    k = S.nieuw_profiel()
    L.verdien(S.PROFIELEN[k], 480)
    L.draag(S.PROFIELEN[k], 'hoed', 'baret')
    S.PROFIELEN[k]['t'] = time.time()
    S.bewaar_scores(k)
    oud = copy.deepcopy(S.PROFIELEN[k])
    o.sluit()
    S.PROFIELEN.clear()                                # herstart, en een toestel brengt een oude kopie voor de database geladen is
    S.PROFIELEN[k] = S.vul_aan({**oud, 'tv': None, 't': time.time() + 5})
    o = db()
    assert S.PROFIELEN[k]['tv'] == {'xp': 480, 'hoed': 'baret', 'ding': None}
    o.sluit()
    S.PROFIELEN.clear()
    o = db()
    assert S.PROFIELEN[k]['tv']['xp'] == 480
    o.sluit()
    S.OPSLAG = None
    print('ok  database')
print('Alles geslaagd')
