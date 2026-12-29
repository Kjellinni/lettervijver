// Tekenvijver in de browser. De poppetjes, $ en esc komen uit /figuren.js, dus uit index.html.
const { KL } = Verslag;                                // dezelfde kleuren en diktes als in de galerij en het avondverslag
const KLN = ['Gom', 'Zwart', 'Grijs', 'Bruin', 'Rood', 'Oranje', 'Geel', 'Groen', 'Donkergroen', 'Lichtblauw', 'Blauw', 'Paars', 'Roze'];
const { DIK } = Verslag, KOST = [1, 1.5, 2.5], INKT = 12000, BIJ = 120, STIP = 12;
const lok = { get: k => { try { return localStorage.getItem(k) } catch { return null } }, set: (k, v) => { try { localStorage.setItem(k, v) } catch { } } };
const ses = { get: k => { try { return sessionStorage.getItem(k) } catch { return null } }, set: (k, v) => { try { v == null ? sessionStorage.removeItem(k) : sessionStorage.setItem(k, v) } catch { } } };
let ik = null, B = null, spelers = [], eind = 0, ooit = false, wk = 0, tekenHier = ses.get('tv-hier') === '1';
const zet = (id, h) => { const e = $(id); if (e.dataset.h !== h) { e.dataset.h = h; e.innerHTML = h } };
const wie = id => spelers.find(p => p.id === id);
const poppetje = p => typeof tvDier === 'function' && p ? tvDier(p) : '<span class="dier" style="--k:#a5e6d5"></span>';

// ---- Geluid ----
let ac, stil = ses.get('lv-stil') === '1';
function toon(fs, type = 'sine', d = .11) {
  if (stil) return;
  try {
    ac ??= new AudioContext; ac.resume();
    fs.forEach((f, i) => { const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime + i * d * .8; o.type = type; o.frequency.value = f; g.gain.setValueAtTime(.12, t); g.gain.exponentialRampToValueAtTime(.001, t + d * 1.8); o.connect(g).connect(ac.destination); o.start(t); o.stop(t + d * 2) });
  } catch { }
}
const stilKnop = () => { $('stil').innerHTML = `<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9v6h4l5 4V5L8 9z" fill="currentColor"/><path d="${stil ? 'M17 9l5 6M22 9l-5 6' : 'M17 9q3 3 0 6M20 6q5 6 0 12'}"/></svg>`; $('stil').setAttribute('aria-label', stil ? 'Geluid aanzetten' : 'Geluid uitzetten') };
$('stil').onclick = () => { stil = !stil; ses.set('lv-stil', stil ? '1' : '0'); stilKnop(); toon([523]) }; stilKnop();

// ---- Verbinding ----
async function api(actie, d = {}) {
  const c = new AbortController, t = setTimeout(() => c.abort(), 6000);
  try {
    const r = await fetch('/api/' + actie, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code: ik?.code, id: ik?.id, token: ik?.token, ...d }), signal: c.signal }), j = await r.json();
    netOk(); if (!r.ok) throw Object.assign(Error(j.fout), { spel: true, terug: j.terug, weg: j.weg }); return j;
  } finally { clearTimeout(t) }
}
let mt = 0, kwijt = 0;
function meld(t, ms = 3000) { clearTimeout(mt); $('net').textContent = t; $('net').hidden = false; if (ms) mt = setTimeout(() => $('net').hidden = true, ms) }
function netOk() { if (kwijt) { kwijt = 0; meld('Weer verbonden', 1500) } }
let volg = 0, klaar = 0;
async function doe(actie, d = {}) {
  if (!ik) return;
  const nr = ++volg, mijn = ik;
  try {
    const wil = !B || ziet(), j = await api('teken_' + actie, { merk: B?.merk, ...(wil ? { vanaf: ops.length, nr: opsNr } : {}), ...d });
    if (j.beeld && ik === mijn && nr > klaar) { klaar = nr; toonBeeld(j.beeld) }
    return j;
  } catch (e) {
    if (ik !== mijn) return;
    if (!e.spel) { if (!kwijt) kwijt = Date.now(); else if (Date.now() - kwijt > 2500) meld('Even geen verbinding. We proberen opnieuw.', 0); return }
    if (e.terug) return opnieuwIn();
    if (e.weg) return naarJoin(e.message);
    if (actie === 'open') { $('wu').textContent = e.message; return }           // daarna vraagt de pagina de stand, en die wijst de weg
    meld(e.message);
  }
}
let inst = null;
function opnieuwIn() {                                 // de server herstartte: zelfde boot, naam en dier
  return inst ??= (async () => {
    const o = ik;
    try { await stapIn(o.code, { naam: lok.get('lv-naam'), dier: lok.get('lv-dier'), profiel: o.prof, kaart: lok.get('lv-kaart'), kijker: o.prof === '', was: o.was, inst: o.inst }); meld('De boot was even weg. Je bent weer aan boord.') }
    catch (e) { if (e.spel) naarJoin(e.message) }
  })().finally(() => inst = null);
}
async function stapIn(code, d) {
  const j = await api('join', { ...d, code, toestel: toestel() }), kijkt = !!d.kijker, p = j.beeld.spelers.find(x => x.id === j.id);
  ik = { code, id: j.id, token: j.token, prof: kijkt ? '' : j.profiel, inst: j.beeld.inst }; ses.set('lv-ik', JSON.stringify(ik));
  if (!kijkt) { lok.set('lv-prof', j.profiel); lok.set('lv-naam', p.naam); lok.set('lv-dier', p.dier); if (j.beeld.prof?.kaart) lok.set('lv-kaart', j.beeld.prof.kaart) }
  history.replaceState(null, '', '/tekenvijver?s=' + code);
  B = null; ops = []; opsNr = 0; klaar = volg; await doe('open'); if (!B) await doe('stand'); plan(0);
}
const toestel = () => { let t = lok.get('lv-toestel'); if (!t) { t = [...crypto.getRandomValues(new Uint8Array(12))].map(x => x.toString(16).padStart(2, '0')).join(''); lok.set('lv-toestel', t) } return t };

// Hoe vaak we de stand vragen: snel wie de tekening ziet, traag wie enkel raadt
const ziet = () => !!B && (B.fase === 'toon' || B.fase === 'teken' && (B.tekenaar === B.ik || !B.speelt || !B.groot || tekenHier));
function tempo() { if (!B?.aan || document.hidden) return document.hidden ? 4000 : 1500; if (B.fase !== 'teken') return 1000; if (B.tekenaar === B.ik) return 1000; return !B.speelt ? 300 : ziet() ? 450 : 1000 }
function plan(ms) { clearTimeout(wk); wk = setTimeout(async () => { if (!ik) return; await doe('stand'); if (ik) plan(tempo()) }, ms) }
document.addEventListener('visibilitychange', () => { if (!document.hidden && ik) { plan(0); wakker() } });
let slot = null; async function wakker() { if (!ik || document.hidden || slot) return; try { slot = await navigator.wakeLock.request('screen'); slot.addEventListener('release', () => slot = null) } catch { } }

// ---- Aan boord ----
const rekening = () => { try { const l = JSON.parse(lok.get('lv-accounts')); const a = (Array.isArray(l) ? l : []).filter(x => x?.code).sort((x, y) => y.t - x.t)[0]; if (a) return a } catch { } const c = lok.get('lv-prof'); return c ? { code: c, naam: lok.get('lv-naam') || 'Speler', dier: lok.get('lv-dier') || 'eend', kleur: 0, kaart: lok.get('lv-kaart') } : null };
let mijnDier = 'eend', anders = false;
function naarJoin(fout = '') { if ($('md').open) $('md').close(); clearTimeout(wk); ik = B = null; ses.set('lv-ik', null); scherm('join'); $('jfout').textContent = fout; joinBeeld() }
function joinBeeld() {
  const a = anders ? null : rekening(); $('jnw').hidden = !!a;
  zet('jbek', a ? `<div class="rij">${poppetje(a)}<h3 style="flex:1">Je speelt als ${esc(a.naam)}</h3><button type="button" class="lijn" id="jan">Iemand anders</button></div>` : '');
  zet('jdier', ['eend', 'kikker', 'vis', 'slak', 'schildpad', 'zwaan'].map(d => `<button type="button" data-d="${d}" aria-label="${d}" aria-pressed="${d === mijnDier}">${poppetje({ dier: d, kleur: 0 })}</button>`).join(''));
}
$('jbek').onclick = e => { if (e.target.id === 'jan') { anders = true; joinBeeld(); $('jnaam').focus() } };
$('jdier').onclick = e => { const b = e.target.closest('[data-d]'); if (b) { mijnDier = b.dataset.d; joinBeeld() } };
async function aanBoord(kijker, nieuw) {
  const a = anders ? null : rekening(), f = $('jfout'), naam = $('jnaam').value.trim(); let code = $('jcode').value.trim().toUpperCase(); f.textContent = '';
  if (!kijker && !a && !naam) { f.textContent = 'Vul eerst je naam in.'; return $('jnaam').focus() }
  if (!nieuw && !/^[A-Z]{4}$/.test(code)) { f.textContent = 'Een code heeft 4 letters. Je vindt ze op het grote scherm of bij de host.'; return $('jcode').focus() }
  toon([392, 523]); $$('#jf button').forEach(b => b.disabled = true);
  try {
    if (nieuw) code = (await api('boot')).code;
    await stapIn(code, kijker ? { kijker: true } : { naam: a ? a.naam : naam, dier: a ? a.dier : mijnDier, profiel: a?.code, kaart: a?.kaart, streng: !nieuw });
    wakker();
  } catch (e) { f.textContent = e.spel ? e.message : 'Geen verbinding met het spel. Probeer het opnieuw.' }
  $$('#jf button').forEach(b => b.disabled = false);
}
$('jf').onsubmit = e => { e.preventDefault(); aanBoord(false, false) }; $('jnieuw').onclick = () => aanBoord(false, true);
$('jspel').onclick = () => location.href = '/';
$('jtv').onclick = () => aanBoord(true, !$('jcode').value.trim());

// ---- Schermen ----
let nuS = '';
function scherm(s) { if (nuS !== s) { nuS = s; for (const x of ['join', 'wacht', 'lobby', 'schrijf', 'spel', 'einde']) $(x).hidden = x !== s; scrollTo(0, 0) } $('spelk').hidden = $('menuk').hidden = s === 'join' || s === 'wacht'; document.body.classList.toggle('pennen', s === 'spel' && B?.tekenaar === B?.ik); toets() }
const naarLetters = () => location.replace('/?s=' + ik.code);
$('wga').onclick = naarLetters; $('spelk').onclick = () => { toon([523]); Spellen.open() };
Spellen.start({
  stand: () => B && ({ vaart: B.vaart, spel: 'tekenvijver', boot: B.boot, host: wie(B.host)?.naam, baas: mag(), ikhost: B.baas, alleen: B.stand?.filter(s => s[0] !== B.ik).length === 0, loopt: ['kies', 'teken', 'toon'].includes(B.fase) }),
  async wissel(spel, stop) { try { const j = await api('wissel', { spel, stop }); if (j.wacht) return void await doe('stand'); location.replace(j.naar + '?s=' + ik.code) } catch (e) { return e.spel ? e.message : 'Geen verbinding. Probeer het zo nog eens.' } },
  weg: verlaat
});
Avond.start({ api, stand: () => B?.aan && ({ ik: B.ik, baas: mag(), kijkt: B.kijkt, loopt: B.fase !== 'lobby' && B.fase !== 'einde' }), pop: i => wie(i) && poppetje(wie(i)), letter: 'Caveat Brush', filters: FILTERS });
Galerij.start({ api, stand: () => B?.aan && { kijkt: B.kijkt } });
async function verlaat(naar = '/') { await api('weg').catch(() => { }); ik = null; ses.set('lv-ik', null); location.replace(naar) }

// ---- Menu: wat in Lettervijver onder Meer staat, ook hier ----
let blz = '', zeker = '', qrU = '';
const bezigNu = () => ['kies', 'teken', 'toon'].includes(B.fase), knopM = (k, t, c = '') => `<button type="button" data-m="${k}" class="${c}">${t}</button>`;
const MENU = {
  '': ['Menu', () => `<div class="mk">${knopM('nodig', 'Uitnodigen')}${B.kijkt ? '' : knopM('naam', 'Naam en dier') + knopM('level', 'Mijn level')}${mag() ? knopM('spelers', 'Spelers beheren') : ''}${knopM('uitleg', 'Zo werkt het')}<button type="button" data-avond="1">Avondstand</button><button type="button" data-galerij="1">Tekeningen van de avond</button>${knopM('spellen', 'Alle spellen')}${mag() && B.fase !== 'lobby' ? zeker === 'lobby' ? `<div class="br9"><span class="nm">Het spel stopt voor iedereen.</span>${knopM('lobbyja', 'Ja, stoppen', 'ja')}${knopM('nee', 'Nee')}</div>` : knopM('lobby', 'Terug naar de lobby') : ''}${zeker === 'weg' ? `<div class="br9"><span class="nm">${B.baas ? 'Jij gaat van boord, en iemand anders wordt host.' : 'Jij gaat van boord. De anderen spelen verder.'}</span>${knopM('wegja', 'Ja, verlaten', 'ja')}${knopM('nee', 'Nee')}</div>` : knopM('weg', 'Spel verlaten', 'rood')}</div>`],
  nodig: ['Uitnodigen', () => `<div id="mqr">${$('qr').innerHTML}</div><p class="mid"><b class="hw" style="font-size:44px;letter-spacing:.12em">${B.code}</b><br>${esc($('lurl').textContent)}</p><div class="mk">${knopM('kopie', 'Kopieer link')}<a href="https://wa.me/?text=${encodeURIComponent('Teken mee in Tekenvijver: ' + qrU)}" target="_blank" rel="noopener">Deel via WhatsApp</a></div>`],
  naam: ['Naam en dier', () => { const p = wie(B.ik) || {}, eigen = (lok.get('lv-eigen') || '').split(',').filter(Boolean); return `<label for="mnaam">Jouw naam</label><input id="mnaam" maxlength="16" autocomplete="off" value="${esc(p.naam || '')}"><div class="dieren">${['eend', 'kikker', 'vis', 'slak', 'schildpad', 'zwaan', ...eigen].map(d => `<button type="button" data-dier="${esc(d)}" aria-label="${esc(d)}" aria-pressed="${d === p.dier}">${poppetje({ dier: d, kleur: p.kleur || 0 })}</button>`).join('')}</div>${knopM('naamok', 'Bewaren', 'main')}` }],
  level: ['Mijn level', () => kastBeeld()],
  spelers: ['Spelers', () => `${B.stand.filter(s => s[0] !== B.ik && wie(s[0])).map(s => { const p = wie(s[0]); return `<div class="br9">${poppetje(p)}<span class="nm">${zeker === p.id ? `${esc(p.naam)} van boord zetten?` : `${esc(p.naam)}<span class="t">${p.id === B.host ? 'host' : s[2] ? 'aan boord' : 'niet verbonden'}</span>`}</span>${zeker === p.id ? `<button type="button" class="ja" data-eruit="${p.id}">Ja, eruit</button>${knopM('nee', 'Nee')}` : `${B.baas && s[2] ? `<button type="button" data-host="${p.id}">Maak host</button>` : ''}${p.id === B.host && s[2] ? '' : `<button type="button" data-zeker="${p.id}">Eruit</button>`}`}</div>` }).join('') || '<p class="zeg">Er is nog niemand anders aan boord.</p>'}${B.ban.length ? `<h3>Van boord gezet</h3>${B.ban.map(([n, x]) => `<div class="br9"><span class="nm">${esc(x)}</span><button type="button" data-toe="${n}">Weer toelaten</button></div>`).join('')}` : ''}<div class="mk">${knopM('slot', B.slot ? 'Slot openen: iedereen mag weer binnen' : 'Op slot doen: niemand nieuw erbij')}</div>`],
  uitleg: ['Zo werkt het', () => $('lspel').querySelector('ol').outerHTML]
};
function menu() {
  if (!$('md').open || !B?.aan) return; if (blz === 'spelers' && !mag()) blz = '';
  $('mterug').hidden = !blz; $('mdt').textContent = MENU[blz][0]; if (blz !== 'naam' || !$('mnaam')) zet('mdi', MENU[blz][1]());
}
const naarBlz = b => { blz = b; zeker = ''; $('mdi').dataset.h = ''; $('mdi').innerHTML = ''; menu(); $('md').scrollTop = 0 };
async function beheer(actie, d) { try { await api(actie, d); await doe('stand', { merk: 0 }) } catch (e) { if (e.weg || e.terug) return; meldM(e.spel ? e.message : 'Geen verbinding. Probeer het zo nog eens.') } zeker = ''; menu() }
const meldM = t => { $('md').close(); meld(t) };
$('menuk').onclick = async () => { toon([523]); $('md').showModal(); naarBlz(''); await maakQr() };
$('md').onclick = async e => {
  const b = e.target.closest('button'); if (e.target === $('md')) return $('md').close(); if (!b) return; const x = b.dataset;
  if (x.dier) { mijnDier = x.dier; $$('#mdi [data-dier]').forEach(k => k.setAttribute('aria-pressed', k === b)); return }
  if (x.zeker) { zeker = x.zeker; return menu() } if (x.eruit) return beheer('verwijder', { wie: x.eruit }); if (x.host) return beheer('geefhost', { wie: x.host }); if (x.toe) return beheer('toelaten', { wie: x.toe });
  if (x.draag) return kleed(x.draag, x.wat || null);
  const k = x.m; if (k == null) return;
  if (k in MENU) { if (k === 'level') haalKast(); if (k === 'naam') mijnDier = wie(B.ik)?.dier || mijnDier; return naarBlz(k) }
  if (k === 'dicht') return $('md').close(); if (k === 'nee') { zeker = ''; return menu() }
  if (k === 'spellen') { $('md').close(); return Spellen.open() }
  if (k === 'weg' || k === 'lobby' && bezigNu()) { zeker = k; return menu() }
  if (k === 'lobby' || k === 'lobbyja') { $('md').close(); if (bezigNu()) await doe('stop'); return doe('lobby') }
  if (k === 'wegja') { b.disabled = true; return verlaat() }
  if (k === 'slot') return beheer('slot', { aan: !B.slot });
  if (k === 'kopie') { let ok = true; try { await navigator.clipboard.writeText(qrU) } catch { ok = false } b.textContent = ok ? 'Gekopieerd' : 'Kopiëren lukt hier niet. Typ het adres over.'; return }
  if (k === 'naamok') { const naam = $('mnaam').value.trim(); if (!naam) return $('mnaam').focus(); lok.set('lv-naam', naam); lok.set('lv-dier', mijnDier); await beheer('ik', { naam, dier: mijnDier }); $('md').close() }
};
let vorig = '';
function toonBeeld(b) {
  if (!b.aan) {
    if (ooit || !b.baas) return naarLetters();         // de boot ligt in Lettervijver: ga mee
    B = b; scherm('wacht'); $('wga').textContent = 'Naar de boot'; return;
  }
  ooit = true; const was = B; B = b; if (b.spelers) spelers = b.spelers.map(([id, naam, dier, kleur, niv, look, speelt, level, tv]) => ({ id, naam, dier, kleur, niv, look, speelt, level, tv })); eind = performance.now() + b.over * 1000;
  const rol = b.baas ? 'host' : b.beheer ? 'beheer' : ''; if (ik.was !== rol) { ik.was = rol; ses.set('lv-ik', JSON.stringify(ik)) }
  if (b.nr !== opsNr || b.fase === 'kies' || was?.spel !== b.spel && was?.aan) { ops = []; opsNr = b.nr; leeg() }
  if (b.ops && b.van === ops.length) { for (const o of b.ops) ops.push(o); speelAf(b.ops, b.van === 0 && b.ops.length > 3) }
  if (b.fase === 'teken' && b.tekenaar === b.ik) penStand(b);
  geluiden(was, b);
  if (b.fase !== 'einde' || b.speelt) Show.stop();
  if (b.fase !== 'lobby' || !b.speelt) potOpen = false;
  Avond.ververs(b.avond);
  if (potOpen) { scherm('schrijf'); schrijf() } else if (b.fase === 'lobby') { scherm('lobby'); lobby() } else if (b.fase === 'schrijf') { scherm('schrijf'); schrijf() } else if (b.fase === 'einde') { scherm('einde'); einde() } else { scherm('spel'); spel() }
  Spellen.ververs(); menu(); toonHoekQr();
}
function geluiden(was, b) {
  if (!was?.aan) return; const ikT = b.tekenaar === b.ik;
  if (was.fase !== b.fase || was.nr !== b.nr) {
    if (b.fase === 'schrijf') toon([392, 523], 'triangle'); else if (b.fase === 'kies' && ikT) { toon([523, 659, 784], 'triangle'); navigator.vibrate?.([120, 60, 120]) } else if (b.fase === 'toon') toon(b.reden === 'iedereen' ? [523, 659, 784, 1047] : [392, 330], 'triangle'); else if (b.fase === 'einde') toon([523, 659, 784, 1047, 1319], 'triangle', .14);
  } else if (b.fase === 'teken' && (!b.speelt || ikT)) { const n = x => x.stand.filter(s => s[3]).length; if (n(b) > n(was)) { toon([784, 1047]); if (ikT) navigator.vibrate?.(60) } }
}
// Penseel bij wie tekent, lampje bij wie het woord bedacht
const TEKENS = {
  penseel: ['tekent', '<path d="M20.500 2.500q2 2-1 5.500l-7 8-4-4 8-7q2.500-3.500 4-2.500z" fill="#ff7a5c"/><path d="M8.500 12l4 4-1.500 1.500-4-4z" fill="#8a97a0"/><path d="M6.500 14q4 0 4 4-2 4-8.500 3.500 2-1.500 2-4 0-3 2.500-3.500z" fill="#8a4fc9"/>'],
  lamp: ['bedacht het woord', '<path d="M12 2a7 7 0 0 1 4 12.700V17H8v-2.300A7 7 0 0 1 12 2z" fill="#ffc93c"/><path d="M9 19.200h6M10.200 21.600h3.600" stroke-width="2"/><path d="M10 11l2 2 2-2M12 13v4" fill="none"/>']
};
const teken1 = k => `<span class="tk" role="img" aria-label="${TEKENS[k][0]}"><svg viewBox="0 0 24 24" aria-hidden="true" stroke="#14283a" stroke-width="1.300" stroke-linecap="round" stroke-linejoin="round">${TEKENS[k][1]}</svg></span>`;
const rijen = (o = {}) => [...B.stand].filter(s => wie(s[0]) && wie(s[0]).speelt).sort((a, b) => o.vast ? 0 : b[1] - a[1]).filter((s, i, l) => { const max = o.max || 100, t = l.findIndex(x => x[0] === B.tekenaar); return i < (t >= max ? max - 1 : max) || i === t }).map(s => {      // wie tekent, staat er altijd bij
  const p = wie(s[0]);
  return `<li class="${s[2] ? '' : 'weg'} ${s[0] === B.ik ? 'ik' : ''} ${o.nu && s[3] ? 'goed' : ''}">${poppetje(p)}${o.nu && s[3] ? VINK : ''}<span class="nm">${esc(p.naam)}${o.nu && B.tekenaar === s[0] ? '<br><span class="t">tekent</span>' : o.host ? `<br><span class="t">${s[0] === B.host ? 'host, ' : ''}level ${p.level}</span>` : ''}</span>${o.nu && B.tekenaar === s[0] ? teken1('penseel') : ''}${o.nu && B.idee?.includes(s[0]) ? teken1('lamp') : ''}${o.plus && s[4] ? `<span class="plus">+${s[4]}</span>` : ''}${o.host ? '' : `<span class="pt">${s[1]}</span>`}</li>`
}).join('');

let adres = null;
async function maakQr() {
  if (adres === B.code) return; adres = B.code;
  let basis = location.origin;
  if (/^(localhost|127\.|\[::1\])/.test(location.host)) try { const w = await api('wacht', { code: ik.code }); if (w.ips?.length) basis = `http://${w.ips[0]}:${w.poort}` } catch { }
  const u = `${basis}/tekenvijver?s=${ik.code}`, q = qrcode(0, 'M'); qrU = u; q.addData(u); q.make(); $('qr').innerHTML = q.createSvgTag({ scalable: true, margin: 2 }); $('lurl').textContent = u.replace(/^https?:\/\//, '')
}
// Op het grote scherm blijft de QR-code altijd in beeld, ook tijdens het tekenen
async function toonHoekQr() {
  if (!B?.aan || B.speelt) return hoekQr();
  await maakQr();
  if (B?.aan && !B.speelt && !$('qr').getClientRects().length && !$('mqr')?.getClientRects().length) hoekQr(qrU, B.code); else hoekQr();
}
const KEUS = [['lengte', 'Hoeveel keer tekent iedereen?', [[1, '1 keer'], [2, '2 keer'], [3, '3 keer']]], ['tijd', 'Tijd per tekening', [[60, '60 s'], [90, '90 s'], [120, '120 s']]], ['niveau', 'Woorden', [[0, 'Van makkelijk tot moeilijk'], [1, 'Enkel makkelijk'], [2, 'Onze eigen woorden']]], ['mee', 'Host speelt mee', [[true, 'Ja'], [false, 'Nee, dit is het grote scherm']]]];
const mag = () => B.baas || B.beheer;

// ---- Levels: xp voor goed raden en tekenen, en beloningen die enkel hier bestaan (tekenlevels.js) ----
let kast = null;
const xpBalk = s => `<div class="xp"><b class="hw">Level ${s.l}</b><span>${s.xp} / ${s.nodig} xp</span><i><u style="width:${s.xp / s.nodig * 100}%"></u></i></div>`;
const straks = v => v ? `<div class="prijs straks">${tvPrijs(v)}<span>Op level ${v[2]}: ${tvNaam(v)}</span></div>` : '';
async function haalKast() { const j = await doe('kast'); if (j?.kast) { kast = j.kast; menu() } }
async function kleed(soort, wat) { toon(wat ? [523, 784] : [392]); const j = await doe('draag', { soort, wat, merk: 0 }); if (j?.kast) { kast = j.kast; menu() } }
function kastBeeld() {
  if (!kast) return '<p class="zeg">Even kijken</p>';
  const vak = (soort, titel, geen) => { const l = kast.heeft.filter(b => b[0] === soort); return l.length ? `<h3>${titel}</h3><div class="kast" role="group" aria-label="${titel}"><button type="button" data-draag="${soort}" aria-pressed="${!kast[soort]}">${geen}</button>${l.map(b => `<button type="button" data-draag="${soort}" data-wat="${b[1]}" aria-label="${tvNaam(b)}" title="${tvNaam(b)}" aria-pressed="${kast[soort] === b[1]}">${tvPrijs(b)}</button>`).join('')}</div>` : '' };
  return `<div class="rij ikzelf">${poppetje(wie(B.ik))}${xpBalk(kast)}</div>${vak('hoed', 'Hoeden', 'Gewoon')}${vak('ding', 'Tekengerief', 'Niets')}${straks(kast.volgend)}<p class="zeg">Xp verdien je met goed raden en goed tekenen. Om de 5 levels krijg je iets nieuws, enkel voor in Tekenvijver.</p>`;
}
$('lkast').onclick = () => { toon([523]); $('md').showModal(); naarBlz('level'); haalKast() };
// Op het einde: wat je verdiende. Het grote scherm toont wie een level hoger is.
function oogst() {
  const o = B.oogst, hoger = (B.hoger || []).filter(h => wie(h[0])); $('exp').hidden = !o && (B.speelt || !hoger.length); $('exp').classList.toggle('breed', !o);
  if (!o) return zet('exp', hoger.length ? `<h2>Een level hoger</h2><div class="hoger">${hoger.slice(0, 12).map(([id, l]) => `<div>${poppetje(wie(id))}<b>${esc(wie(id).naam)}</b><span class="hw">Level ${l}</span></div>`).join('')}</div>` : '');
  const draagt = wie(B.ik)?.tv || [], aan = b => draagt[b[0] === 'hoed' ? 0 : 1] === b[1];
  zet('exp', `<h2>+${o.bij} xp${o.na.l > o.van ? `, level ${o.na.l}!` : ''}</h2>${o.nieuw.map(b => `<div class="prijs">${tvPrijs(b)}<b>${tvNaam(b)}</b><button type="button" data-draag="${b[0]}" data-wat="${b[1]}" ${aan(b) ? 'disabled' : ''}>${aan(b) ? 'Staat aan' : b[0] === 'hoed' ? 'Zet op' : 'Neem mee'}</button></div>`).join('')}${xpBalk(o.na)}<ul class="xpr">${o.rijen.map(([t, n, xp]) => `<li><span>${t}${n > 1 ? ` (${n}×)` : ''}</span><b>+${xp}</b></li>`).join('')}</ul>${o.nieuw.length ? '' : straks(B.level?.volgend)}`);
}
$('exp').onclick = e => { const b = e.target.closest('[data-draag]'); if (b) kleed(b.dataset.draag, b.dataset.wat) };
let recordOk = false;
function lobby() {
  const n0 = B.mijn.length; $('lpt').textContent = potTekst(); potje('lpotje'); $('lpk').hidden = !B.speelt; $('lpk').textContent = n0 ? 'Mijn woorden in de pot' : 'Steek woorden in de pot';
  $('lpu').textContent = B.pot && B.inst.niveau !== 2 ? 'De pot blijft nu dicht. De host kiest bij Woorden voor Onze eigen woorden om eruit te tekenen.' : !B.speelt ? 'Steek op je gsm woorden in de pot.' : n0 ? `${n0} van jou. Niemand ziet welke.` : 'Schrijf zelf wat er getekend wordt.';
  maakQr(); $('lcode').textContent = B.code;
  const n = B.stand.filter(s => s[2] && wie(s[0])?.speelt).length;
  $('ln').textContent = `Aan boord: ${n} ${n === 1 ? 'speler' : 'spelers'}`; boot(); $('begin').hidden = !mag(); $('begin').disabled = n < 2;
  $('lt').textContent = n < 2 ? 'Er zijn minstens 2 spelers nodig. Laat iemand de code scannen.' : mag() ? 'Start maar wanneer iedereen er is.' : 'Wachten tot de host start.';
  zet('linst', KEUS.filter(k => k[0] !== 'mee' || B.baas).map(([k, t, l]) => `<div class="kol" style="gap:6px"><span>${t}</span><div class="keus" role="group" aria-label="${t}">${l.map(([v, x]) => `<button data-k="${k}" data-v='${JSON.stringify(v)}' aria-pressed="${B.inst[k] === v}" ${mag() ? '' : 'disabled'}>${x}</button>`).join('')}</div>${k === 'lengte' && n > 1 ? `<span class="zeg">Met ${n} spelers zijn dat ${n * B.inst.lengte} tekeningen.</span>` : ''}</div>`).join(''));
  $('llevel').hidden = !B.level; if (B.level) { zet('llv', xpBalk(B.level) + straks(B.level.volgend)); $('lkast').hidden = B.level.l < 5 }
  if (!recordOk && B.speelt) { recordOk = true; record('lrec') }
}
// Op een breed scherm vult de boot het beeld, met onderaan plaats voor de startknop
function boot() {
  bootBeeld($('lsp'), {
    naam: B.boot, hoogte: innerWidth > 800 ? () => innerHeight - $('lsp').getBoundingClientRect().top - scrollY - 150 : null,
    lijst: B.stand.map(s => [wie(s[0]), s[2]]).filter(([p]) => p?.speelt).map(([p, aan]) => ({ id: p.id, naam: p.naam, svg: poppetje(p), host: p.id === B.host, ik: p.id === B.ik, uit: !aan, hoed: !!(p.look?.[0] || p.niv || p.tv), sub: p.level ? `level ${p.level}` : '' }))
  });
}
addEventListener('resize', () => { if (B?.aan && B.fase === 'lobby' && !$('lobby').hidden) boot() });
async function record(id) { const r = (await doe('record'))?.record; $(id).textContent = r?.spellen ? `Jouw Tekenvijver: ${r.spellen} ${r.spellen === 1 ? 'spel' : 'spellen'}, ${r.gewonnen} gewonnen, ${r.geraden} woorden geraden. Beste score: ${r.best}.` : '' }
$('linst').onclick = e => { const b = e.target.closest('[data-k]'); if (b) { toon([523]); doe('inst', { naam: b.dataset.k, waarde: JSON.parse(b.dataset.v) }) } };
$('begin').onclick = $('weer').onclick = () => { toon([392, 523, 659]); doe('start') }; $('lob').onclick = () => doe('lobby');

// ---- De pot met eigen woorden ----
let potOpen = false;
const potTekst = () => B.pot === 1 ? '1 woord in de pot' : `${B.pot} woorden in de pot`, potje = id => $$(`#${id} .br`).forEach((x, i) => x.style.display = i < B.pot ? '' : 'none');
$('potje').innerHTML = $('lpotje').innerHTML;
$('lpk').onclick = () => { toon([523]); potOpen = true; scherm('schrijf'); schrijf(); $('pi').focus() };
const VINK = '<svg class="vink" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11"/><path d="M7 12.500l3.500 3.500 7-7.500"/></svg>';
function schrijf() {
  const inLobby = B.fase === 'lobby', b = B, doet = b.speelt, klaar = !inLobby && b.af.includes(b.ik), n = b.mijn.length, mee = b.stand.filter(s => s[2] && wie(s[0])?.speelt), af = mee.filter(s => b.af.includes(s[0])).length;
  $('pw').textContent = potTekst(); potje('potje'); $('pwie').hidden = inLobby;
  $('pu').textContent = !doet ? 'Schrijf op je gsm woorden om te tekenen.' : klaar ? 'Je woorden zitten in de pot. We wachten op de anderen.' : n < b.doel ? `Schrijf er minstens ${b.doel}. Hou ze geheim.` : n < b.max ? `Dat volstaat. Meer mag, tot ${b.max}.` : 'Je hebt er genoeg.';
  $('pf').hidden = !doet || klaar || n >= b.max; $('paf').hidden = !doet || !n && !inLobby; $('paf').textContent = inLobby ? 'Terug naar de lobby' : klaar ? 'Toch nog iets veranderen' : 'Ik ben klaar'; $('paf').className = klaar ? 'lijn' : 'main';
  zet('pl', doet ? b.mijn.map(w => `<li><span class="nm">${esc(w)}</span>${klaar ? '' : `<button type="button" class="lijn" data-weg="${esc(w)}" aria-label="${esc(w)} weghalen">Weg</button>`}</li>`).join('') : '');
  toets();
  // Links poppetjes: wie al indiende staat er in het groen met een vinkje. Op het grote scherm staat de naam erbij, op een gsm is daar geen plaats voor.
  // Past niet iedereen, dan telt het laatste vakje de rest.
  const namen = !doet && innerWidth >= 700, plek = namen ? 20 : document.body.classList.contains('toets') ? 7 : innerWidth < 700 ? 8 : 10, toon1 = mee.length > plek ? mee.slice(0, plek - 1) : mee;
  $('pn').innerHTML = `<b>${af}/${mee.length}</b>${af === 1 ? 'diende in' : 'dienden in'}`; $('pwie').classList.toggle('alles', af === mee.length); $('pwie').classList.toggle('namen', namen); $('pwie').classList.toggle('twee', namen && mee.length > 10);
  zet('psp', toon1.map(s => { const p = wie(s[0]), k = b.af.includes(p.id); return `<li class="${k ? 'in' : ''}" role="img" aria-label="${esc(p.naam)}: ${k ? 'diende in' : 'nog bezig'}">${poppetje(p)}${k ? VINK : ''}${namen ? `<span class="nm">${esc(p.naam)}</span>` : ''}</li>` }).join('') + (mee.length > toon1.length ? `<li class="rest">+${mee.length - toon1.length}</li>` : ''));
  $('pgo').hidden = !mag(); $('pgo').disabled = !b.pot || mee.length < 2;
}
$('pf').onsubmit = async e => { e.preventDefault(); const v = $('pi').value.trim(); if (!v) return; if ((await doe('woord', { tekst: v }))?.bij) { toon([523, 392]); if ($('pi').value.trim() === v) $('pi').value = '' } $('pi').focus() };
$('pl').onclick = e => { const b = e.target.closest('[data-weg]'); if (b) doe('woordweg', { tekst: b.dataset.weg }) };
$('paf').onclick = async () => {
  const inLobby = B.fase === 'lobby', aan = !B.af.includes(B.ik), v = $('pi').value.trim();
  if ((aan || inLobby) && v && B.mijn.length < B.max) { if (!(await doe('woord', { tekst: v }))?.bij) return; $('pi').value = '' }      // een woord dat nog in het vak staat, gaat ook mee
  toon([523, 659]); if (inLobby) { potOpen = false; scherm('lobby'); return lobby() } doe('af', { aan })
};
$('pgo').onclick = () => { toon([392, 523, 659]); doe('teken') };

// ---- Tijdens een tekening ----
let getoond = '';
// Poppetjes van de raders: groen met een vinkje voor wie het woord al vond. Is er te weinig plaats, dan staan die vooraan en telt het laatste vakje de rest.
function raadIco(l, max) {
  const vol = l.length > max, toon1 = vol ? [...l].sort((x, y) => !!y[3] - !!x[3]).slice(0, max - 1) : l;
  return toon1.map(x => { const p = wie(x[0]); return `<i class="${x[3] ? 'in' : ''}" role="img" aria-label="${esc(p.naam)}: ${x[3] ? 'raadde het' : 'raadt nog'}">${poppetje(p)}${x[3] ? VINK : ''}</i>` }).join('') + (vol ? `<i class="rest">+${l.length - toon1.length}</i>` : '');
}
function spel() {
  const b = B, ikT = b.tekenaar === b.ik, t = wie(b.tekenaar), naam = esc(t?.naam || 'Iemand'), s = $('spel'), goed = b.stand.find(x => x[0] === b.ik)?.[3];
  s.classList.toggle('pen', ikT && b.fase === 'teken'); s.classList.toggle('tv', !b.speelt); s.classList.toggle('toon', b.fase === 'toon'); s.classList.toggle('zonder', b.fase === 'teken' && !ziet());
  zet('mask', b.masker ? b.masker.join('\u0000') && maskHtml(b.masker) : `<span>Tekening ${b.nr} van ${b.nr + b.nog}</span>`);
  $('mask').setAttribute('aria-label', b.woord ? `Het woord is ${b.woord}` : b.masker ? `Woord van ${b.masker.length} tekens` : '');
  const kijktToe = b.fase === 'teken' && b.eigen, raadt = b.fase === 'teken' && b.speelt && !ikT && !kijktToe; $('gf').hidden = !raadt || !!goed; $('gm').hidden = !raadt && !kijktToe; if (kijktToe) { $('gm').className = 'goed'; $('gm').textContent = 'Dit is jouw woord. Je raadt niet mee en krijgt wat de raders gemiddeld verdienen.' }
  if (raadt && vorig !== b.spel + b.nr) { vorig = b.spel + b.nr; $('gi').value = ''; $('gm').textContent = ''; $('gm').className = ''; if (matchMedia('(pointer:fine)').matches) $('gi').focus() }
  if (goed && raadt) { $('gm').className = 'goed'; $('gm').textContent = `Juist! +${goed} punten` }
  $('tools').hidden = !(ikT && b.fase === 'teken'); $('toonb').hidden = !((raadt || kijktToe) && b.groot); $('toonb').textContent = tekenHier ? 'Tekening hier verbergen' : 'Toon de tekening ook hier';
  let o = '';
  if (b.fase === 'kies') o = ikT ? `<span class="groot">Jij tekent!</span><p>${b.potleeg ? 'De pot is leeg. Deze woorden komen van het spel.' : b.keuze?.length === 1 ? 'Dit is je woord' : 'Kies je woord'}</p><div class="wk">${(b.keuze || []).map((w, i) => `<button data-i="${i}">${esc(w)}${b.uitpot ? '' : `<small>${b.waarde[i] > 1 ? `punten ×${String(b.waarde[i]).replace('.', ',')}` : 'punten ×1'}</small>`}</button>`).join('')}</div>` : `${poppetje(t)}<span class="groot">${naam} tekent</span><p>en kiest nu een woord</p>`;
  else if (b.fase === 'toon') o = '';
  else if (!ziet()) o = goed ? `<span class="groot">Juist!</span><p>Kijk op het grote scherm hoe de anderen het doen.</p>` : `${poppetje(t)}<span class="groot">Kijk naar het grote scherm</span><p>${naam} tekent${kijktToe ? ' jouw woord' : ''}.${kijktToe ? '' : ' Typ hierboven wat je ziet.'}</p>`;
  if (b.fase === 'kies') $('gm').textContent = '';
  if (b.fase === 'kies' && b.vorig) o += `<p>Het vorige woord was <b>${esc(b.vorig)}</b></p>`;
  zet('over', o); $('over').hidden = !o; $('was').hidden = !(b.fase === 'toon' && b.woord);
  if (b.fase === 'toon') {
    zet('was', `Het woord was<b>${esc(b.woord || '')}</b>`);
    if (getoond !== b.spel + b.nr) { getoond = b.spel + b.nr; $('gi').blur(); scrollTo(0, 0) }      // ook wie nog aan het typen was, ziet het woord
  }
  if (b.fase === 'toon') {
    const n = b.stand.filter(x => x[3]).length; $('gm').hidden = false; $('gm').className = 'goed';
    $('gm').textContent = b.woord ? `${b.schreef?.length ? `Bedacht door ${b.schreef.join(' en ')}. ` : ''}${{ iedereen: 'Iedereen vond het!', over: 'De host sloeg de tekening over.', weg: `${t?.naam || 'De tekenaar'} is van boord.` }[b.reden] || (n ? `${n} ${n === 1 ? 'speler vond' : 'spelers vonden'} het.` : 'Niemand vond het.')}` : b.reden === 'weg' ? 'De tekenaar is van boord. We gaan verder.' : 'De tekening is overgeslagen.';
  }
  // Hoeveel raders het woord al vonden. Wie tekent of het woord bedacht, telt niet mee.
  const raders = b.stand.filter(x => x[0] !== b.tekenaar && !b.idee?.includes(x[0]) && wie(x[0])?.speelt && (x[2] || x[3])), vond = raders.filter(x => x[3]).length;
  $('wiet').hidden = b.fase !== 'teken' || ikT;
  zet('wiet', [[b.tekenaar, 'penseel'], ...(b.idee || []).slice(0, 2).map(i => [i, 'lamp'])].filter(x => wie(x[0])).map(([i, k]) => `<span class="w1">${poppetje(wie(i))}${teken1(k)}</span>`).join('') + `<span class="tel"><b>${vond}/${raders.length}</b> ${vond === 1 ? 'raadde' : 'raadden'} het</span><span class="w2">${raadIco(raders, 5)}</span>`);
  zet('rwie', b.fase === 'teken' && !ikT ? raadIco(raders, ziet() ? Math.max(3, Math.floor(((zicht?.height || innerHeight) - 120) / 41)) : 14) : '');
  zet('ssp', rijen({ nu: 1, plus: b.fase === 'toon', max: b.speelt ? 100 : 18 }));
  $('ssp').classList.toggle('veel', !b.speelt && b.stand.filter(x => wie(x[0])?.speelt).length > 9);
  if (ikT && b.fase === 'teken') { const g = b.stand.filter(x => x[3] && wie(x[0])); zet('gev', `<span>${g.length ? `${g.length} ${g.length === 1 ? 'speler vond' : 'spelers vonden'} het` : 'Nog niemand vond het'}</span>${g.map(x => poppetje(wie(x[0]))).join('')}`) }
  $('hostk').hidden = !mag(); slaKnop();
  toets();
}
// Een lang woord krimpt, anders loopt het op een gsm onder de klok door
function maskHtml(m) { const w = [[]]; m.forEach(c => c === ' ' ? w.push([]) : w.at(-1).push(c)); const n = Math.max(...w.map(x => x.length)); return w.map(x => `<span style="font-size:min(1em,calc((100vw - 125px)/${(n * .7).toFixed(1)}))">${x.map(c => c === null ? '<i></i>' : `<i class="v">${esc(c)}</i>`).join('')}</span>`).join('') }
$('over').onclick = e => { const b = e.target.closest('[data-i]'); if (b) { toon([523, 784]); doe('kies', { i: +b.dataset.i, nr: B.nr }) } };
$('toonb').onclick = () => { tekenHier = !tekenHier; ses.set('tv-hier', tekenHier ? '1' : '0'); ops = []; opsNr = B.nr; leeg(); plan(0); spel() };
// Overslaan vraagt een tweede tik, en vlak na een wissel telt een tik niet: anders kost een dubbele tik op Meteen verder iemand zijn beurt
let slaZeker = '', slaSinds = 0, slaBeeld = '';
function slaKnop() { const nu = B.spel + B.nr + B.fase; if (slaBeeld !== nu) { slaBeeld = nu; slaZeker = ''; slaSinds = Date.now() } $('sla').textContent = B.fase === 'toon' ? 'Meteen verder' : slaZeker ? 'Zeker? Tik nog eens' : 'Tekening overslaan' }
$('sla').onclick = () => {
  if (Date.now() - slaSinds < 700) return;
  if (B.fase !== 'toon' && !slaZeker) { const z = slaZeker = slaBeeld + Date.now(); setTimeout(() => { if (slaZeker === z) { slaZeker = ''; slaKnop() } }, 4000); return slaKnop() }
  slaZeker = ''; doe('verder', { nr: B.nr });
};
let stopZeker = 0; $('stop').onclick = () => { if (Date.now() - stopZeker < 4000) { stopZeker = 0; $('stop').textContent = 'Spel stoppen'; return doe('stop') } stopZeker = Date.now(); $('stop').textContent = 'Zeker? Tik nog eens'; setTimeout(() => $('stop').textContent = 'Spel stoppen', 4000) };
$('gf').onsubmit = async e => {
  e.preventDefault(); const v = $('gi').value.trim(); if (!v) return; const nr = B.nr, g = (await doe('gok', { tekst: v }))?.gok; if (B?.nr !== nr) return;
  const m = $('gm'); if (g === 'goed') { toon([659, 784, 1047], 'triangle'); navigator.vibrate?.(80); $('gi').blur() } else if (g === 'bijna') { toon([440, 494]); m.className = 'bijna'; m.textContent = `Bijna! "${v}" is er dichtbij.`; $('gi').select() } else if (g === 'fout') { toon([220], 'sine'); m.className = ''; m.textContent = `Nee, geen ${v}.`; $('gi').value = '' } else if (g === 'traag') { m.className = ''; m.textContent = 'Rustig, een gok per keer.' }
  // Met het toetsenbord open ligt dit bericht boven op de tekening, dus het gaat vanzelf weer weg
  const zei = m.textContent; if (zei && g !== 'goed') setTimeout(() => { if (document.body.classList.contains('toets') && m.textContent === zei) m.textContent = '' }, 2500);
};
let tikS = -1;
setInterval(() => {
  if (!B?.aan || nuS !== 'spel') return; const ms = Math.max(0, eind - performance.now()), s = Math.ceil(ms / 1000), tot = B.fase === 'teken' ? B.tijd : B.fase === 'kies' ? 15 : 9;
  $('kt').textContent = s; $('klok').classList.toggle('nip', B.fase === 'teken' && s <= 10); $$('#klok circle')[1].style.strokeDashoffset = 100 - Math.min(100, ms / tot / 10);
  if (B.fase === 'teken' && s <= 5 && s > 0 && s !== tikS && (!B.speelt || B.ik === B.tekenaar)) toon([880], 'square', .04); tikS = s;
}, 200);

// ---- Het blad ----
let ops = [], opsNr = 0;                               // alles wat de server al heeft
const cv = $('blad'), cx = cv.getContext('2d');
class Blad {
  constructor(c) { this.c = c; this.l = [] }
  // Tekent een opdracht. Enkel ongedaan maken en leegmaken vragen een volledig nieuw blad.
  doe(o) { if (o[0] === 'l') this.l.push({ k: o[1], d: o[2], p: [] }); else if (o[0] === 'u') { this.l.pop(); this.alles() } else if (o[0] === 'w') { this.l = []; this.alles() } else { const s = this.l.at(-1); if (!s) return; for (let i = 0; i < o.length; i += 2) { s.p.push(o[i], o[i + 1]); this.stuk(s, s.p.length - 2) } } }
  stuk(s, i) { const c = this.c, m = c.canvas.width / 1000, p = s.p; c.strokeStyle = KL[s.k]; c.lineWidth = DIK[s.d] * m; c.lineCap = c.lineJoin = 'round'; c.beginPath(); c.moveTo(p[Math.max(0, i - 2)] * m, p[Math.max(0, i - 2) + 1] * m); c.lineTo(p[i] * m, p[i + 1] * m + .01); c.stroke() }
  alles() { const c = this.c, m = c.canvas.width / 1000; c.fillStyle = KL[0]; c.fillRect(0, 0, c.canvas.width, c.canvas.height); c.lineCap = c.lineJoin = 'round'; for (const s of this.l) { if (!s.p.length) continue; c.strokeStyle = KL[s.k]; c.lineWidth = DIK[s.d] * m; c.beginPath(); c.moveTo(s.p[0] * m, s.p[1] * m); c.lineTo(s.p[0] * m, s.p[1] * m + .01); for (let i = 2; i < s.p.length; i += 2)c.lineTo(s.p[i] * m, s.p[i + 1] * m); c.stroke() } }
}
const blad = new Blad(cx); let wacht = [], raf = 0, rafT = 0;
function schaal() { const w = Math.round(cv.clientWidth * Math.min(2, devicePixelRatio || 1)); if (w && Math.abs(w - cv.width) > 1) { cv.width = cv.height = w; blad.alles() } }
addEventListener('resize', schaal);
// Staat op een kleine gsm het toetsenbord open, dan schuift alles dichter bij elkaar en krijgt de tekening de plaats die overblijft
const zicht = window.visualViewport;
function toets() { const h = zicht?.height || innerHeight; document.body.classList.toggle('toets', (nuS === 'spel' && !$('gf').hidden || nuS === 'schrijf' && !$('pf').hidden) && innerWidth < 600 && h < 520); document.body.style.setProperty('--vh', h + 'px'); schaal() }
zicht?.addEventListener('resize', toets);
function leeg() { wacht = []; blad.l = []; blad.alles(); uit = []; penWeg() }
// Kijkers zien de lijn vloeiend groeien, ook al komt ze in stukjes binnen
function speelAf(nieuw, meteen) {
  if (B.tekenaar === B.ik && uit.length) return;       // de tekenaar zag zijn eigen lijnen al
  if (meteen) { wacht.splice(0).forEach(o => blad.doe(o)); nieuw.forEach(o => blad.doe(o)); return }
  for (const o of nieuw) if (typeof o[0] === 'number') for (let i = 0; i < o.length; i += 2)wacht.push([o[i], o[i + 1]]); else wacht.push(o);
  if (!raf) { rafT = performance.now(); raf = requestAnimationFrame(stapje) }
}
function stapje(t) { const n = Math.max(1, Math.ceil(wacht.length * Math.min(1, Math.max(8, t - rafT) / 260))); rafT = t; for (const o of wacht.splice(0, n)) blad.doe(o); raf = wacht.length ? requestAnimationFrame(stapje) : 0 }

// ---- Tekenen: elk punt staat meteen op het blad, en gaat vier keer per seconde naar de server ----
let uit = [], kleur = 1, dikte = 0, inkt = INKT, inktT = 0, bezig = null, laatst = null, zendt = false, penNr = 0, vol = false;
// uit: alle opdrachten van deze tekening. De server zegt hoeveel hij er heeft; de rest gaat (opnieuw) mee.
let heeft = 0;
function penWeg() { bezig = null; penNr = 0 }
function penStand(b) {
  if (penNr === b.nr) return;                          // net begonnen, of de pagina is herladen: neem over wat er al staat
  if (b.n && ops.length < b.n) return; penNr = b.nr; wacht.splice(0).forEach(o => blad.doe(o)); uit = ops.slice(); heeft = verstuurd = uit.length; inkt = b.inkt; inktT = performance.now(); vol = false; kleur = 1; dikte = 0; toolKnoppen()
}
function vul() { const nu = performance.now(); inkt = Math.min(INKT, inkt + BIJ * (nu - inktT) / 1000); inktT = nu }
function voeg(o) { uit.push(o); blad.doe(o) }
const plek = e => { const r = cv.getBoundingClientRect(), f = v => Math.max(0, Math.min(1000, Math.round(v))); return [f((e.clientX - r.left) / r.width * 1000), f((e.clientY - r.top) / r.height * 1000)] };
const magPen = () => B?.fase === 'teken' && B.tekenaar === B.ik && penNr === B.nr && !vol && eind > performance.now();
function punt([x, y]) {
  vul(); const weg = kleur ? (laatst ? Math.hypot(x - laatst[0], y - laatst[1]) : STIP) * KOST[dikte] : 0;
  if (weg > inkt) { if (bezig != null) { bezig = null; toon([196], 'sine') } return }
  inkt -= weg; const o = uit.at(-1);
  if (typeof o[0] === 'number' && uit.length > verstuurd && o.length < 200) { o.push(x, y); blad.doe([x, y]) } else voeg([x, y]);
  laatst = [x, y];
}
cv.onpointerdown = e => { if (!magPen() || bezig != null || e.button) return; e.preventDefault(); vul(); if (kleur && inkt < 60) return toon([196], 'sine'); bezig = e.pointerId; try { cv.setPointerCapture(bezig) } catch { } voeg(['l', kleur, dikte]); laatst = null; punt(plek(e)) };
cv.onpointermove = e => { if (e.pointerId !== bezig) return; if (!magPen()) return bezig = null; const l = e.getCoalescedEvents?.() || []; for (const x of l.length ? l : [e]) { const p = plek(x); if (bezig != null && Math.hypot(p[0] - laatst[0], p[1] - laatst[1]) >= 5) punt(p) } };
cv.onpointerup = cv.onpointercancel = e => { if (e.pointerId === bezig) bezig = null };
cv.addEventListener('touchstart', e => { if (B?.tekenaar === B?.ik) e.preventDefault() }, { passive: false });
let verstuurd = 0;                                   // een opdracht die ooit vertrok, groeit niet meer: misschien heeft de server ze al
async function zend() {
  if (zendt || !magPen0() || heeft >= uit.length) return; zendt = true;
  const nr = penNr, stuk = []; let n = 0; for (const o of uit.slice(heeft)) { if (stuk.length && n + o.length > 2500) break; stuk.push(o); n += o.length } verstuurd = Math.max(verstuurd, heeft + stuk.length);
  try { const j = (await api('teken_lijn', { nr, van: heeft, ops: stuk })).lijn; if (j && penNr === nr) { heeft = j.n; ops = uit.slice(0, heeft); if (j.vol && !vol) { vol = true; meld('Het blad is vol. Nu is het aan de anderen.') } } } catch { }
  zendt = false;
}
const magPen0 = () => B?.fase === 'teken' && B.tekenaar === B.ik && penNr === B.nr;
setInterval(() => { zend(); if (!magPen0()) return; vul(); const p = inkt / INKT; $$('#pot i')[0].style.transform = `scaleX(${p})`; $('pot').classList.toggle('op', p < .12); $$('#pot span')[0].textContent = p < .02 ? 'Je inkt is op. Even wachten.' : `Inkt ${Math.round(p * 100)}%` }, 200);
function toolKnoppen() {
  zet('kleuren', [...KL.keys()].slice(1).concat(0).map(k => `<button data-kl="${k}" class="${k ? '' : 'gom'}" style="--c:${KL[k]}" aria-label="${KLN[k]}" aria-pressed="${k === kleur}">${k ? '' : 'Gom'}</button>`).join(''));
  zet('maten', DIK.map((d, i) => `<button data-di="${i}" aria-label="${['Dunne', 'Gewone', 'Dikke'][i]} lijn" aria-pressed="${i === dikte}"><i style="width:${[6, 13, 24][i]}px;height:${[6, 13, 24][i]}px"></i></button>`).join('') + '<button data-op="u" class="br">Ongedaan</button><button data-op="w" class="br">Wissen</button>');
}
$('kleuren').onclick = e => { const b = e.target.closest('[data-kl]'); if (b) { kleur = +b.dataset.kl; toolKnoppen() } };
$('maten').onclick = e => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.di) { dikte = +b.dataset.di; return toolKnoppen() } if (!magPen() || !blad.l.length) return; bezig = null; voeg([b.dataset.op]) };

// ---- Slot ----
let gal = { id: '' };
function einde() {
  const l = [...B.stand].filter(s => wie(s[0])?.speelt && s[1] > 0).sort((a, b) => b[1] - a[1]), plaats = s => l.filter(x => x[1] > s[1]).length + 1, top = l.slice(0, 3);
  Show.start(); zet('podium', top.length ? [1, 0, 2].filter(i => top[i]).map(i => { const s = top[i], n = plaats(s); return `<div class="p${n}"><span class="hw" style="font-size:34px">${n}</span>${poppetje(wie(s[0]))}<b>${esc(wie(s[0]).naam)}</b><span class="hw" style="font-size:26px">${s[1]}</span></div>` }).join('') : '<h2>Deze keer scoorde niemand</h2>');
  $('eav').hidden = !B.avond; zet('eav', Avond.regel());
  $('weer').hidden = $('lob').hidden = !mag(); $('ew').hidden = mag(); $('ew').textContent = 'De host kiest of er nog een spel komt.'; zet('esp', rijen()); $('ega').hidden = !B.bladen; oogst();
  if (gal.id !== B.spel && B.bladen) { gal = { id: B.spel, l: [] }; haalGalerij() }
  hartjes();
}
async function haalGalerij() {
  const j = await doe('galerij'); if (!j?.galerij) { gal.id = ''; return } gal.l = j.galerij.map(g => ({ ...g, ops: JSON.parse(g.ops), eigen: g.wie === B.ik })); Galerij.ken(gal.l); Show.start();
  zet('gal', gal.l.map(g => `<figure data-nr="${g.nr}"><canvas width="440" height="440" role="img" aria-label="Tekening van ${esc(g.naam)}: ${esc(g.woord)}"></canvas><figcaption><span class="hw">${esc(g.woord)}</span><span>${esc(g.naam)}, ${g.goed} keer geraden</span><button data-hart="${g.nr}"></button>${Galerij.knoppen(g)}</figcaption></figure>`).join(''));
  $$('#gal canvas').forEach((c, i) => { const b = new Blad(c.getContext('2d')); b.alles(); for (const o of gal.l[i].ops) b.doe(o) }); hartjes()
}
function hartjes() {
  const h = B.harten || {}, hoog = Math.max(0, ...Object.values(h)), eigen = (gal.l || []).filter(g => g.wie === B.ik).length;
  $('egt').textContent = B.uitgereikt ? 'Het Gouden Penseel is uitgereikt.' : B.speelt ? (gal.l?.length > eigen ? 'Welke tekening is de mooiste? Geef één stem voor het Gouden Penseel.' + (B.over > 0 ? ` Nog ${Math.ceil(B.over)} seconden.` : '') : '') : 'Stem op je gsm voor het Gouden Penseel.';
  Galerij.tel(B.lach);
  $$('#gal figure').forEach(f => { const nr = +f.dataset.nr, g = gal.l.find(x => x.nr === nr), n = h[nr] || 0, k = f.querySelector('[data-hart]'); f.classList.toggle('best', n > 0 && n === hoog); k.setAttribute('aria-pressed', B.hart === nr); k.disabled = !B.speelt || g.wie === B.ik || B.uitgereikt; k.textContent = `${n > 0 && n === hoog ? 'Gouden Penseel: ' : ''}${n} ${n === 1 ? 'stem' : 'stemmen'}` })
}
$('gal').onclick = e => { const b = e.target.closest('[data-hart]'); if (b) { toon([659, 880]); doe('hart', { blad: +b.dataset.hart }) } };

// ---- Eindshow: het grote scherm toont elke tekening nog eens groot, en daarna wie het Gouden Penseel wint ----
const Show = (() => {
  let bezig = '', gezien = '', gewonnen = '', stap = 0, tik = 0, raf = 0;
  const el = $('show'), c = $('showb').getContext('2d'), rust = matchMedia('(prefers-reduced-motion:reduce)').matches;
  // Een tekening groeit opnieuw, in de tijd die ze krijgt
  function teken(ops, ms) {
    cancelAnimationFrame(raf); const b = new Blad(c), l = []; b.alles();
    for (const o of ops) if (typeof o[0] === 'number') for (let i = 0; i < o.length; i += 2)l.push([o[i], o[i + 1]]); else l.push(o);
    if (rust || !ms) return l.forEach(o => b.doe(o));
    const t0 = performance.now(); let n = 0;
    (function stukje() { const tot = Math.min(l.length, Math.ceil(l.length * (performance.now() - t0) / ms)); while (n < tot) b.doe(l[n++]); if (n < l.length) raf = requestAnimationFrame(stukje) })();
  }
  const beeld = (g, boven, onder, ms) => { el.hidden = false; $('showt').textContent = boven; $('showw').textContent = g.woord; $('showp').innerHTML = `${poppetje(wie(g.wie))}<b>${esc(g.naam)}</b>`; $('shown').textContent = onder; const m = Math.min(1000, Math.round($('showb').clientWidth * Math.min(2, devicePixelRatio || 1))); $('showb').width = $('showb').height = m; teken(g.ops, ms) };
  function volgend() {
    clearTimeout(tik); if (!bezig) return; const l = gal.l;
    if (stap >= l.length) { dicht(); return penseel() }
    const g = l[stap++], ms = l.length > 12 ? 3500 : 5500;
    el.classList.remove('goud'); beeld(g, `Tekening ${stap} van ${l.length}`, g.goed ? `${g.goed} keer geraden` : 'Niemand vond het', ms * .55); toon([392 + 40 * (stap % 6)], 'triangle'); tik = setTimeout(volgend, ms);
  }
  function dicht() { clearTimeout(tik); cancelAnimationFrame(raf); bezig = ''; el.hidden = true }
  function penseel() {
    if (bezig || !B.uitgereikt || gewonnen === B.spel) return; gewonnen = B.spel;
    const h = B.harten || {}, hoog = Math.max(...Object.values(h)), l = gal.l.filter(g => h[g.nr] === hoog); if (!l.length) return;
    let i = 0; bezig = 'goud'; el.classList.add('goud');
    (function een() { clearTimeout(tik); if (i >= l.length || !bezig) return dicht(); beeld(l[i++], l.length > 1 ? 'Gedeeld Gouden Penseel' : 'Het Gouden Penseel', `${hoog} ${hoog === 1 ? 'stem' : 'stemmen'}`, 2500); toon([523, 659, 784, 1047, 1319], 'triangle', .14); tik = setTimeout(een, l.length > 1 ? 6000 : 10000) })();
  }
  $('showx').onclick = () => { const goud = bezig === 'goud'; dicht(); if (!goud) penseel() };
  return {
    start() {
      if (B?.fase !== 'einde' || B.speelt || gal.id !== B.spel || !gal.l?.length) return;
      if (gezien !== B.spel && ses.get('tv-show') !== B.spel) { gezien = B.spel; ses.set('tv-show', B.spel); if (B.uitgereikt) gewonnen = ''; bezig = 'rij'; stap = 0; return volgend() }
      penseel();
    },
    stop() { if (bezig) dicht() }
  };
})();

// ---- Begin: wie al aan boord is in Lettervijver, hoeft niets in te vullen ----
(async () => {
  const code = (new URLSearchParams(location.search).get('s') || '').toUpperCase().replace(/[^A-Z]/g, '').slice(0, 4); $('jcode').value = code; toolKnoppen(); blad.alles();
  try { const o = JSON.parse(ses.get('lv-ik')); if (o?.id && (!code || o.code === code)) ik = o } catch { }
  if (location.hash === '#alleen') { history.replaceState(null, '', '/tekenvijver'); if (ik) { await api('weg').catch(() => { }); ik = null; ses.set('lv-ik', null) } }      // zelf weggegaan uit Stille Waters: dan ook hier van boord
  if (!ik) return naarJoin();
  wakker(); await doe('open'); if (ik && !B) await doe('stand'); if (ik) plan(1000);
})();
