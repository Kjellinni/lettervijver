"""Test de database met een echte server en een lege testdatabase:  TEST_DB=postgresql://... python test_opslag.py
Alles in die testdatabase wordt gewist."""
import atexit, csv, io, json, os, signal, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, zipfile

import psycopg

DB, MAP, POORT = os.environ['TEST_DB'], os.path.dirname(os.path.abspath(__file__)), 8791
WW = 'test-wachtwoord-123'


def start(db=DB, sleutel='vast', **extra):
    env = {**os.environ, 'PORT': str(POORT), 'LV_SLEUTEL': sleutel, 'LV_BEHEER': WW, 'DATABASE_URL': db, 'LV_SCORES': tempfile.mktemp(), **extra}
    log = tempfile.NamedTemporaryFile('w+', delete=False)
    p = subprocess.Popen([sys.executable, 'server.py'], cwd=MAP, env=env, stdout=log, stderr=log)
    p.log = lambda: open(log.name).read()
    atexit.register(p.kill)
    for _ in range(200):
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{POORT}/qrcode.js', timeout=15).read()
            return p
        except OSError:
            assert p.poll() is None, p.log()
            time.sleep(.1)
    raise AssertionError(p.log())


def stop(p, hard=False):
    p.send_signal(signal.SIGKILL if hard else signal.SIGTERM)
    p.wait(30)
    assert 'Traceback' not in p.log(), p.log()


def api(actie, **d):
    try:
        with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{POORT}/api/{actie}', json.dumps(d).encode()), timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return json.load(e)


def zoek(bord, n, woorden, hoeveel):
    """Paden van woorden op het rooster."""
    uit = []
    for w in woorden:
        def ga(i, k, pad):
            if not w.startswith(bord[i], k) or i in pad:
                return None
            pad, k = pad + [i], k + len(bord[i])
            if k == len(w):
                return pad
            for j in range(n * n):
                if max(abs(i // n - j // n), abs(i % n - j % n)) == 1:
                    x = ga(j, k, pad)
                    if x:
                        return x
        x = next((x for i in range(n * n) if (x := ga(i, 0, []))), None)
        if x:
            uit.append((w, x))
            if len(uit) == hoeveel:
                break
    return uit


def speel(namen, profielen=(None, None), kaarten=(None, None)):
    """Een korte ronde Eén kans of Klassiek met twee spelers. Geeft de spelers terug."""
    code = api('boot')['code']
    sp = [api('join', code=code, naam=n, dier='eend', profiel=pr, kaart=k, toestel=n) for n, pr, k in zip(namen, profielen, kaarten)]
    ik = [{'code': code, 'id': s['id'], 'token': s['token']} for s in sp]
    r = api('start', **ik[0])
    assert 'beeld' in r, r
    time.sleep(4.3)
    b = api('stand', **ik[0])['beeld']
    bord = b['bord']
    n = round(len(bord) ** .5)
    import server
    woorden = sorted(server.los_op(bord, n, 3), key=lambda w: (len(w), w))
    for i, m in ((ik[0], 4), (ik[1], 2)):
        for w, pad in zoek(bord, n, woorden, m):
            a = api('woord', **i, pad=pad)
            assert a.get('antwoord', {}).get('ok'), a
            time.sleep(.05)
    return sp, ik


def wacht(vraag, doel, seconden=15):
    for _ in range(seconden * 5):
        with psycopg.connect(DB) as c:
            x = c.execute(vraag).fetchone()[0]
        if x == doel:
            return
        time.sleep(.2)
    raise AssertionError(f'{vraag}: {x}, verwacht {doel}')


def beheer(ww):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{POORT}/beheer', urllib.parse.urlencode({'ww': ww}).encode(), timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def ok(t):
    print('ok ', t, flush=True)


def main():
    with psycopg.connect(DB, autocommit=True) as c:
        c.execute('drop schema public cascade; create schema public')
    p = start()
    sp, ik = speel(['=Anna', 'Bram'])
    time.sleep(31)                                     # een ronde telt pas mee na 30 seconden
    api('stop', **ik[0])
    wacht('select count(*) from resultaten', 2)
    codes = [s['profiel'] for s in sp]
    for i in ik:
        api('stand', **i)
    with psycopg.connect(DB) as c:
        rijen = c.execute('select s.naam, r.punten, r.woorden, r.gewonnen from resultaten r join spelers s on s.merk = r.speler order by naam').fetchall()
        alles = str(c.execute('select * from spelers').fetchall())
        assert c.execute('select max(stappen) from vijverpad').fetchone()[0] >= 1
        c.execute('select * from kisten').fetchall()
    assert [x[2:] for x in rijen] == [(4, True), (2, False)], rijen
    assert not any(k in alles for k in codes)
    ok('ronde bewaard, profielcodes onleesbaar')
    lijst = api('scores', **ik[0])['lijst']
    assert len(lijst) == 2
    assert api('doop', **ik[0], boot='De Zatte Karper', vlag=[1, 6, 3, 2])['beeld']['boot'] == 'De Zatte Karper'
    assert 'fout' in api('doop', **ik[1], boot='Overname', vlag=[1, 6, 3, 2])          # enkel de host
    assert 'fout' in api('doop', **ik[0], boot='De Zatte Karper', vlag=[1, 6, 99, 2])
    wacht('select count(*) from boten', 1)
    g, rec = api('geschiedenis', **ik[0]), api('records', **ik[1])
    assert g['rondes'] == 1 and g['rivalen'][0][0] == 'Bram' and g['rivalen'][0][3] == 1, g
    assert rec['vast'] and rec['rondes'] == 1 and rec['meeste'][0] == '=Anna' and rec['meeste'][2] == 4 and rec['comeback'] is None, rec
    ok('eigen boot, geschiedenis en clubrecords')

    api('stijl', **ik[0], wat='kleur', waarde=7)
    stop(p)                                            # meteen afsluiten: wat klaarstond moet nog weg
    with psycopg.connect(DB) as c:
        assert c.execute("select stijl->'kleur' from spelers where naam = '=Anna'").fetchone()[0] == 7
    p = start()
    a = api('account', profiel=codes[0])['account']
    assert a['naam'] == '=Anna' and a['stap'] >= 1, a
    ok('na een herstart is het account terug, zonder hulp van een toestel')
    assert api('scores', **(lambda j: {'code': c1, 'id': j['id'], 'token': j['token']})(api('join', code=(c1 := api('boot')['code']), naam='x')))['lijst'] == lijst
    ok('ranglijst is na een herstart dezelfde')
    j = api('join', code=ik[0]['code'], naam='=Anna', profiel=codes[0])
    zelf = {'code': ik[0]['code'], 'id': j['id'], 'token': j['token']}
    assert j['beeld']['boot'] == 'De Zatte Karper' and j['beeld']['vlag'] == [1, 6, 3, 2], j['beeld']['boot']
    assert api('geschiedenis', **zelf) == g and api('records', **zelf) == rec
    assert api('jaar', **zelf)['rondes'] == 1 if j['beeld']['jaar'] else 'fout' in api('jaar', **zelf)
    ok('na een herstart: zelfde boot met vlag, geschiedenis en records')

    j = api('join', code=ik[1]['code'], naam='Bram', profiel=codes[1])
    bram = {'code': ik[1]['code'], 'id': j['id'], 'token': j['token']}
    oude_kaart, gb = j['beeld']['prof']['kaart'], api('geschiedenis', **bram)
    assert j['beeld']['prof']['alles'] >= 1 and api('wisalles', **bram, zeker='opnieuw')['beeld']['prof']['alles'] == 0
    stop(p)
    p = start()
    a = api('account', profiel=codes[1], kaart=oude_kaart)['account']
    assert a['naam'] == 'Bram' and a['stap'] == 0, a
    j = api('join', code=ik[1]['code'], naam='Bram', profiel=codes[1], kaart=oude_kaart)
    assert j['beeld']['prof']['alles'] == 0
    assert api('geschiedenis', code=ik[1]['code'], id=j['id'], token=j['token']) == gb
    ok('opnieuw beginnen blijft na een herstart, de geschiedenis ook')

    s, b = beheer(WW)
    assert s == 200, b
    z = zipfile.ZipFile(io.BytesIO(b))
    r = list(csv.reader(io.StringIO(z.read('resultaten.csv').decode('utf-8-sig')), delimiter=';'))
    assert len(r) == 3 and r[1][4] == "'=Anna" and r[1][8] == 'ja', r
    assert not any(k.encode() in z.read(n) for k in codes for n in z.namelist())
    ok('reservekopie: ' + ', '.join(z.namelist()))
    for _ in range(10):
        assert beheer('fout')[0] == 403
    assert beheer(WW)[0] == 403
    ok('fout wachtwoord geweigerd, na 10 pogingen op slot')

    assert api('wisaccount', profiel=codes[1])['gewist']
    wacht('select count(*) from spelers', 1)
    wacht('select count(*) from resultaten', 1)
    stop(p, hard=True)
    p = start()
    j = api('join', code=api('boot')['code'], naam='Bram', profiel=codes[1], kaart=KAART['b'])
    assert j['profiel'] != codes[1]
    ok('gewist account blijft weg, ook met een oude kopie op een toestel')
    stop(p)

    # Overzetten: de database is leeg, het toestel heeft nog een kopie
    with psycopg.connect(DB, autocommit=True) as c:
        c.execute('drop schema public cascade; create schema public')
    p = start()
    j = api('join', code=api('boot')['code'], naam='=Anna', profiel=codes[0], kaart=KAART['a'])
    assert j['profiel'] == codes[0]
    wacht("select count(*) from spelers where naam = '=Anna'", 1)
    ok('bestaand account staat na het meedoen in de database')
    stop(p)

    # Onbereikbaar bij de start: het spel werkt gewoon, en de log verklapt niets
    t = time.time()
    p = start('postgresql://ik:geheimpje@127.0.0.1:1/niets')
    assert time.time() - t < 8
    j = api('join', code=api('boot')['code'], naam='=Anna', profiel=codes[0], kaart=KAART['a'])
    assert j['profiel'] == codes[0]
    assert beheer(WW)[0] == 503
    stop(p)
    assert 'geheimpje' not in p.log() and 'niet bereikbaar' in p.log(), p.log()
    ok('zonder bereikbare database speelt het spel gewoon door')
    for db, sleutel in (('', 'vast'), ('onzin', 'vast'), (DB, '')):
        p = start(db, sleutel, RENDER_SERVICE_ID='')
        assert 'code' in api('boot')
        stop(p)
    ok('zonder of met foute instelling start het spel ook')
    print('Alles geslaagd')


KAART = {}
_api = api


def api(actie, **d):                                   # onthoudt de kopie die een toestel zou bewaren
    r = _api(actie, **d)
    k = ((r.get('beeld') or {}).get('prof') or {}).get('kaart')
    if k:
        import base64
        naam = json.loads(base64.b64decode(k[32:]))[1]['naam']
        if naam in ('=Anna', 'Bram'):
            KAART.setdefault('a' if naam == '=Anna' else 'b', k)
            KAART['a' if naam == '=Anna' else 'b'] = k
    return r


if __name__ == '__main__':
    main()
