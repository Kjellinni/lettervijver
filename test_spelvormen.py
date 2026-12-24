"""Speelt alle spelvormen na zonder scherm en met nagebootste tijd:  python test_spelvormen.py"""
import os, random, tempfile, types

os.environ['LV_SCORES'] = tempfile.mktemp()
import server as S

echt, NU = S.time, [1766600000.0]
S.time = types.SimpleNamespace(**{k: getattr(echt, k) for k in dir(echt) if not k.startswith('__')})
S.time.time = lambda: NU[0]
S.time.localtime = lambda t=None: echt.localtime(NU[0] if t is None else t)
_maak = S.maak_bord


def maak_bord(n, m):                                   # het zoeken naar een goed bord telt in echte seconden
    S.time.time = echt.time
    try:
        return _maak(n, m)
    finally:
        S.time.time = lambda: NU[0]


S.maak_bord = maak_bord


def boot(spel, n, **inst):
    code = S.verwerk('boot', {})['code']
    ps = [S.verwerk('join', {'code': code, 'naam': f'S{i}', 'dier': 'eend', 'toestel': f't{i}'}) for i in range(n)]
    ik = [{'code': code, 'id': p['id'], 'token': p['token']} for p in ps]
    for k, v in inst.items():
        S.verwerk('inst', {**ik[0], 'naam': k, 'waarde': v})
    S.verwerk('spel', {**ik[0], 'spel': spel})
    assert S.SESSIES[code].inst['spel'] == spel
    return S.SESSIES[code], ik


def stap(ik, sec):
    """Laat de tijd lopen, met iedereen verbonden."""
    for _ in range(max(1, round(sec))):
        NU[0] += sec / max(1, round(sec))
        b = [S.verwerk('stand', i)['beeld'] for i in ik]
    return b


def pad(s, w):
    B, n = S.buren(s.inst['bord']), len(s.bord)

    def ga(i, k, p):
        if not w.startswith(s.bord[i], k) or i in p:
            return None
        p, k = p + [i], k + len(s.bord[i])
        return p if k == len(w) else next((x for j in B[i] if (x := ga(j, k, p))), None)
    return next(x for i in range(n) if (x := ga(i, 0, [])))


def leg(s, i, w):
    return S.verwerk('woord', {**i, 'pad': pad(s, w)})['antwoord']


def mis(actie, d):
    try:
        S.verwerk(actie, d)
    except S.Fout as e:
        return str(e)
    raise AssertionError(f'{actie} had geweigerd moeten worden')


def einde(s, ik):
    """Tot voorbij de onthulling. Controleert dat de onthulde punten kloppen met de rondescore."""
    while s.fase in ('spel', 'veiling', 'wijs'):
        stap(ik, 1)
    u = s.uitslag
    som = dict.fromkeys(u['vooraf'], 0)
    for _, wie, *_ in u['lijst']:
        for i, pt in wie:
            som[i] += pt
    for i, pt in som.items():
        assert s.spelers[i].ronde == pt, (s.inst['spel'], i, pt, s.spelers[i].ronde)
    assert len(u['gew']) == len(u['lijst'])
    NU[0] += 400
    return stap(ik, 1), u


def vlotten():
    for n in (4, 5, 6, 7, 18):
        s, ik = boot('vlotten', n)
        S.verwerk('start', ik[0])
        v = s.m['vlot']
        assert sorted(sum(v, [])) == sorted(i['id'] for i in ik) and sorted(map(len, v)) == [2] * (n // 2 - n % 2) + [3] * (n % 2), v
        stap(ik, 9)
        ws = sorted(w for w in s.oplos if s.goud not in pad(s, w))
        a, b = (next(x for x in ik if x['id'] == i) for i in v[0][:2])
        c = next(x for x in ik if x['id'] == v[1][0])
        assert leg(s, a, ws[0])['ok'] and leg(s, a, ws[1])['ok'] and leg(s, b, ws[2])['ok']
        assert leg(s, b, ws[0]).get('al') and leg(s, c, ws[0])['ok']
        x = S.verwerk('stand', b)['beeld']
        samen = sum(map(S.punten, ws[:3]))
        assert x['spel']['pt'] == samen and x['spel']['n'] == 3 and x['spel']['mijn'] == v[0]
        assert {q['ronde'] for q in x['spelers'] if q['id'] in v[0]} == {samen}
        laat = S.verwerk('join', {'code': s.code, 'naam': 'Laat', 'toestel': 'x'})
        assert 'volgende ronde' in leg(s, {'code': s.code, 'id': laat['id'], 'token': laat['token']}, ws[3])['waarom']
        _, u = einde(s, ik)
        assert u['afloop']['wie'] == v[0] and s.spelers[a['id']].ronde == s.spelers[b['id']].ronde == samen
        assert len(next(x for x in u['lijst'] if x[0] == ws[1])[1]) == len(v[0]) and u['gedeeld'] == 1
        S.verwerk('start', ik[0])                      # tweede ronde: de koploper vaart met de laatste
        top = max(s.spelers.values(), key=lambda p: p.totaal).totaal
        assert all(sum(s.spelers[i].totaal == top for i in w) < 2 for w in s.m['vlot'] if len(w) == 2)
    # iemand vertrekt midden in de ronde
    s, ik = boot('vlotten', 4)
    S.verwerk('start', ik[0])
    stap(ik, 9)
    weg = next(x for x in ik if x['id'] == s.m['vlot'][0][1])
    S.verwerk('weg', weg)
    ik.remove(weg)
    leg(s, next(x for x in ik if x['id'] == s.m['vlot'][0][0]), min(s.oplos))
    einde(s, ik)


def omgekeerd():
    for m, waarde in ((3, {3: 5, 4: 3, 5: 2, 6: 1, 7: 1, 8: 1}), (4, {4: 5, 5: 3, 6: 2, 7: 1, 8: 1})):
        s, ik = boot('omgekeerd', 2, min=m, goud=False)
        S.verwerk('start', ik[0])
        stap(ik, 9)
        for n, pt in waarde.items():
            w = next((w for w in s.oplos if len(w) == n), None)
            if w:
                assert leg(s, ik[0], w)['punten'] == pt
        einde(s, ik)


def ketting():
    for _ in range(15):
        s, ik = boot('ketting', 3)
        S.verwerk('start', ik[0])
        stap(ik, 9)
        n, na, had, vrij = 0, '', set(), 0
        while n < 60:
            over = [w for w in s.oplos if w not in had]
            kan = [w for w in over if not na or S.tegels(w)[0] == na]
            x = S.verwerk('stand', ik[0])['beeld']['spel']
            assert x['na'] == (na if kan else '') and x['n'] == n, (x, na, n)
            if not kan:
                vrij += 1
                kan = over
            elif na:
                fout = next((w for w in over if S.tegels(w)[0] != na), None)
                if fout:
                    a = leg(s, ik[0], fout)
                    assert not a['ok'] and na.upper() in a['waarom']
                p = s.spelers[ik[0]['id']]
                p.laatst, p.hint = NU[0] - 20, ''
                h = s.geef_hint(p)
                assert not h or S.tegels(h)[0] == na
            if not kan:
                break
            w = random.choice(kan)
            a = leg(s, ik[0], w)
            basis = S.punten(w) * (2 if a['goud'] else 1)
            assert a['ok'] and a['punten'] == basis + min(n, 5), (w, a, n)
            had.add(w)
            n, na = n + 1, S.tegels(w)[-1]
        S.verwerk('breek', ik[0])
        x = S.verwerk('stand', ik[0])['beeld']['spel']
        assert x['n'] == 0 and x['na'] == '' and x['max'] == n and x['top'] == [ik[0]['id'], n]
        leg(s, ik[1], min(s.oplos))
        _, u = einde(s, ik)
        assert u['afloop']['ketting'][0][0] == ik[0]['id'] and len(u['afloop']['ketting'][0][1]) == n
        k = u['afloop']['ketting'][0][1]
        assert len(set(k)) == n


def naar_bod(n=3, keuze=(30, 30, 90)):
    s, ik = boot('veiling', n)
    S.verwerk('start', ik[0])
    assert s.fase == 'veiling' and s.m['stap'] == 'tijd'
    assert not leg(s, ik[0], min(s.oplos))['ok']
    for i, t in zip(ik, keuze):
        assert S.verwerk('stand', i)['beeld']['spel']['bord'] is None
        S.verwerk('vtijd', {**i, 'tijd': t})
    b = stap(ik, 2)
    assert s.m['stap'] == 'kijk' and b[0]['spel']['bord'] == s.bord and b[0]['bord'] is None
    mis('bod', {**ik[0], 'n': 3})
    b = stap(ik, S.V_KIJK)
    assert s.m['stap'] == 'bied' and b[0]['spel']['bord'] is None
    return s, ik


def veiling():
    s, ik = naar_bod()
    assert s.m['duur_'] == 30
    S.verwerk('bod', {**ik[0], 'n': 2})
    assert 'hoger' in mis('bod', {**ik[1], 'n': 2}) and 'hoogste' in mis('bod', {**ik[0], 'n': 3})
    mis('bod', {**ik[1], 'n': 9999}), mis('bod', {**ik[1], 'n': 'x'}), mis('bod', {**ik[1], 'n': True})
    stap(ik, S.V_BIED - 2)
    S.verwerk('bod', {**ik[1], 'n': 3})                # op de valreep: er komt tijd bij
    stap(ik, 4)
    assert s.fase == 'veiling'
    stap(ik, 3)
    assert s.fase == 'spel' and s.m['wie'] == ik[1]['id'] and s.m['bod'] == 3
    S.verwerk('vgok', {**ik[0], 'ja': True}), S.verwerk('vgok', {**ik[2], 'ja': False}), S.verwerk('vgok', {**ik[1], 'ja': True})
    assert len(s.m['gok']) == 2
    stap(ik, 5)
    ws = sorted(s.oplos)
    assert 'hoogste bieder' in leg(s, ik[0], ws[0])['waarom']
    for w in ws[:3]:
        assert leg(s, ik[1], w)['ok']
    _, u = einde(s, ik)
    p = [s.spelers[i['id']].ronde for i in ik]
    assert u['afloop']['ok'] and p == [3, sum(map(S.punten, ws[:3])) + 5, 0], (p, u['afloop'])
    # niet gehaald
    s, ik = naar_bod(4, (45, 60, 60, 45))
    assert s.m['duur_'] in (45, 60)
    S.verwerk('bod', {**ik[2], 'n': 5})
    stap(ik, S.V_BIED + 5)
    S.verwerk('vgok', {**ik[0], 'ja': False})
    leg(s, ik[2], min(s.oplos))
    _, u = einde(s, ik)
    assert not u['afloop']['ok'] and [s.spelers[i['id']].ronde for i in ik] == [8, 5, 0, 5]
    # niemand biedt, niemand kiest een tijd
    s, ik = boot('veiling', 2)
    S.verwerk('start', ik[0])
    stap(ik, S.V_TIJD + 4 + S.V_KIJK + S.V_BIED + 1)
    assert s.fase == 'spel' and s.m['rik'] and s.m['bod'] == 3 and s.m['duur_'] == 60
    einde(s, ik)
    # bieder vertrekt tijdens het bieden, en een bieder vertrekt tijdens de ronde
    for tijdens in (False, True):
        s, ik = naar_bod()
        S.verwerk('bod', {**ik[2], 'n': 4})
        if tijdens:
            stap(ik, S.V_BIED + 6)
            assert s.fase == 'spel'
        S.verwerk('weg', ik.pop())
        _, u = einde(s, ik)
        assert u['afloop'].get('weg') if tijdens else u['afloop']['rik']
    # host stopt in elke stap
    for wacht in (0, 5, 16, 30, 50):
        s, ik = boot('veiling', 3)
        S.verwerk('start', ik[0])
        stap(ik, wacht + .1)
        S.verwerk('stop', ik[0])
        assert s.fase in ('uitslag', 'einde')
        einde(s, ik)


def oefenen():
    """Een oefenronde vanuit de lobby, tussen twee rondes met een lopende stemming, en na het laatste: alles staat daarna zoals ervoor."""
    import copy
    bewaard = []
    S.OPSLAG = types.SimpleNamespace(bewaar=lambda c: bewaard.append('acc'), ronde=lambda *a: bewaard.append('ronde'), is_gewist=lambda c: False, geladen=True)
    try:
        s, ik = boot('reiger', 4, rondes=5, teams=2)
        extra = []

        def foto():
            return copy.deepcopy((s.fase, s.ronde, s.sinds_stem, s.uitslag, s.historie, s.wie, s.gkist, s.achter, s.inst['spel'],
                                  {k: v for k, v in (s.stem or {}).items() if k != 'eind'}, S.PROFIELEN,
                                  [(p.totaal, p.ronde, p.woorden, p.alles, p.uniek, p.mis, p.nieuw, p.voor, p.team, p.klaar) for p in s.spelers.values() if p.id not in extra]))

        def oefen():
            voor, n = foto(), len(bewaard)
            S.verwerk('spel', {**ik[0], 'spel': 'oefen'})
            b = S.verwerk('start', ik[0])['beeld']
            assert b['fase'] == 'spel' and b['aftel'] and not b['telt'] and 'hints' not in S.verwerk('hint', ik[1])
            b = stap(ik, 9)[1]
            assert b['bord'] and 28 < b['over'] <= 30 and b['spel'] == {'oefen': True}
            h = S.verwerk('hint', ik[1])['hints']
            assert h and len(h) == len(set(h)) <= 80 and set(h) <= s.oplos and not set(h) & S.GEEN_HINT
            for w in h[:6]:
                assert leg(s, ik[1], w)['ok']
            leg(s, ik[2], h[0])
            assert [q['totaal'] for q in stap(ik, 1)[1]['spelers']][1] == sum(map(S.punten, h[:6]))
            return voor, n, h

        def klaar(voor, n, h):
            b = S.verwerk('stand', ik[1])['beeld']
            o = b['oefenuit']
            assert foto() == voor and len(bewaard) == n and s.bewaard is None
            assert o['samen'] == 6 and o['mijn'][0] == 6 and not set(o['mijn'][2]) & set(h[:6])
            stap(ik, 61)
            assert not S.verwerk('stand', ik[1])['beeld']['oefenuit']

        x = oefen()
        stap(ik, 31)
        klaar(*x)
        S.verwerk('inst', {**ik[0], 'naam': 'teams', 'waarde': 0})
        for _ in range(3):
            S.verwerk('spel', {**ik[0], 'spel': 'klassiek'})
            S.verwerk('start', ik[0])
            stap(ik, 9)
            for i in ik:
                for w in random.sample(sorted(s.oplos), 5):
                    leg(s, i, w)
            stap(ik, 40)
            einde(s, ik)
        assert s.fase == 'uitslag' and s.stem and not s.stem['klaar'] and S.STEM_TIJD
        assert 'oefen' not in s.stem['keuze'] and bewaard.count('ronde') == 3
        S.verwerk('stem', {**ik[1], 'spel': s.stem['keuze'][0]})
        x = oefen()
        j = S.verwerk('join', {'code': s.code, 'naam': 'Laat', 'toestel': 'laat'})      # wie tijdens het oefenen binnenkomt, doet gewoon mee
        extra.append(j['id'])
        S.verwerk('stop', ik[0])                       # de host mag ook vroeger stoppen
        assert foto()[0] == 'uitslag' and foto() == x[0] or len(S.PROFIELEN) == len(x[0][10]) + 1
        assert s.stem['stemmen'] and not s.stem['klaar'] and s.spelers[j['id']].ronde == 0
        stap(ik, S.STEM_TIJD + 1)
        assert s.stem['klaar']
        for _ in range(2):
            S.verwerk('spel', {**ik[0], 'spel': 'klassiek'})
            S.verwerk('start', ik[0])
            stap(ik, 9)
            einde(s, ik)
        assert s.fase == 'einde'
        x = oefen()
        S.verwerk('verwijder', {**ik[0], 'wie': ik[3]['id']})
        x[0][11].pop(3)
        stap(ik[:3], 31)
        assert s.fase == 'einde' and foto()[:10] == x[0][:10]
        assert S.verwerk('opnieuw', ik[0])['beeld']['fase'] == 'lobby'
        S.verwerk('spel', {**ik[0], 'spel': 'oefen'})   # iemand alleen
        s, ik = boot('oefen', 1)
        S.verwerk('start', ik[0])
        stap(ik, 60)
        assert s.fase == 'lobby' and s.inst['spel'] == 'klassiek'
    finally:
        S.OPSLAG = None


def alles():
    """Elke spelvorm drie rondes, met 1 tot 18 spelers die willekeurige woorden vinden, en een groot scherm dat meekijkt."""
    for spel, minst in S.MODI.items():
        if spel == 'oefen':                            # geen echte ronde, zie oefenen()
            continue
        for n in {minst, 5, 18}:
            if n < minst:
                continue
            s, ik = boot(spel, n, **({'bord': 5} if n == 5 else {}))
            tv = S.verwerk('join', {'code': s.code, 'kijker': True, 'toestel': 'tv'})
            tv = {'code': s.code, 'id': tv['id'], 'token': tv['token']}
            for ronde in range(3):
                S.verwerk('spel', {**ik[0], 'spel': spel})
                S.verwerk('start', ik[0])
                while s.fase in ('spel', 'veiling', 'wijs'):
                    stap([*ik, tv], 1)
                    if s.fase == 'veiling' and s.m['stap'] == 'bied' and random.random() < .2:
                        try:
                            S.verwerk('bod', {**random.choice(ik), 'n': (s.m['hoog'] or [0, 0])[1] + random.randint(1, 3)})
                        except S.Fout:
                            pass
                    if s.fase == 'spel':
                        for i in ik:
                            if random.random() < .3 and s.oplos and NU[0] >= s.start:
                                leg(s, i, random.choice(sorted(s.oplos)))
                b, u = einde(s, [*ik, tv])
                assert b[0]['uitslag']['kop'] is not None
            assert s.fase == 'einde'


def sfeer():
    s, ik = boot('klassiek', 2)
    S.verwerk('emoji', {**ik[0], 'e': 1})
    assert not s.emo                                   # enkel tijdens de onthulling
    S.verwerk('start', ik[0])
    stap(ik, 9)
    for w in sorted(s.oplos)[:9]:
        leg(s, ik[1], w)
    S.verwerk('stop', ik[0])
    for e in (0, 0, 99, 'x', 3):
        S.verwerk('emoji', {**ik[0], 'e': e})
    assert [x[1] for x in s.emo] == [0]
    assert S.verwerk('stand', ik[1])['beeld']['emo']
    tv = S.verwerk('join', {'code': s.code, 'kijker': True, 'toestel': 'tv'})
    assert tv['beeld']['emo'] and not S.verwerk('stand', ik[1])['beeld']['emo']      # met een groot scherm blijft de gsm rustig
    mis('doop', {**ik[1], 'boot': 'De Kapers', 'vlag': [0, 1, 2, -1]})
    for naam, vlag in (('', [0, 1, 2, 3]), ('Ok boot', [0, 1, 9, 0]), ('Ok boot', None), ('kut', [0, 1, 1, 1])):
        mis('doop', {**ik[0], 'boot': naam, 'vlag': vlag})
    b = S.verwerk('doop', {**ik[0], 'boot': '  De <b>Kapers  ', 'vlag': [0, 1, 2, -1]})['beeld']
    assert b['boot'] == 'De <b>Kapers' and b['vlag'] == [0, 1, 2, -1]
    S.SESSIES.clear()                                  # server herstart
    assert S.verwerk('wacht', {'code': s.code})['er'] and S.verwerk('join', {'code': s.code, 'naam': 'A'})['beeld']['boot'] == 'De <b>Kapers'
    mis('records', {**ik[0]})


for f in (vlotten, omgekeerd, ketting, veiling, oefenen, sfeer, alles):
    f()
    print('ok ', f.__name__, flush=True)
