"""Test van de diepere wateren: onderduiken, beloningen, gouden poppetjes en oude accounts.  python test_dieptes.py"""
import json, os, random, tempfile, time

os.environ['LV_SCORES'] = tempfile.mktemp()
import dieptes as D
import server as S


def nieuw(**k):
    v = S.vul_aan({'id': 'abcd1234', **k})
    S.teller(v)
    return v


def speel(v, dier='eend', woorden=None, won=True, spel='klassiek'):
    """Een ronde zoals naar_ranglijst ze meetelt."""
    w = woorden or random.sample(S.W, 15)
    uit, k = [], D.tel_ronde(v, dier, w, len(w) // 2, won, spel, sum(map(S.punten, w)))
    for wat, doel, st in k[0]:
        S.stappen(v, st)
        uit.append(D.tekst(wat, doel, S.SPELNAAM))
    return uit + S.vooruit(v), k[1]


# Een account van voor deze update: zelfde stap, items en niveau
oud = json.loads(json.dumps({'id': 'x', 'naam': 'Kjell', 'schelpen': 41, 'items': ['strik'], 'eigen': ['vos'], 'rondes': 9}))
v = S.PROFIELEN['CCCCCCCC'] = S.vul_aan(oud)
b = S.profielbeeld(v, None)
assert (b['stap'], b['alles'], b['diep'], b['duik'], b['items'], b['eigen'], v['naam']) == (41, 41, 0, False, ['strik'], ['vos'], 'Kjell') and S.niveau(v) == 5
assert D.LETTER.keys() >= {x.split()[0] for x in D.EIGEN.values()}
assert set(D.GOUD) == {*S.DIEREN, *S.EXTRA, *D.DIEREN} and all(len(g) == 4 for g in D.GOUD.values())
print('ok  oude accounts behouden alles, elk poppetje heeft vier opdrachten')

v = nieuw(schelpen=89)
S.vooruit(v)
assert not D.mag_duiken(v)
v['schelpen'] = 104
S.vooruit(v)
assert D.mag_duiken(v)
voor = json.loads(json.dumps({k: v[k] for k in ('items', 'eigen', 'open', 'dicht', 'rondes', 'mijl', 'keuzes')}))
for d in range(1, 6):
    niv = S.niveau(v)
    D.duik(v)
    assert D.stap(v) == 0 and D.embleem(v) == d and S.niveau(v) == niv and not D.mag_duiken(v)
    n = 0
    while D.stap(v) < D.EINDE:
        speel(v, 'uil')
        n += 1
        if n % 3 == 0:
            S.stappen(v, 3)                            # gekozen opdracht
            S.vooruit(v)
        assert n < 400
    x = D.DIEPTES[d - 1]
    assert set(x['dieren']) <= set(v['eigen']) and x['wereld'] in v['open'] and {f'd{d}{q}' for q in 'hst'} <= {k[0] for k in v['dicht']}
    assert len(v['eigen']) == len(set(v['eigen'])) and D.mag_duiken(v) == (d < 5)
    S.zet_stijl(v, 'vorm', x['wereld'])
    print(f"ok  {x['naam']}: {n} rondes, daarna drie poppetjes, een wereld en drie kisten")
assert D.embleem(v) == 6 and all(set(map(str, voor[k])) <= set(map(str, v[k])) for k in ('items', 'eigen', 'open', 'dicht', 'mijl')) and v['keuzes'] == voor['keuzes']
print('ok  na Atlantis: Vijvermeester, en niets kwijt')

for dier in D.GOUD:
    v, n, klaar = nieuw(), 0, False
    while not klaar:
        n += 1
        klaar = speel(v, dier, random.sample([w for w in S.W if 2 < len(w) < 6], 12) + random.sample(S.W, 3), n % 3 == 0)[1]
        assert n < 2000, (dier, v['pop'])
    assert n >= 25 and v['goud'] == [dier] and S.look(v, dier)[5] and not S.look(v, 'x')[5] and not v['pop']
    speel(v, dier)
    assert v['goud'] == [dier]
print('ok  alle', len(D.GOUD), 'poppetjes kunnen van goud worden, maar een keer')

S.PROFIELEN['BBBBBBBB'] = v = nieuw(schelpen=95)
s = S.Sessie('BCDF')
S.SESSIES['BCDF'] = s
p = s.erbij('Test', 'eend', 'BBBBBBBB')


def doe(actie, **d):
    try:
        return S.verwerk(actie, {'code': 'BCDF', 'id': p.id, 'token': p.token, **d})
    except S.Fout as e:
        return {'fout': str(e)}


s.fase, s.start, s.eind = 'spel', time.time() + 60, time.time() + 90
assert 'fout' in doe('duik')
s.fase = 'uitslag'
b = doe('duik')['beeld']
assert (b['prof']['diep'], b['prof']['stap'], b['prof']['alles'], b['voor']) == (1, 0, 95, 0) and b['spelers'][0]['look'][4] == 1
assert 'fout' in doe('duik') and 'fout' in doe('glans', dier='eend', aan=False)
v['goud'].append('eend')
assert doe('stand')['beeld']['spelers'][0]['look'][5] is True
assert doe('glans', dier='eend', aan=False)['beeld']['spelers'][0]['look'][5] is False
assert doe('glans', dier='eend', aan=True)['beeld']['spelers'][0]['look'][5] is True
assert doe('ik', dier='otter')['beeld']['spelers'][0]['dier'] == 'eend'      # nog niet vrijgespeeld
S.neem_over('BBBBBBBB', json.loads(json.dumps(v)))
print('ok  onderduiken kan niet tijdens een ronde of te vroeg, en goud kan je aan- en uitzetten')
