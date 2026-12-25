"""Bewaart het level van Stille Waters bij een account, zodat een speler het op een andere gsm terugvindt.

Dit is enkel een bewaarplaats: spelen in Stille Waters levert hier niets op, en omgekeerd ook niet.
  pas  het bewijs van de xp, getekend door Stille Waters: nummer.xp.handtekening. Deze server kan het niet namaken.
  bij  hoeveel losse xp, van voor de koppeling, al in de pas zit: {nummer: xp}
Wie een koppel kent, kan enkel dit level lezen en verhogen, nooit het account openen.
"""
import hashlib, hmac, re, time

S = None                                               # de spelserver, gekoppeld in server.py
PAS = re.compile(r'[0-9a-f-]{36}\.(\d{1,9})\.[0-9a-f]{40}')
NUMMER = re.compile(r'[0-9a-f-]{36}')
MAX_BIJ = 50


def _teken(code):
    return hmac.new(S.SLEUTEL, b'level' + code.encode(), hashlib.sha256).hexdigest()[:40]


def koppel(code):
    v = S.PROFIELEN.get(code)
    if not v:
        raise S.Fout('Dit account is hier niet gevonden.')
    return f"{v['id']}.{_teken(code)}"


def _zoek(k):
    nummer, _, teken = k.partition('.') if isinstance(k, str) and k.isascii() else ('', '', '')
    return next((c for c, v in S.PROFIELEN.items() if v['id'] == nummer and hmac.compare_digest(_teken(c), teken)), None)


def xp(sw):
    m = PAS.fullmatch(str((sw or {}).get('pas')))
    return int(m[1]) if m else -1


def beste(a, b):
    """Twee kopieen van hetzelfde account: xp gaat nooit achteruit."""
    if not a or not b:
        return a or b
    n = a['bij'] | b['bij']
    return {'pas': max(a, b, key=xp)['pas'], 'bij': {k: max(a['bij'].get(k, 0), b['bij'].get(k, 0)) for k in n}}


def verwerk(d):
    if S.OPSLAG and not S.OPSLAG.geladen:
        return {'wacht': True}
    code = _zoek(d.get('koppel'))
    if not code:
        return {'onbekend': True}
    v = S.PROFIELEN[code]
    if 'pas' in d:
        bij = d.get('bij')
        if not isinstance(d['pas'], str) or not PAS.fullmatch(d['pas']) or not isinstance(bij, dict) or len(bij) > MAX_BIJ or not all(
                NUMMER.fullmatch(k) and type(n) is int and 0 <= n < 10**9 for k, n in bij.items()):
            raise S.Fout('Dit level klopt niet.')
        nieuw = beste(v['sw'], {'pas': d['pas'], 'bij': bij})
        if nieuw != v['sw']:
            v['sw'], v['t'] = nieuw, time.time()
            S.bewaar_scores(code)
    return {'pas': (v['sw'] or {}).get('pas'), 'bij': (v['sw'] or {}).get('bij', {})}
