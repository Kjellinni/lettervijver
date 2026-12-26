// De tekeningen van de hele avond, voor Lettervijver en Tekenvijver. Je bewaart er je favoriet, en lacht om de gekste: die komt in het avondverslag (verslag.js).
// Een pagina roept Galerij.start({ api, stand }) een keer aan, met stand() => { kijkt } of niets. Elke knop met data-galerij opent het venster.
// Tekenvijver toont dezelfde knoppen op zijn eindscherm: ken(lijst) leert de tekeningen kennen, knoppen(tekening) geeft de html, en tel(lach) werkt de aantallen bij.
window.Galerij = (() => {
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), LACH = '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="14" fill="#ffd02e" stroke="#14283a" stroke-width="2"/><path d="M7 13l5-2-3 5M25 13l-5-2 3 5" fill="none" stroke="#14283a" stroke-width="2.200" stroke-linecap="round" stroke-linejoin="round"/><path d="M8 18h16q-1 8-8 8t-8-8z" fill="#14283a"/><path d="M11.500 24q4-3 9 0-4 3-9 0z" fill="#ff7a5c"/></svg>';
  const alle = new Map(); let h, d, avond = '', lach = {}, klok = 0, fout = '', bezig = false;

  function stijl() {
    if (document.getElementById('gal9s')) return;
    const st = document.createElement('style'); st.id = 'gal9s';
    st.textContent = `.gk9{display:flex;flex-wrap:wrap;gap:6px}.gk9 button{flex:1 1 100px;display:flex;align-items:center;justify-content:center;gap:6px;min-height:46px;padding:0 8px;border:0;border-radius:14px;box-shadow:none;background:#e6dfcc;color:#14283a;font:800 15px/1.1 Nunito,system-ui,sans-serif;cursor:pointer}.gk9 svg{width:26px;height:26px;flex:none}.gk9 [aria-pressed=true]{background:#ffd23f;box-shadow:inset 0 0 0 3px #14283a}.gk9 button:disabled{opacity:1;cursor:default}
#gal9{--v:var(--card,var(--vak));--a:var(--bg,var(--diep));--t:var(--ink,var(--wit));border:0;padding:0;border-radius:26px;background:var(--a);color:var(--t);width:min(1100px,calc(100vw - 20px));max-height:calc(100dvh - 24px);overflow-y:auto}#gal9::backdrop{background:#04222899}#gal9>div{padding:18px;display:grid;gap:12px}
#gal9 .k{display:flex;align-items:center;gap:10px}#gal9 h2{flex:1;font-size:28px;margin:0}#gal9 p{margin:0;font-weight:700}#gal9 .x{min-height:46px;background:none;box-shadow:inset 0 0 0 2px var(--t);color:var(--t)}
#gal9 .l{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,230px),1fr));gap:12px}#gal9 figure{margin:0;background:#fdf8ec;color:#14283a;border-radius:12px 18px 10px 20px;padding:8px;display:grid;gap:8px;align-content:start}#gal9 canvas{display:block;width:100%;aspect-ratio:1}#gal9 figcaption{display:grid;gap:2px;font-weight:700;font-size:15px;padding:0 4px}#gal9 figcaption b{font:400 26px/1.1 "Caveat Brush",Fredoka,Nunito,system-ui,sans-serif;overflow-wrap:anywhere}#gal9 .gek{box-shadow:0 0 0 5px #ffd23f}`;
    document.head.append(st);
  }
  const lachTekst = n => n ? `${n} keer gelachen` : 'Grappig!';
  const knoppen = g => { stijl(); const [n = 0, ik = false] = lach[g.id] || []; return `<div class="gk9"><button type="button" data-lach9="${g.id}" aria-pressed="${ik}" ${g.eigen || h.stand()?.kijkt ? 'disabled' : ''}>${LACH}<span>${lachTekst(n)}</span></button><button type="button" data-bewaar9="${g.id}">Bewaren</button></div>` };
  const ken = lijst => lijst.forEach(g => alle.set(g.id, { ...alle.get(g.id), ...g }));
  function tel(nieuw) {
    lach = { ...lach, ...nieuw };
    for (const b of document.querySelectorAll('[data-lach9]')) { const [n, ik] = lach[b.dataset.lach9] || [0, false], t = lachTekst(n), s = b.querySelector('span'); b.setAttribute('aria-pressed', ik); if (s.textContent !== t) s.textContent = t }
    if (!d) return; const hoog = Math.max(1, ...Object.values(lach).map(x => x[0])); for (const f of d.querySelectorAll('figure')) f.classList.toggle('gek', (lach[f.dataset.id]?.[0] || 0) === hoog);
  }
  async function haal() {
    if (bezig) return; bezig = true;
    try { const j = await h.api('galerij', { heb: [...alle.values()].filter(g => g.ops).map(g => g.id) }); if (j.avond !== avond) { avond = j.avond; lach = {} } ken(j.lijst); fout = ''; toon(j.lijst.map(g => alle.get(g.id))); tel(j.lach) }
    catch (e) { fout = e.spel ? e.message : 'De tekeningen konden niet laden. We proberen het zo opnieuw.'; toon(null) }
    bezig = false;
  }
  function toon(lijst) {
    const p = d.querySelector('.u'), l = d.querySelector('.l');
    if (!lijst) return void (p.textContent = fout);
    p.textContent = !lijst.length ? 'Er is vanavond nog niets getekend. Elke tekening uit Tekenvijver komt hier vanzelf bij.' : h.stand()?.kijkt ? 'Lach op je gsm om de gekste. Die komt in het avondverslag.' : 'Bewaar je favoriet op je toestel. Tik op Grappig bij de gekste: waar het meest om gelachen is, komt in het avondverslag.';
    const mag = new Set(lijst.map(g => g.id)); for (const f of [...l.children]) if (!mag.has(f.dataset.id)) f.remove();
    const er = new Set([...l.children].map(f => f.dataset.id));
    for (const g of lijst) if (!er.has(g.id) && g.ops) {      // de nieuwste staat vooraan
      const f = document.createElement('figure'); f.dataset.id = g.id; f.innerHTML = `<canvas width="360" height="360" role="img" aria-label="Tekening van ${esc(g.naam)}: ${esc(g.woord)}"></canvas><figcaption><b>${esc(g.woord)}</b><span>${esc(g.naam)}, ${g.goed} keer geraden</span></figcaption>${knoppen(g)}`;
      Verslag.teken(f.firstChild.getContext('2d'), Verslag.lees(g.ops), 0, 0, 360); l.prepend(f);
    }
  }
  function open() {
    if (!h?.stand()) return; stijl();
    if (!d) {
      d = document.createElement('dialog'); d.id = 'gal9'; d.setAttribute('aria-labelledby', 'gal9t'); d.innerHTML = '<div><div class="k"><h2 id="gal9t">Tekeningen van de avond</h2><button type="button" class="x">Sluiten</button></div><p class="u" role="status">Laden</p><div class="l"></div></div>'; document.body.append(d);
      d.onclick = e => { if (e.target === d || e.target.closest('.x')) d.close() }; d.addEventListener('close', () => clearInterval(klok));
    }
    if (!d.open) d.showModal(); clearInterval(klok); klok = setInterval(() => document.hidden || haal(), 4000); haal();
  }
  document.addEventListener('click', async e => {
    if (e.target.closest('[data-galerij]')) { document.querySelectorAll('dialog[open]').forEach(x => x.close()); return open() }
    const l = e.target.closest('[data-lach9]'), b = e.target.closest('[data-bewaar9]');
    if (b) { const g = alle.get(b.dataset.bewaar9); if (g?.ops) Verslag.bewaar(Verslag.blad(g, document.fonts.check('60px "Caveat Brush"', 'a') ? 'Caveat Brush' : 'Fredoka'), Verslag.bestand(g.woord)) }
    if (l) { const wat = l.dataset.lach9, aan = l.getAttribute('aria-pressed') !== 'true', oud = lach[wat] || [0, false]; tel({ [wat]: [oud[0] + (aan ? 1 : -1), aan] }); try { tel((await h.api('lach', { wat, aan })).lach) } catch { tel({ [wat]: oud }) } }
  });
  return { start(x) { h = x }, open, ken, knoppen, tel };
})();
