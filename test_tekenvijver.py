"""Speelt Tekenvijver na zonder scherm en met nagebootste tijd:  python test_tekenvijver.py
Met TEST_DB=postgresql://... ook het bewaren. In die testdatabase wordt de tabel van Tekenvijver gewist."""
import json, os, random, tempfile, types

os.environ['LV_SCORES'] = tempfile.mktemp()
import server as S
import tekenvijver as T

echt, NU = S.time, [1766600000.0]
S.time = T.time = types.SimpleNamespace(**{k: getattr(echt, k) for k in dir(echt) if not k.startswith('__')})
S.time.time = lambda: NU[0]


def boot(n, tv=False):
    code = S.verwerk('boot', {})['code']
    ps = [S.verwerk('join', {'code': code, 'naam': f'S{i}', 'dier': 'eend', 'toestel': f't{i}', 'kijker': tv and i == n}) for i in range(n + tv)]
    ik = [{'code': code, 'id': p['id'], 'token': p['token']} for p in ps]
    S.verwerk('teken_open', ik[0])
    return S.SESSIES[code], ik


def stand(i, **d):
    return S.verwerk('teken_stand', {**i, **d})['beeld']


def stap(ik, sec):
    for _ in range(max(1, round(sec))):
        NU[0] += sec / max(1, round(sec))
        b = [stand(i) for i in ik]
    return b


def mis(actie, d):
    try:
        S.verwerk(actie, d)
    except S.Fout as e:
        return str(e)
    raise AssertionError(f'{actie} had geweigerd moeten worden')


def rol(s, ik):
    t = next(i for i in ik if i['id'] == s.teken.tekenaar)
    return t, [i for i in ik if i is not t and not s.spelers[i['id']].kijker]


def gok(i, tekst):
    NU[0] += .5
    return S.verwerk('teken_gok', {**i, 'tekst': tekst})['gok']


def lijn(t, sp, van, ops):
    return S.verwerk('teken_lijn', {**t, 'nr': sp.nr, 'van': van, 'ops': ops})['lijn']


def begin(n=3, i=0, **kw):
    s, ik = boot(n, **kw)
    S.verwerk('teken_start', ik[0])
    t, raders = rol(s, ik)
    S.verwerk('teken_kies', {**t, 'i': i, 'nr': 1})
    return s, ik, s.teken, t, raders


# Woorden
alle = [a for lijst in T.WOORDEN for w in lijst for a in w.split('|')]
assert len({S.schoon(a) for a in alle}) == len(alle) and not [a for a in alle if S.GROF.search(S.schoon(a))]
assert [len(x) >= n for x, n in zip(T.WOORDEN, (250, 500, 500))] == [True] * 3
print('ok  woordenlijst', len(alle))

for w, g in (('kip', 'kippen'), ('boom', 'bomen'), ('druif', 'druiven'), ('ei', 'eieren'), ('vissen', 'vis'), ('fiets', 'feits')):
    assert T.bijna(T.kern(g), {T.kern(w)}), (w, g)
assert not T.bijna('ban', {'baan'}) and not T.bijna('bal', {'been'})
print('ok  bijna juist')

# Boot en toegang
s, ik = boot(2)
assert s.naar == '/tekenvijver' and S.verwerk('stand', ik[1])['beeld']['naar'] == '/tekenvijver'
assert 'ander spel' in mis('start', ik[0])
assert 'host' in mis('teken_start', ik[1]) and 'host' in mis('teken_terug', ik[1])
assert stand(ik[1])['spelers'][0][1] == 'S0' and 'spelers' not in stand(ik[1], merk=stand(ik[1])['merk'])
S.verwerk('teken_terug', ik[0])
assert s.naar is None and stand(ik[1])['aan'] is False and 'host' in mis('teken_open', ik[1])
S.verwerk('start', ik[0])
assert s.fase == 'spel' and 'ronde' in mis('teken_open', ik[0])
s, ik = boot(1)
assert '2 spelers' in mis('teken_start', ik[0])
print('ok  toegang')

# Het woord lekt niet
s, ik, sp, t, (a, b) = begin(tv=True, i=2)
tv = ik[-1]
for i in (a, b, tv):
    x = stand(i, vanaf=0)
    assert x['woord'] is None and 'keuze' not in x and not any(c and c.isalpha() for c in x['masker'])
assert stand(t)['woord'] == sp.toonwoord() and stand(tv)['groot']
sp.woord = 'zeepaardje|zeepaard'
stap(ik, 46)
assert sum(c is not None for c in stand(a)['masker']) == 1
stap(ik, 25)
assert sum(c is not None for c in stand(tv)['masker']) == 2
print('ok  geheim woord en hints')

# Raden
s, ik, sp, t, (a, b) = begin(i=1)
sp.woord = 'Eiffeltoren|toren van Parijs'
assert gok(t, 'eiffeltoren') is None
assert gok(a, 'kerkhof') == 'fout'
for i in ik:                                           # niemand ziet wat een ander typt
    assert 'kerkhof' not in json.dumps(S.verwerk('teken_stand', {**i, 'vanaf': 0}))
assert gok(a, 'eifeltoren') == 'bijna' and gok(a, 'eiffeltorens') == 'bijna'
assert gok(a, 'ik denk eiffeltoren') == 'fout' and gok(a, 'kut') == 'fout'
assert S.verwerk('teken_gok', {**a, 'tekst': 'x'})['gok'] == 'traag'
assert gok(a, ' De  EIFFEL toren ') == 'goed' and gok(a, 'eiffeltoren') is None
stap(ik, 30)
assert gok(b, 'toren van parijs') == 'goed' and sp.fase == 'toon' and sp.reden == 'iedereen'
assert sp.punten[a['id']] == 18 and sp.punten[b['id']] == 12, sp.punten
assert sp.punten[t['id']] == T.rond(11 * 1.5)          # iedereen geraden, volle inktpot
assert T.afstand('kaas', 'kasa') == 1
print('ok  raden en punten')

# Tekenen
s, ik, sp, t, (a, b) = begin()
r = lijn(t, sp, 0, [['l', 1, 0], [0, 0, 300, 400]])
assert r['n'] == 2 and r['inkt'] == T.INKT - 512, r
assert lijn(t, sp, 0, [['l', 1, 0], [0, 0, 300, 400], [1, 1]])['n'] == 3       # dubbel gestuurd telt een keer
assert lijn(t, sp, 9, [['u']])['n'] == 3                                         # er ontbreekt iets
assert S.verwerk('teken_lijn', {**a, 'nr': 1, 'van': 3, 'ops': [['w']]})['lijn'] is None
x = stand(a, vanaf=2, nr=1)
assert x['van'] == 2 and x['ops'] == [[1, 1]] and 'ops' not in stand(a) and stand(a, vanaf=2, nr=0)['van'] == 0
for fout in ([['l', 99, 0]], [[1]], [[0, 1001]], [[True, 1]], [[]], ['l'], [['x']], [[1.5, 2]]):
    assert 'lijn' in mis('teken_lijn', {**t, 'nr': 1, 'van': 3, 'ops': fout})
for _ in range(80):
    r = lijn(t, sp, len(sp.ops), [[random.randrange(1000) for _ in range(200)]])
assert r['vol'] and sp.getallen <= T.MAX_GETALLEN and r['inkt'] == 0
print('ok  tekenen')

# Wegvallen, later aansluiten, overslaan en stoppen
s, ik, sp, t, (a, b) = begin()
rest = [i for i in ik if i is not t]
stap(rest, 25)
assert sp.reden == 'weg' or sp.nr == 2
stap(ik, 9)                                            # de tekenaar is terug: hij krijgt zijn beurt later opnieuw, maar maar een keer
assert t['id'] in sp.herkans and sp.nr + sp.nog() == 4
s, ik, sp, t, (a, b) = begin()
S.verwerk('weg', t)
assert stand(a)['fase'] == 'toon'
s, ik, sp, t, (a, b) = begin()
S.verwerk('teken_verder', {**ik[0], 'nr': 1})
assert sp.reden == 'over'
oud_woord = sp.toonwoord()
assert [stand(i)['woord'] for i in ik] == [oud_woord] * 3
S.verwerk('teken_verder', {**ik[0], 'nr': 1})
assert sp.nr == 2 and sp.fase == 'kies' and sp.tekenaar != t['id']
assert [stand(i)['vorig'] for i in ik] == [oud_woord] * 3   # het vorige woord blijft zichtbaar
stap(ik, 16)
assert sp.fase == 'teken'                              # wie niet kiest, krijgt een woord
S.verwerk('teken_stop', ik[0])
assert sp.fase == 'einde'
print('ok  wegvallen')

# Hele spellen met elke lengte
for n, lengte in ((2, 1), (3, 2), (5, 3), (30, 1)):
    s, ik = boot(n)
    S.verwerk('teken_inst', {**ik[0], 'naam': 'lengte', 'waarde': lengte})
    S.verwerk('teken_start', ik[0])
    sp = s.teken
    while sp.fase != 'einde':
        t, raders = rol(s, ik)
        S.verwerk('teken_kies', {**t, 'i': random.randrange(3), 'nr': sp.nr})
        lijn(t, sp, 0, [['l', 2, 1], [5, 5, 500, 500]])
        for i in raders:
            if random.random() < .8:
                gok(i, sp.woord.split('|')[-1])
        while sp.fase == 'teken':
            stap(ik, 5)
        stap(ik, 10)
    assert sp.nr == n * lengte, (n, lengte, sp.nr)
    assert set(sp.getekend.values()) == {lengte}
    g = S.verwerk('teken_galerij', ik[0])['galerij']
    assert len(g) == sp.nr and json.loads(g[0]['ops'])[0] == ['l', 2, 1]
    van = next(i for i in ik if i['id'] == g[0]['wie'])
    ander = next(i for i in ik if i['id'] != g[0]['wie'])
    assert S.verwerk('teken_hart', {**van, 'blad': 1})['beeld']['harten'] == {}
    assert S.verwerk('teken_hart', {**ander, 'blad': 1})['beeld']['harten'] == {1: 1}
    S.verwerk('teken_start', ik[0])
    assert sp.fase == 'kies' and not sp.punten
print('ok  hele spellen')

# De pot met eigen woorden
def potboot(n, woorden, lengte=1, **kw):
    s, ik = boot(n, **kw)
    S.verwerk('teken_inst', {**ik[0], 'naam': 'niveau', 'waarde': 2})
    S.verwerk('teken_inst', {**ik[0], 'naam': 'lengte', 'waarde': lengte})
    S.verwerk('teken_start', ik[0])
    for i, lijst in zip(ik, woorden):
        for w in lijst:
            assert S.verwerk('teken_woord', {**i, 'tekst': w})['bij']
    return s, ik, s.teken


s, ik, sp = potboot(3, [['de kat', 'Zon'], [], []], tv=True)
assert sp.fase == 'schrijf' and stand(ik[0])['mijn'] == ['kat', 'Zon'] and stand(ik[1])['mijn'] == stand(ik[3])['mijn'] == [] and stand(ik[1])['pot'] == 2
assert 'kat' not in json.dumps(stand(ik[1])) and 'kat' not in json.dumps(stand(ik[3]))
assert 'al' in mis('teken_woord', {**ik[0], 'tekst': 'poes'})
for w in ('kutweer', 'knikker', 'hoera'):              # in de pot mag alles, ook scheldwoorden
    assert S.verwerk('teken_woord', {**ik[0], 'tekst': w})['bij']
    S.verwerk('teken_woordweg', {**ik[0], 'tekst': w})
assert '2 letters' in mis('teken_woord', {**ik[0], 'tekst': '12|'}) and 'lang' in mis('teken_woord', {**ik[0], 'tekst': 'x' * 30})
S.verwerk('teken_woordweg', {**ik[1], 'tekst': 'kat'})
assert len(sp.pot) == 2                                # niet het woord van een ander
S.verwerk('teken_woordweg', {**ik[0], 'tekst': 'kat'})
assert [e['w'] for e in sp.pot] == ['Zon'] and 'host' in mis('teken_teken', ik[1])
assert 'bij' not in S.verwerk('teken_woord', {**ik[3], 'tekst': 'boom'})
for i in ik[:3]:
    assert sp.fase == 'schrijf'
    S.verwerk('teken_af', {**i, 'aan': True})
assert sp.fase == 'kies'
s, ik, sp = potboot(2, [[], []])
assert 'leeg' in mis('teken_teken', ik[0])
S.verwerk('teken_lobby', ik[0])
assert sp.fase == 'lobby'

# Al in de lobby woorden in de pot steken
s, ik = boot(3, tv=True)
sp = s.teken
S.verwerk('teken_woord', {**ik[1], 'tekst': 'lantaarn'})
assert sp.inst['niveau'] == 2 and stand(ik[1])['mijn'] == ['lantaarn'] and stand(ik[0])['pot'] == 1
assert 'lantaarn' not in json.dumps([stand(ik[0]), stand(ik[2]), stand(ik[3])])
S.verwerk('teken_af', {**ik[1], 'aan': True})
assert not sp.af and 'bij' not in S.verwerk('teken_woord', {**ik[3], 'tekst': 'boom'})
S.verwerk('teken_inst', {**ik[0], 'naam': 'niveau', 'waarde': 0})
for w in ('zolder', 'egelhuis'):
    S.verwerk('teken_woord', {**ik[1], 'tekst': w})
assert sp.inst['niveau'] == 0                          # de host koos bewust iets anders
S.verwerk('teken_inst', {**ik[0], 'naam': 'niveau', 'waarde': 2})
S.verwerk('teken_start', ik[0])
assert sp.fase == 'schrijf' and sp.af == {ik[1]['id']}
S.verwerk('teken_lobby', ik[0])
for i in (0, 2):
    for w in 'abc':
        S.verwerk('teken_woord', {**ik[i], 'tekst': f'woord {w}{"xyz"[i]}'})
S.verwerk('teken_start', ik[0])
assert sp.fase == 'kies' and sp.uit_pot                # iedereen schreef genoeg: meteen tekenen
S.verwerk('teken_stop', ik[0])
assert len(sp.pot) == 6 and not any(e['gezien'] for e in sp.pot)

# Wie het woord bedacht, raadt niet mee en krijgt het gemiddelde
s, ik, sp = potboot(4, [['olifant'], ['olifant'], [], []])
S.verwerk('teken_teken', ik[0])
sp.tekenaar = ik[3]['id']
S.verwerk('teken_kies', {**ik[3], 'i': 0, 'nr': 1})
assert sp.woord == 'olifant' and stand(ik[0])['eigen'] and stand(ik[1])['woord'] == 'olifant' and stand(ik[2])['woord'] is None
assert stand(ik[2])['idee'] == [ik[0]['id'], ik[1]['id']]      # het lampje: wie het bedacht, maar niet wat
assert gok(ik[0], 'olifant') is None and gok(ik[2], 'olifant') == 'goed' and sp.reden == 'iedereen'
assert sp.punten[ik[0]['id']] == sp.punten[ik[1]['id']] == sp.punten[ik[2]['id']] == 12
assert stand(ik[2])['schreef'] == ['S0', 'S1'] and stand(ik[2])['idee'] == [ik[0]['id'], ik[1]['id']]

# Niemand krijgt woorden van een ander, ook niet verstopt in wat de server stuurt. Enkel de tekenaar ziet zijn keuze.
lijsten = [['walnoot', 'pepermolen', 'tuinslang'], ['zadel', 'kapstok', 'wieldop'], ['draaideur', 'zeepbel', 'nietmachine'], []]
alles = {w for x in lijsten for w in x}
s, ik, sp = potboot(3, lijsten, tv=True)


def ziet(i, mag):
    alle_antwoorden = json.dumps([S.verwerk('teken_open', i), stand(i, vanaf=0), S.verwerk('stand', i), S.verwerk('teken_galerij', i)])
    assert {w for w in alles if w in alle_antwoorden} <= {m.split('|')[0] for m in mag}, (i['id'], mag)      # het woord zoals het geschreven is, zonder andere namen


for i, x in zip(ik, lijsten):
    ziet(i, x)
S.verwerk('teken_teken', ik[0])
while sp.fase != 'einde':
    t, raders = rol(s, ik)
    for i in ik:
        ziet(i, [sp.vorig] + (sp.keuze if i is t else []))      # het vorige woord is al onthuld
    S.verwerk('teken_kies', {**t, 'i': 0, 'nr': sp.nr})
    for i in ik:
        weet = i is t or not s.spelers[i['id']].kijker and s.spelers[i['id']].prof in sp.schrijvers
        ziet(i, [sp.woord] if weet else [])
    S.verwerk('teken_verder', {**ik[0], 'nr': sp.nr})
    for i in ik:
        ziet(i, [sp.woord])                            # na de tekening mag iedereen het weten
    S.verwerk('teken_verder', {**ik[0], 'nr': sp.nr})

# Hele spellen: elk woord kan door iemand geraden worden, en een woord komt nooit twee keer
random.seed(4)
for ronde in range(150):
    n, lengte, k = random.choice((2, 3, 4, 7)), random.choice((1, 2, 3)), random.choice((1, 3, 5))
    s, ik, sp = potboot(n, [[f'woord {chr(97 + i)}{chr(97 + j)}' for j in range(k)] for i in range(n)], lengte)
    totaal, gehad, uit_pot = n * lengte, [], 0
    S.verwerk('teken_teken', ik[0])
    while sp.fase != 'einde':
        t, raders = rol(s, ik)
        if sp.uit_pot:
            uit_pot += 1
            assert k < 3 or lengte != 1 or n < 3 or not any(s.spelers[t['id']].prof in sp.bedacht(w) for w in sp.keuze)
        S.verwerk('teken_kies', {**t, 'i': len(sp.keuze) - 1, 'nr': sp.nr})
        gehad.append(sp.woord)
        assert sp.raders()
        for i in raders:
            if any(p.id == i['id'] for p in sp.raders()):
                gok(i, sp.toonwoord())
        assert sp.fase == 'toon' and sp.reden == 'iedereen', (n, lengte, k, sp.woord)
        S.verwerk('teken_verder', {**ik[0], 'nr': sp.nr})
    assert len(set(gehad)) == len(gehad) == totaal and uit_pot >= min(totaal, n * k) - (n < 4), (n, lengte, k, uit_pot)
print('ok  eigen woorden')

# Een fout in Tekenvijver laat de boot varen
s, ik = boot(2)
s.teken.tik = lambda: 1 / 0
import contextlib, io
with contextlib.redirect_stderr(io.StringIO()):
    assert 'mis' in mis('teken_stand', ik[0])
assert stand(ik[0])['fase'] == 'lobby' and S.verwerk('stand', ik[1])['beeld']['fase'] == 'lobby'
# Na een herstart brengt eender wie de boot terug
oud = ik[1]['code']
del S.SESSIES[oud]
j = S.verwerk('join', {'code': oud, 'naam': 'Host', 'dier': 'vis'})
j = S.verwerk('join', {'code': oud, 'naam': 'S1', 'dier': 'vis'})
assert S.verwerk('teken_open', {'code': oud, 'id': j['id'], 'token': j['token']})['beeld']['aan']
print('ok  fouten en herstart')

# De poppetjes komen uit index.html
with open(os.path.join(S.MAP, 'index.html'), 'rb') as f:
    fig = S.figuren(f.read())
assert b'const DIER=' in fig and b'const dier=p=>' in fig and b'const HOED=' in fig and len(fig) < 90000
print('ok  poppetjes')

if os.environ.get('TEST_DB'):
    import opslag
    S.time = T.time = echt
    o = S.OPSLAG = opslag.Opslag(os.environ['TEST_DB'], b'test', S.SLOT, S.PROFIELEN, S.neem_over, S.vergeet, S.VAST)
    with o.verbind() as c:
        c.execute('drop table if exists tekenvijver_resultaten')
    assert T.lees_record('AAA')() == {'record': None}
    T.bewaar('BCDF', [('AAA', 12, 2, 1, True), ('BBB', 7, 1, 1, False)])
    T.bewaar('BCDF', [('AAA', 30, 3, 1, True)])
    T.wis('BBB')
    T.sluit()
    assert not T.RIJ and T.lees_record('AAA')() == {'record': {'spellen': 2, 'punten': 42, 'geraden': 5, 'getekend': 2, 'gewonnen': 2, 'best': 30}}
    assert T.lees_record('BBB')()['record']['spellen'] == 0
    with o.verbind() as c:
        assert 'AAA' not in str(c.execute('select * from tekenvijver_resultaten').fetchall())
    print('ok  database')
print('Alles geslaagd')
