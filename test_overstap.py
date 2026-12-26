"""Speelt de overstap naar een andere server na, met een nagebootste Stille Waters:  python test_overstap.py"""
import http.server, json, os, tempfile, threading, time

os.environ['LV_SCORES'] = tempfile.mktemp()
import server as S
import overstap as O

GEZIEN, ANTWOORD = [], {}


class Nep(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        GEZIEN.append(d)
        code, uit = ANTWOORD['f'](d)
        self.send_response(code)
        if code == 302:
            self.send_header('Location', BASIS + '/elders')
        self.end_headers()
        self.wfile.write(json.dumps(uit).encode())


nep = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Nep)
threading.Thread(target=nep.serve_forever, daemon=True).start()
BASIS = O.ANDER['stillewaters'] = f'http://127.0.0.1:{nep.server_port}'
goed = lambda d: (200, {'links': [f"{BASIS}/?s=XXXX#t={p['id']}" for p in d['spelers']], 'scherm': BASIS + '/scherm#t=tv'})
ANTWOORD['f'] = goed


def doe(actie, ik, **d):
    return S.verwerk(actie, {**ik, **d})


def mis(f, *a, **k):
    try:
        f(*a, **k)
    except S.Fout as e:
        return str(e)
    raise AssertionError('had geweigerd moeten worden')


def boot(n, tv=False):
    code = S.verwerk('boot', {})['code']
    uit = []
    for i in range(n + tv):
        j = S.verwerk('join', {'code': code, 'naam': f'Speler nummer {i}', 'dier': 'eend', 'toestel': f't{code}{i}', 'kijker': i == n})
        uit.append({'code': code, 'id': j['id'], 'token': j['token'], 'prof': j['profiel']})
    return S.SESSIES[code], uit


def wacht(s):
    for _ in range(200):
        if s.over['stap'] != 'bezig':
            return s.over['stap']
        time.sleep(.02)
    raise AssertionError('duurt te lang')


def terug(d, adres='a'):
    O.VRAGEN.clear()
    return O.ontvang(d, adres, 'https://hier.test')


def link(l):
    kop, o = l.split('#o=')
    assert kop.startswith('https://hier.test/?s=')
    return {'code': kop[-4:], 'o': o}


# Tussen Lettervijver en Tekenvijver
s, ik = boot(3)
assert 'host' in mis(doe, 'wissel', ik[1], spel='tekenvijver') and 'niet' in mis(doe, 'wissel', ik[0], spel='schaken')
assert doe('wissel', ik[0], spel='tekenvijver') == {'naar': '/tekenvijver'}
assert doe('stand', ik[2])['beeld']['naar'] == '/tekenvijver' and doe('teken_stand', ik[1])['beeld']['fase'] == 'lobby'
doe('teken_start', ik[0])
assert 'Stop' in mis(doe, 'wissel', ik[0], spel='lettervijver')
assert doe('wissel', ik[0], spel='lettervijver', stop=True) == {'naar': '/'} and s.naar is None and s.teken.fase == 'lobby'
for spel in S.MODI:                                    # elke spelvorm kan midden in een ronde stoppen
    s, ik = boot(4)
    s.kies_spel(spel, 'host')
    doe('start', ik[0])
    assert s.fase != 'lobby' and 'ronde' in mis(doe, 'wissel', ik[0], spel='tekenvijver')
    doe('wissel', ik[0], spel='tekenvijver', stop=True)
    assert s.fase == 'lobby' and not s.onthult() and s.naar and s.host == ik[0]['id'], spel
    doe('wissel', ik[0], spel='lettervijver')
    doe('start', ik[0])
    assert s.fase != 'lobby', spel
print('ok  binnen de server')

# Heen
s, ik = boot(3, tv=True)
assert 'host' in mis(doe, 'wissel', ik[1], spel='stillewaters')
assert doe('wissel', ik[0], spel='stillewaters') == {'wacht': True}
assert wacht(s) == 'weg'
d = GEZIEN[-1]
assert d['spel'] == 'stillewaters' and d['boot'] == s.code and len(d['sleutel']) >= 16 and [p['host'] for p in d['spelers']] == [True, False, False]
assert [p['id'] for p in d['spelers']] == [i['id'] for i in ik[:3]] and set(d['spelers'][0]) == {'id', 'naam', 'host', 'koppel', 'avond'}
for i in ik:                                           # ieder enkel zijn eigen link, en de sleutel nooit
    b = doe('stand', i)['beeld']
    t = json.dumps(b)
    assert b['vaart']['nu'] and b['vaart']['link'].endswith('tv' if i is ik[3] else i['id']) and t.count(BASIS) == 1
    assert d['sleutel'] not in t and not any(x['token'] in t for x in ik) and not any(p['koppel'] in t for p in d['spelers'])
s.over['t'] -= O.MEE + 1
assert doe('stand', ik[1])['beeld']['vaart']['nu'] is False
oud = d['sleutel']
doe('wissel', ik[0], spel='tekenvijver')
assert doe('teken_stand', ik[1])['beeld']['vaart']['link']
doe('wissel', ik[0], spel='stillewaters')
wacht(s)
assert GEZIEN[-1]['sleutel'] == oud
print('ok  heen')

# Terug naar dezelfde boot
heen = {'spel': 'tekenvijver', 'boot': s.code, 'sleutel': oud, 'spelers': [{'id': ik[0]['id'], 'naam': 'Speler num', 'host': False}, {'id': ik[1]['id'], 'naam': 'Speler num', 'host': True}, {'id': 'x', 'naam': '<b>Nieuw</b>\n en lang', 'host': False}]}
r = terug(heen)
assert len(r['links']) == 3 and s.over is None and s.naar == '/tekenvijver' and s.host == ik[1]['id']
assert all(link(l)['code'] == s.code for l in r['links'])
j = S.verwerk('instap', {**link(r['links'][0]), 'profiel': 'XX', 'toestel': 'q'})
assert j['id'] == ik[0]['id'] and j['token'] == ik[0]['token'] and s.spelers[j['id']].naam == 'Speler nummer 0'
n = len(s.spelers)
j = S.verwerk('instap', {**link(r['links'][2]), 'toestel': 'n1'})
assert len(s.spelers) == n + 1 and S.verwerk('instap', {**link(r['links'][2]), 'toestel': 'n1'})['id'] == j['id'] and len(s.spelers) == n + 1
assert len(s.spelers[j['id']].naam) <= 16 and s.host == ik[1]['id']
assert S.verwerk('instap', {**link(r['scherm'])})['kijkt'] is True
assert 'werkt niet' in mis(S.verwerk, 'instap', {'code': s.code, 'o': 'raden'})
print('ok  terug')

# Een vreemde sleutel, een ontbrekende sleutel en een verdwenen boot
for fout in ('z' * 24, None, 'kort', 5, ['x']):
    r = terug({**heen, 'sleutel': fout})
    assert link(r['links'][0])['code'] != s.code
    j = S.verwerk('instap', {**link(r['links'][1]), 'toestel': 'n2'})
    assert j['id'] not in s.spelers and j['token'] not in [i['token'] for i in ik]
code = s.code
del S.SESSIES[code]
r = terug({**heen, 'spel': 'lettervijver'})
a = S.verwerk('instap', {**link(r['links'][0]), 'profiel': ik[0]['prof'], 'toestel': 'h'})
b = S.verwerk('instap', {**link(r['links'][1]), 'profiel': ik[1]['prof'], 'toestel': 'g'})
s = S.SESSIES[code]
assert s.host == b['id'] and a['profiel'] == ik[0]['prof'] and s.naar is None
s.host = a['id']
S.verwerk('instap', {**link(r['links'][1]), 'profiel': ik[1]['prof'], 'toestel': 'g'})
assert s.host == a['id']                               # een oude link nog eens openen maakt je niet opnieuw host
assert terug({**heen, 'spel': 'lettervijver'})['links'] and len([c for c in S.SESSIES if c == code]) == 1
print('ok  vreemde sleutel en verdwenen boot')

# Een groot scherm dat heen en weer gaat, blijft één groot scherm, en een speler die ginds enkel kon kijken, blijft speler
s, ik = boot(3, tv=True)
s.sleutel = 'g' * 20
n = len(s.spelers)
for _ in range(3):
    r = terug({'spel': 'tekenvijver', 'boot': s.code, 'sleutel': 'g' * 20, 'spelers': [{'id': ik[0]['id'], 'naam': 'a', 'host': True}]})
    assert S.verwerk('instap', {**link(r['scherm']), 'toestel': f't{s.code}3'})['id'] == ik[3]['id']
    j = S.verwerk('instap', {**link(r['scherm']), 'toestel': f't{s.code}2'})
    assert j['id'] == ik[2]['id'] and j['kijkt'] is False
assert len(s.spelers) == n
assert S.verwerk('instap', {**link(r['scherm']), 'toestel': 'nieuw'})['kijkt'] is True and len(s.spelers) == n + 1
print('ok  groot scherm')

# Van boord gezet blijft van boord
s, ik = boot(3)
s.sleutel = 'k' * 20
r = terug({'spel': 'lettervijver', 'boot': s.code, 'sleutel': 'k' * 20, 'spelers': [{'id': i['id'], 'naam': 'a', 'host': i is ik[0]} for i in ik]})
doe('verwijder', ik[0], wie=ik[2]['id'])
assert 'van boord' in mis(S.verwerk, 'instap', {**link(r['links'][2]), 'profiel': ik[2]['prof']})
s.op_slot = True
assert S.verwerk('instap', link(r['links'][1]))['id'] == ik[1]['id']
print('ok  van boord en op slot')

# Rare vragen en te veel vragen
for x in ({}, {'spel': 'stillewaters', 'spelers': [{}]}, {'spel': 'lettervijver'}, {'spel': 'lettervijver', 'spelers': []}, {'spel': 'lettervijver', 'spelers': ['a']},
          {'spel': 'lettervijver', 'spelers': [{}] * 101}, {'spel': ['lettervijver'], 'spelers': [{}]}):
    assert mis(terug, x)
O.VRAGEN.clear()
for i in range(O.PER_ADRES):
    O.druk('een')
assert 'veel' in mis(O.druk, 'een') and O.druk('ander') is None
print('ok  rare vragen')

# De andere server weigert, bestaat nog niet, stuurt door of antwoordt vreemd
s, ik = boot(2)
for f, tekst in ((lambda d: (409, {'fout': 'Er loopt nog een spel.'}), 'loopt nog'), (lambda d: (404, {}), 'nog niet'), (lambda d: (302, {}), 'nog niet'),
                 (lambda d: (200, {'links': ['https://kwaad.test/'] * 2}), 'klopt'), (lambda d: (200, {'links': []}), 'klopt'), (lambda d: (200, []), 'klopt'),
                 (lambda d: (200, {'links': [BASIS + '.kwaad.test/'] * 2}), 'klopt'), (lambda d: (200, {'links': ['javascript:alert(1)'] * 2}), 'klopt')):
    ANTWOORD['f'] = f
    doe('wissel', ik[0], spel='stillewaters')
    assert wacht(s) == 'fout' and tekst in doe('stand', ik[0])['beeld']['vaart']['tekst'], s.over
    assert doe('stand', ik[1])['beeld']['vaart'] is None and s.naar is None
# Zolang ze slaapt, wacht enkel deze boot
klaar = threading.Event()
ANTWOORD['f'] = lambda d: (klaar.wait(5), goed(d))[1]
doe('wissel', ik[0], spel='stillewaters')
t = time.time()
assert 'vertrekt' in mis(doe, 'start', ik[0]) and doe('stand', ik[1])['beeld']['vaart']['stap'] == 'bezig' and time.time() - t < 1
klaar.set()
assert wacht(s) == 'weg'
doe('start', ik[0])
assert s.over is None and s.fase == 'spel'
O.GEDULD, ANTWOORD['f'] = 1, lambda d: (503, {})
s, ik = boot(2)
doe('wissel', ik[0], spel='stillewaters')
for _ in range(400):
    if s.over['stap'] != 'bezig':
        break
    time.sleep(.02)
assert 'antwoordt niet' in s.over['tekst']
print('ok  de andere server doet moeilijk')
print('Alles geslaagd')
