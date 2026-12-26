// De boot in de lobby van Lettervijver en Tekenvijver: iedereen zit op een bank, met de naam op de plank.
// bootBeeld(element, { naam, vlag, lijst, kijkers, hoogte })
//   lijst: [{ id, naam, svg, host, ik, uit, sub, kleur, hoed }], met svg het poppetje, sub een klein regeltje onder de naam, kleur die van het team, hoed waar als het dier zelf iets op het hoofd draagt
//   hoogte: hoeveel plaats er is op een breed scherm. Zonder hoogte (op een gsm) mag de boot zo hoog worden als nodig.
window.bootBeeld = (() => {
  const PET = '<svg class="pet" viewBox="-24 -26 48 32" aria-hidden="true"><path d="M-17 2q17-9 34 0l-2-9q9-4 6-11-21-13-42 0-3 7 6 11z" fill="#fff" stroke="#14283a" stroke-width="2.5" stroke-linejoin="round"/><path d="M-17 2q17-9 34 0l-1-6q-16-7-32 0z" fill="#14283a"/><circle cy="-10" r="3.6" fill="#ffc93c"/></svg>';
  const esc = t => String(t).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), beelden = new Map();
  let stijl = false;
  const css = `.boot11{--m:50px;--rand:#4a2a15;color:#14283a;font-weight:800;line-height:1.15}.boot11 *{box-sizing:border-box}
.boot11 .mast{display:grid;justify-items:center;position:relative;padding-bottom:calc(var(--m)*.3)}.boot11 .mast::after{content:"";position:absolute;bottom:0;width:5px;height:calc(var(--m)*.3);background:var(--rand)}
.boot11 .wimpel{max-width:72%;display:flex;align-items:center;gap:8px;background:#ffd23f;padding:.25em 1.2em;font-size:clamp(17px,calc(var(--m)*.32),44px);text-align:center;overflow-wrap:anywhere;clip-path:polygon(0 0,100% 0,calc(100% - .5em) 50%,100% 100%,0 100%,.5em 50%)}.boot11 .wimpel svg{height:1.5em;width:auto;flex:none}
.boot11 ul{list-style:none;margin:0 5px;padding:0;display:grid;grid-template-columns:repeat(var(--kol),minmax(0,1fr));background:#8a5230;border:3px solid var(--rand);border-bottom:0;border-radius:6px 6px 0 0}
.boot11 li{position:relative;display:grid;justify-items:center;align-content:end;padding:calc(var(--m)*.16) 2px 4px;min-width:0}.boot11 li::before{content:"";position:absolute;left:0;right:0;bottom:0;height:var(--plank);background:#c98a55;border-block:3px solid var(--rand)}
.boot11 li>*{position:relative}.boot11 .dier{display:block;width:var(--m)!important;height:var(--m)!important;padding:calc(var(--m)*.1)!important;box-shadow:0 0 0 2px var(--rand)}.boot11 .ik .dier{box-shadow:0 0 0 4px #fff}.boot11 .weg .dier{opacity:.4}
.boot11 .plaat{height:calc(var(--plank) - 8px);display:grid;align-content:center;max-width:100%;padding:0 .5em;border-radius:.5em;background:#fffdf5;text-align:center;white-space:nowrap}.boot11 .plaat>*{display:block;overflow:hidden;text-overflow:ellipsis}.boot11 .plaat small{font-size:max(11px,.72em);font-weight:700}
.boot11 .ik .plaat{background:#14283a;color:#fff}.boot11 .weg .plaat{opacity:.75}
.boot11 .pet{position:absolute;z-index:1;width:calc(var(--m)*.8);top:calc(var(--m)*-.24);left:calc(50% - var(--m)*.4)}.boot11 .hoed .pet{width:calc(var(--m)*.5);top:calc(var(--m)*.5);left:calc(50% - var(--m)*.68)}
.boot11 .leeg::after{content:"";width:calc(var(--m)*.7);height:calc(var(--m)*.7);margin-bottom:calc(var(--plank) + var(--m)*.12);border:2px dashed #ffffff70;border-radius:50%}
.boot11 .romp{display:block;width:100%;height:clamp(40px,calc(var(--m)*.75),96px)}.boot11 .kijkt{margin:4px 0 0;text-align:center;color:inherit}.boot11 .op{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.boot11 .in{animation:instap11 .6s cubic-bezier(.3,1.5,.6,1)}@keyframes instap11{from{transform:translateY(-60px);opacity:0}}@media(prefers-reduced-motion:reduce){.boot11 .in{animation:none}}`;
  const ROMP = `<svg class="romp" viewBox="0 0 400 60" preserveAspectRatio="none" aria-hidden="true"><path d="M0 0H400Q390 58 330 58H70Q10 58 0 0z" fill="#b8322a" stroke="#4a2a15" stroke-width="3" vector-effect="non-scaling-stroke"/><path d="M4 13H396" stroke="#fffdf5" stroke-width="5"/><path d="M0 50${'q12.5-9 25 0t25 0'.repeat(8)}V60H0z" fill="var(--golf,#6cc5bd)"/></svg>`;
  // Zo groot mogelijke zitplaatsen: kies het aantal per bank dat de meeste plaats per dier laat
  function maat(n, b, h) {
    if (!h) { return { kol: 4, m: Math.min(b / 4 * .72, n > 8 ? 50 : 62) } }
    let best = { m: 0, kol: 4 };
    for (let kol = 4; kol <= Math.max(4, Math.min(16, b / 84)); kol++) { const m = Math.min(b / kol * .66, 190, (h - 60) / (Math.ceil(n / kol) * 1.62 + 1.5)); if (m > best.m) best = { m, kol } }
    return { kol: best.kol, m: Math.max(38, best.m) };
  }
  function teken(e) {
    const o = beelden.get(e), b = e.clientWidth; if (!b) return;
    const n = Math.max(4, o.lijst.length), { kol, m } = maat(n, b - 16, o.hoogte?.()), cel = (b - 16) / kol, vol = Math.ceil(n / kol) * kol, groot = Math.max(13.5, m * .23), sub = o.lijst.some(p => p.sub);
    const zit = p => {
      const f = Math.max(11, Math.min(groot, (cel - 6) / ([...p.naam].length * .66 + 1)));
      return `<li data-z="${esc(p.id)}" class="${p.ik ? 'ik ' : ''}${p.uit ? 'weg ' : ''}${p.hoed ? 'hoed ' : ''}${o.gezien && !o.gezien.has(p.id) ? 'in' : ''}">${p.svg}${p.host ? PET : ''}<span class="plaat" style="font-size:${f.toFixed(1)}px"><span>${esc(p.naam)}</span>${p.sub ? `<small${p.kleur ? ` style="background:${p.kleur};color:#fff;border-radius:6px;padding:0 5px"` : ''}>${esc(p.sub)}</small>` : ''}${p.host ? '<span class="op">, host</span>' : ''}${p.uit ? '<span class="op">, niet verbonden</span>' : ''}</span></li>`;
    };
    const stijlen = `--kol:${kol};--m:${m.toFixed(1)}px;--plank:${Math.round(groot * 1.25 + (sub ? Math.max(11, groot * .72) * 1.25 : 0) + 12)}px`;
    const h = `<div class="mast"><div class="wimpel">${o.vlag || ''}<span>${esc(o.naam)}</span></div></div><ul>${o.lijst.map(zit).join('')}${'<li class="leeg" aria-hidden="true"></li>'.repeat(vol - o.lijst.length)}</ul>${ROMP}${o.kijkers?.length ? `<p class="kijkt">Kijkt mee: ${o.kijkers.map(esc).join(', ')}</p>` : ''}`;
    // Enkel hertekenen als er iets verandert. Wie nieuw is, springt een keer aan boord.
    const kaal = stijlen + h.replace(/ in"|"in"/g, '"');
    if (o.kaal !== kaal) { o.kaal = kaal; e.className = 'boot11'; e.style.cssText = stijlen; e.innerHTML = h }
    o.gezien = new Set(o.lijst.map(p => p.id));
  }
  addEventListener('resize', () => { for (const e of beelden.keys()) teken(e) });
  return (e, o) => {
    if (!stijl) { stijl = true; const s = document.createElement('style'); s.textContent = css; document.head.append(s) }
    beelden.set(e, Object.assign(beelden.get(e) || {}, o)); teken(e);
  };
})();
