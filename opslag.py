"""Bewaart accounts, rondes en resultaten in een Postgres-database, bijvoorbeeld bij Neon.

De spelserver blijft met zijn eigen geheugen werken en wacht nooit op de database. Een aparte draad schrijft wijzigingen
kort nadien weg. Is de database onbereikbaar, dan blijft alles in de wachtrij staan tot het wel lukt.
"""
import base64, collections, csv, hashlib, hmac, io, json, re, secrets, threading, time, uuid, zipfile

import psycopg
from psycopg.types.json import Jsonb

TABELLEN = """
create table if not exists spelers (
  merk text primary key,                -- vaste vingerafdruk van de profielcode
  code text not null,                   -- de profielcode zelf, versleuteld
  id text not null, naam text not null, dier text not null,
  stijl jsonb not null, profiel jsonb not null,
  t double precision not null, bijgewerkt timestamptz not null default now());
create table if not exists rondes (
  id uuid primary key, datum timestamptz not null, boot text not null, bootnaam text not null, nummer int not null,
  spelvorm text not null, zijde int not null, rooster text not null, minimum int not null, duur int not null);
create table if not exists resultaten (
  ronde uuid not null references rondes on delete cascade, speler text not null references spelers on delete cascade,
  punten int not null, woorden int not null, langste text not null, gewonnen boolean not null, primary key (ronde, speler));
create index if not exists resultaten_speler on resultaten (speler);
create table if not exists gewist (merk text primary key, op timestamptz not null default now());
create or replace view vijverpad as select id, naam, (profiel->>'schelpen')::int as stappen, profiel->'seizoen' as seizoen,
  profiel->'dag' as dagopdracht, profiel->'week' as weekopdracht, profiel->'mijl' as mijlpalen from spelers;
create or replace view kisten as select id, naam, profiel->'items' as items, profiel->'dicht' as dichte_kisten,
  profiel->'kist' as legendarische_kist from spelers;
"""
BEWAAR_SPELER = """
insert into spelers (merk, code, id, naam, dier, stijl, profiel, t) values (%s, %s, %s, %s, %s, %s, %s, %s)
on conflict (merk) do update set code = excluded.code, id = excluded.id, naam = excluded.naam, dier = excluded.dier,
  stijl = excluded.stijl, profiel = excluded.profiel, t = excluded.t, bijgewerkt = now()
where spelers.t <= excluded.t"""


def zoek_url(tekst):
    """De verbindingssleutel, ook als iemand het hele psql-commando van Neon plakte."""
    m = re.search(r'postgres(?:ql)?://[^\s\'"]+', tekst or '')
    return m and m.group(0)


def soort_fout(e):
    """Enkel de soort fout: de volledige tekst kan stukken van de sleutel bevatten."""
    return f'{type(e).__name__} {getattr(e, "sqlstate", None) or ""}'.strip()


class Opslag:
    def __init__(self, url, sleutel, slot, profielen, neem_over, vergeet):
        self.url, self.sleutel, self.slot, self.profielen, self.neem_over, self.vergeet = url, sleutel, slot, profielen, neem_over, vergeet
        self.vuil, self.weg, self.rondes = set(), set(), collections.deque(maxlen=5000)
        self.gewist = set()                            # vingerafdrukken van verwijderde accounts
        self.geladen, self.fout, self.laatst = False, None, None
        self.sein, self.stop = threading.Event(), False
        self.draad = threading.Thread(target=self._werk, daemon=True)

    # ---- Aangeroepen door de spelserver, altijd binnen het slot. Deze functies wachten nergens op. ----
    def bewaar(self, codes):
        self.vuil.update(codes)
        self.sein.set()

    def wis(self, code):
        self.vuil.discard(code)
        self.weg.add(code)
        self.gewist.add(self.merk(code))
        self.sein.set()

    def is_gewist(self, code):
        return bool(self.gewist) and self.merk(code) in self.gewist

    def ronde(self, gegevens, resultaten):
        """gegevens: boot, bootnaam, nummer, spelvorm, zijde, rooster, minimum, duur. resultaten: [code, punten, woorden, langste, gewonnen]."""
        self.rondes.append((uuid.uuid4(), time.time(), gegevens, [(self.merk(c), *r) for c, *r in resultaten]))
        self.bewaar([c for c, *_ in resultaten])

    # ---- Profielcodes: wie een code kent, kan met dat account spelen. Daarom staan ze nooit leesbaar in de database. ----
    def merk(self, code):
        return hmac.new(self.sleutel, b'merk' + code.encode(), hashlib.sha256).hexdigest()[:32]

    def _stroom(self, n, lengte):
        return hashlib.shake_256(self.sleutel + b'code' + n).digest(lengte)

    def versleutel(self, code):
        n = secrets.token_bytes(12)
        return base64.b64encode(n + bytes(x ^ y for x, y in zip(code.encode(), self._stroom(n, len(code))))).decode()

    def ontsleutel(self, tekst, merk):
        try:
            b = base64.b64decode(tekst)
            code = bytes(x ^ y for x, y in zip(b[12:], self._stroom(b[:12], len(b) - 12))).decode()
        except ValueError:
            return None
        return code if hmac.compare_digest(self.merk(code), merk) else None

    # ---- Verbinding ----
    def verbind(self):
        # Neon laat verbindingen via een tussenstation lopen: dat kan niet overweg met voorbereide opdrachten
        return psycopg.connect(self.url, connect_timeout=8, prepare_threshold=None, application_name='lettervijver',
                               keepalives_idle=10, keepalives_interval=5, keepalives_count=3, tcp_user_timeout=20000)      # een dode lijn valt vanzelf weg

    def begin(self, wachttijd=10):
        """Laadt eerst alles, maar houdt het spel niet langer op dan de wachttijd."""
        self.draad.start()
        self.sein.set()
        einde = time.time() + wachttijd
        while not self.geladen and not self.fout and time.time() < einde:
            time.sleep(.05)

    def sluit(self, wachttijd=20):
        """Bij het afsluiten: schrijf nog weg wat klaarstaat."""
        self.stop = True
        self.sein.set()
        self.draad.join(wachttijd)

    def _werk(self):
        pauze = 5
        while True:
            self.sein.wait()
            if self.geladen and not self.stop:
                time.sleep(1)                          # verzamel wat kort na elkaar komt in een keer
            self.sein.clear()
            try:
                self._rond()
                self.fout, pauze = None, 5
            except Exception as e:                     # nooit laten stoppen: de volgende poging kan wel lukken
                if not self.fout:
                    print('Database even niet bereikbaar:', soort_fout(e), flush=True)
                self.fout = soort_fout(e)
                if self.stop:
                    return
                einde = time.time() + pauze
                while time.time() < einde and not self.stop:
                    time.sleep(.2)
                pauze = min(pauze * 2, 300)
                self.sein.set()
            if self.stop and not self.sein.is_set():
                return

    def _rond(self):
        with self.verbind() as c:
            if not self.geladen:                       # nooit schrijven voor alles geladen is, anders kan iets ouds iets nieuws vervangen
                self._laad(c)
            with self.slot:
                weg, vuil = set(self.weg), {k for k in self.vuil if k in self.profielen and k not in self.weg}
                rijen = [(k, json.dumps(self.profielen[k], ensure_ascii=False)) for k in vuil]
                rondes = list(self.rondes)
                self.vuil.clear()
            try:
                self._schrijf(c, rijen, weg, rondes)
                c.commit()
            except Exception:
                with self.slot:
                    self.vuil |= vuil - self.weg
                raise
            with self.slot:
                self.weg -= weg
                klaar = {r[0] for r in rondes}
                while self.rondes and self.rondes[0][0] in klaar:
                    self.rondes.popleft()
            if rijen or weg or rondes:
                self.laatst = time.time()

    def _laad(self, c):
        with c.transaction():
            c.execute('select pg_advisory_xact_lock(726353)')      # twee servers maken de tabellen nooit tegelijk
            c.execute(TABELLEN)
        gewist = {m for m, in c.execute('select merk from gewist')}
        rijen = c.execute('select merk, code, profiel from spelers').fetchall()
        vreemd = 0
        with self.slot:
            self.gewist |= gewist
            for code in [k for k in self.profielen if self.merk(k) in self.gewist]:
                self.vergeet(code)
            gelijk = set()
            for merk, code, v in rijen:
                code = self.ontsleutel(code, merk)
                if code:
                    self.neem_over(code, v)
                    if code in self.profielen and self.profielen[code]['t'] == v['t']:
                        gelijk.add(code)
                else:
                    vreemd += 1
            self.geladen = True
            # ook wat enkel hier stond, maar niet wat net uit de database komt
            self.vuil = (self.vuil | {k for k, v in self.profielen.items() if v['schelpen'] or v['rondes'] or v['dag']}) - gelijk
        print(f'Database verbonden: {len(rijen)} accounts geladen.' + (f' {vreemd} accounts horen bij een andere sleutel.' if vreemd else ''), flush=True)

    def _schrijf(self, c, rijen, weg, rondes):
        for code, j in rijen:
            v = json.loads(j)
            self._los(c, BEWAAR_SPELER, (self.merk(code), self.versleutel(code), v['id'], v['naam'], v['dier'], Jsonb(v['stijl']), Jsonb(v), v['t']))
        for code in weg:
            c.execute('insert into gewist (merk) values (%s) on conflict do nothing', (self.merk(code),))
            c.execute('delete from spelers where merk = %s', (self.merk(code),))
        for nr, t, g, res in rondes:
            if self._los(c, 'insert into rondes values (%s, to_timestamp(%s), %s, %s, %s, %s, %s, %s, %s, %s) on conflict do nothing',
                         (nr, t, *(g[k] for k in ('boot', 'bootnaam', 'nummer', 'spelvorm', 'zijde', 'rooster', 'minimum', 'duur')))):
                for r in res:                          # een account dat intussen gewist is, krijgt geen resultaat meer
                    self._los(c, 'insert into resultaten select %s, merk, %s, %s, %s, %s from spelers where merk = %s on conflict do nothing', (nr, *r[1:], r[0]))

    @staticmethod
    def _los(c, sql, waarden):
        """Een rij die de database weigert, mag de rest niet tegenhouden."""
        try:
            with c.transaction():
                c.execute(sql, waarden)
            return True
        except (psycopg.DataError, psycopg.IntegrityError) as e:
            print('Rij niet bewaard:', soort_fout(e), flush=True)
            return False

    # ---- Reservekopie voor op de pc ----
    def kopie(self, ranglijst):
        """Zip met tabellen voor Excel, en alles samen in een bestand waarmee de database opnieuw gevuld kan worden."""
        with self.verbind() as c:
            c.execute('set transaction isolation level repeatable read read only')
            spelers = c.execute('select merk, code, id, naam, dier, profiel, t from spelers order by naam').fetchall()
            rondes = c.execute("select id::text, to_char(datum at time zone 'Europe/Brussels', 'YYYY-MM-DD HH24:MI'), bootnaam, nummer, spelvorm, zijde, rooster, minimum, duur, boot, extract(epoch from datum)::float8 from rondes order by datum").fetchall()
            res = c.execute('select ronde::text, speler, punten, woorden, langste, gewonnen from resultaten').fetchall()
            gewist = [m for m, in c.execute('select merk from gewist')]
        naam, ronde = {s[0]: s[3] for s in spelers}, {r[0]: r for r in rondes}
        res.sort(key=lambda r: (ronde[r[0]][10], r[0], -r[2]))
        uit = io.BytesIO()
        with zipfile.ZipFile(uit, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('ranglijst.csv', blad(['Plaats', 'Naam', 'Score', 'Rondes', 'Gewonnen', 'Woorden', 'Langste woord'],
                       [[i, r['naam'], r['score'], r['rondes'], r['winst'], r['woorden'], r['langste']] for i, r in enumerate(ranglijst, 1)]))
            z.writestr('spelers.csv', blad(['Naam', 'Dier', 'Stappen op het Vijverpad', 'Aantal items', 'Dichte kisten'],
                       [[s[3], s[4], s[5].get('schelpen', 0), len(s[5].get('items', [])), len(s[5].get('dicht', []))] for s in spelers]))
            z.writestr('resultaten.csv', blad(['Datum', 'Boot', 'Ronde', 'Spelvorm', 'Naam', 'Punten', 'Woorden', 'Langste woord', 'Gewonnen'],
                       [[*ronde[r[0]][1:5], naam[r[1]], *r[2:5], 'ja' if r[5] else 'nee'] for r in res]))
            z.writestr('alles.json', json.dumps({'versie': 1, 'spelers': spelers, 'rondes': rondes, 'resultaten': res, 'gewist': gewist}, ensure_ascii=False))
        return uit.getvalue()


def blad(kop, rijen):
    """CSV die Excel in het Nederlands meteen goed opent. Een naam mag nooit als formule gelezen worden."""
    f = io.StringIO()
    w = csv.writer(f, delimiter=';')
    w.writerow(kop)
    w.writerows([["'" + x if isinstance(x, str) and x[:1] in tuple('=+-@') and x else x for x in r] for r in rijen])
    return '\ufeff' + f.getvalue()
