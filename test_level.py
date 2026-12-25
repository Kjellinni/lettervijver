"""Bewaart het level van Stille Waters bij een account:  python test_level.py"""
import copy, os, tempfile, time

os.environ['LV_SCORES'] = tempfile.mktemp()
import server as S
import level as L


def mis(f, *a):
    try:
        f(*a)
    except S.Fout as e:
        return str(e)
    raise AssertionError('had geweigerd moeten worden')


def pas(xp, nr='1'):
    return f"{nr * 8}-1111-5111-8111-111111111111.{xp}.{'a' * 40}"


LOS = '22222222-1111-4111-8111-111111111111'
code, ander = S.nieuw_profiel(), S.nieuw_profiel()
v = S.PROFIELEN[code]
k = S.verwerk('koppel', {'profiel': code.lower()})['koppel']
assert k.startswith(v['id'] + '.') and code not in k and k == S.verwerk('koppel', {'profiel': code})['koppel'] != S.verwerk('koppel', {'profiel': ander})['koppel']
assert mis(S.verwerk, 'koppel', {'profiel': 'BESTAATN'}) and mis(S.verwerk, 'koppel', {})
assert S.verwerk('level', {'koppel': k}) == {'pas': None, 'bij': {}}
for fout in (None, '', 5, v['id'], v['id'] + '.' + 'a' * 40, k[:-1], k + 'a', S.PROFIELEN[ander]['id'] + k[8:], 'é.' + k[9:]):
    assert S.verwerk('level', {'koppel': fout}) == {'onbekend': True}, fout
print('ok  koppelen')

# Bewaren raakt niets anders van het account aan: de spellen delen geen beloningen
zicht = lambda: {a: b for a, b in S.profielbeeld(v, None).items() if a != 'kaart'}      # de kaart is een reservekopie van alles
beeld, voor = zicht(), copy.deepcopy(v)
assert S.verwerk('level', {'koppel': k, 'pas': pas(460), 'bij': {LOS: 460}}) == {'pas': pas(460), 'bij': {LOS: 460}}
assert {a for a in v if v[a] != voor[a]} == {'sw', 't'} and zicht() == beeld
assert S.verwerk('level', {'koppel': k, 'pas': pas(100), 'bij': {LOS: 5}}) == {'pas': pas(460), 'bij': {LOS: 460}}      # nooit achteruit
assert S.PROFIELEN[ander]['sw'] is None
for d in ({'pas': 'x', 'bij': {}}, {'pas': pas(900)}, {'pas': pas(900), 'bij': {'x': 1}}, {'pas': pas(900), 'bij': {LOS: -1}}, {'pas': pas(900), 'bij': {LOS: True}}, {'pas': None, 'bij': {}},
          {'pas': pas(900), 'bij': {f'{i:08d}{LOS[8:]}': 1 for i in range(51)}}):
    assert 'klopt niet' in mis(S.verwerk, 'level', {'koppel': k, **d})
assert S.laad_scores()[code]['sw'] == v['sw'] and ander not in S.laad_scores()
print('ok  bewaren')

# Een nieuw begin en een reservekopie van een toestel nemen het level niet weg
oud = copy.deepcopy(v)
S.begin_opnieuw(v)
assert v['sw']['pas'] == pas(460)
S.neem_over(code, {**oud, 'sw': None, 'her': 9, 't': time.time() + 9})
assert S.PROFIELEN[code]['her'] == 9 and v['sw']['pas'] == pas(460)
S.lees_pak(S.maak_pak(code))


class Traag:
    geladen = False


S.OPSLAG = Traag()
assert S.verwerk('level', {'koppel': k}) == {'wacht': True}
S.OPSLAG = None
S.verwerk('wisaccount', {'profiel': code})
assert S.verwerk('level', {'koppel': k}) == {'onbekend': True}
print('ok  kopieen en wissen')
