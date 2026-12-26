// Het venster Spelletjeskast, voor wie al aan boord is. Lettervijver en Tekenvijver gebruiken allebei dit bestand.
// Een pagina roept Spellen.start(...) een keer aan, Spellen.open() bij een tik op de knop, en Spellen.ververs() bij elke nieuwe stand.
window.Spellen = (() => {
  const LIJST = [
    ['lettervijver', 'Lettervijver', 'Zoek woorden in de letters.', '<rect width="64" height="64" rx="18" fill="#63c2bd"/><path d="M32 33 49 16A24 24 0 1 1 40 10z" fill="#ffd23f"/><path d="M21 27l9 19 9-19" fill="none" stroke="#0c3338" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'],
    ['tekenvijver', 'Tekenvijver', 'Eén speler tekent, de rest raadt.', '<rect width="64" height="64" rx="18" fill="#ffdf7a"/><path d="M12 46q8-16 16-8t14-4" fill="none" stroke="#c92f55" stroke-width="5" stroke-linecap="round"/><path d="M34 34l15-22 8 5-15 22-9 5z" fill="#3f7fd1"/><path d="M34 34l8 5-9 5z" fill="#14283a"/>'],
    ['stillewaters', 'Stille Waters', 'Wie van de kikkers is de Snoek?', '<rect width="64" height="64" rx="18" fill="#174752"/><circle cx="46" cy="18" r="8" fill="#fff0b8"/><path d="M6 42Q14 28 32 28t20 11l8-7v20l-8-7Q46 54 32 54T6 42z" fill="#8fbf74"/><circle cx="20" cy="38" r="3.500" fill="#0c2f38"/>']];
  const PAGINA = { lettervijver: '/', tekenvijver: '/tekenvijver', stillewaters: 'https://stille-waters.onrender.com/' };      // wie alleen gaat
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  let h, d, vraag = '', bezig = '', fout = '', vorig = '';

  function maak() {
    if (d) return;
    const st = document.createElement('style');
    st.textContent = `#spk9{--v:var(--card,var(--vak));--a:var(--bg,var(--diep));--t:var(--ink,var(--wit));border:0;padding:0;border-radius:26px;background:var(--a);color:var(--t);width:min(480px,calc(100vw - 20px));max-height:calc(100dvh - 24px);overflow-y:auto}
#spk9::backdrop{background:#04222899}#spk9>div{padding:18px;display:grid;gap:12px}#spk9 .k{display:flex;align-items:center;gap:10px}#spk9 h2{flex:1;font-size:28px;margin:0}#spk9 p{margin:0;font-weight:700}
#spk9 button{min-height:46px}#spk9 .s{width:100%;height:auto;min-height:80px;display:grid;grid-template-columns:56px minmax(0,1fr) auto;gap:2px 14px;align-items:center;text-align:left;padding:10px 16px 10px 12px;border-radius:22px;background:var(--v);color:var(--t);font:700 15px/1.3 Nunito,system-ui,sans-serif}
#spk9 .s svg{width:56px;height:56px}#spk9 .s b{display:block;font:inherit;font-size:21px;font-weight:800;line-height:1.2}#spk9 .s:disabled{opacity:1;cursor:default}#spk9 .s:disabled:not(.nu) svg,#spk9 .s:disabled:not(.nu) span{opacity:.6}#spk9 .s i{font-style:normal;font-weight:800}#spk9 .nu{box-shadow:inset 0 0 0 3px var(--t)}
#ovw9{position:fixed;left:50%;top:calc(70px + env(safe-area-inset-top));transform:translateX(-50%);z-index:20;width:min(520px,calc(100vw - 20px));display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;background:#ffd23f;color:#0c3338;border-radius:20px;padding:12px 16px;font:700 16px/1.35 Nunito,system-ui,sans-serif;box-shadow:0 4px 0 #0c333840}#ovw9[hidden]{display:none}#ovw9 span{flex:1 1 180px}#ovw9 :is(a,button){min-height:44px;display:grid;place-items:center;padding:0 16px;border-radius:14px;font:800 16px Nunito,sans-serif;text-decoration:none;background:#0c3338;color:#fff}#ovw9 button{background:none;color:#0c3338;box-shadow:inset 0 0 0 2px}
#spk9 .q{background:var(--v);border-radius:22px;padding:14px;display:grid;gap:10px}#spk9 h3{font-size:21px;margin:0}#spk9 .r{display:flex;flex-wrap:wrap;gap:8px}#spk9 .r button{flex:1}#spk9 .ja{background:#c92f55;color:#fff}#spk9 .nee,#spk9 .w,#spk9 .x{background:none;box-shadow:inset 0 0 0 2px var(--t);color:var(--t)}`;
    d = document.createElement('dialog'); d.id = 'spk9'; d.setAttribute('aria-labelledby', 'spk9t'); document.body.append(st, d);
    d.addEventListener('close', () => { vraag = fout = '' });
    d.onclick = e => {
      const b = e.target.closest('button');
      if (e.target === d || b?.dataset.x) return d.close();
      if (!b) return;
      if (b.dataset.nee) { vraag = ''; return ververs() }
      if (b.dataset.weg) { vraag = 'weg'; return ververs() }
      if (b.dataset.wegja) { b.disabled = true; return h.weg() }
      if (b.dataset.solo) { b.disabled = true; const s = b.dataset.solo; return s === 'stillewaters' ? void naarStille().then(u => h.weg(u)) : h.weg(PAGINA[s]) }
      const k = b.dataset.spel; if (!k) return;
      if (!b.dataset.ja && (h.stand().loopt || !h.stand().alleen)) { vraag = k; ververs(); return d.querySelector('.ja')?.focus() }
      ga(k, true);
    };
  }
  async function ga(k, stop) {
    if (bezig) return; bezig = k; vraag = fout = ''; ververs();
    fout = await h.wissel(k, stop) || ''; bezig = ''; if (!fout) d.close(); ververs();         // lukt het, dan verandert de pagina en verdwijnt dit venster
  }
  // Een balk zolang de boot onderweg is naar een andere server, en voor wie later wakker wordt
  let balk, dicht = '', gaat = false;
  function onderweg(o) {
    if (o?.link && o.nu && !gaat) { gaat = true; return location.replace(o.link) }
    const t = !o || o.stap !== 'bezig' && dicht === (o.link || o.tekst) ? '' : o.stap === 'bezig' ? `<span>${o.naam} wordt wakker. Dit kan een minuut duren, blijf even hier.</span>` : o.stap === 'fout' ? `<span>${esc(o.tekst)}</span><button type="button">Sluiten</button>`
      : `<span>De groep speelt nu ${o.naam}.${o.link ? '' : ' Scan daar de QR-code om mee te doen.'}</span>${o.link ? `<a href="${esc(o.link)}">Ga mee</a>` : ''}<button type="button">Sluiten</button>`;
    if (o?.stap === 'bezig') dicht = '';
    if (!t && !balk) return;
    if (!balk) { maak(); balk = document.createElement('div'); balk.id = 'ovw9'; balk.setAttribute('role', 'status'); balk.onclick = e => { if (e.target.closest('button')) { const o = h.stand()?.vaart; dicht = o?.link || o?.tekst; ververs() } }; document.body.append(balk) }
    if (balk.dataset.t !== t) { balk.dataset.t = t; balk.innerHTML = t } balk.hidden = !t;
  }
  function ververs() {
    const s = h.stand(); if (!s) return;
    onderweg(s.vaart); if (s.vaart?.stap === 'bezig' && d?.open) return d.close();
    if (!d?.open) return;
    const naam = k => LIJST.find(x => x[0] === k)[1];
    if (!s.baas && vraag !== 'weg') vraag = '';
    const uit = `<div><div class="k"><h2 id="spk9t">Spelletjeskast</h2><button type="button" class="x" data-x="1">Sluiten</button></div>
<p role="status">${fout ? esc(fout) : s.baas ? `Kies een spel. Iedereen aan boord van ${esc(s.boot)} vaart vanzelf mee.` : `${esc(s.host || 'De host')} is de host en kiest het spel. Jij vaart vanzelf mee.`}</p>
${LIJST.map(([k, n, t, i]) => vraag === k ? `<div class="q" role="group" aria-label="Boot meenemen?"><h3>Boot meenemen?</h3><p>${s.loopt ? 'Het spel dat nu loopt, stopt dan. ' : ''}${s.alleen ? `Je gaat naar ${n}.` : `Dan gaat iedereen aan boord mee naar ${n}.${s.ikhost ? ' Ga je alleen, dan wordt iemand anders host.' : ''}`}</p><button type="button" class="ja" data-spel="${k}" data-ja="1">Ja, iedereen gaat mee</button><div class="r"><button type="button" class="nee" data-solo="${k}">Nee, ik ga alleen</button><button type="button" class="nee" data-nee="1">Annuleren</button></div></div>`
      : `<button type="button" class="s ${k === s.spel ? 'nu' : ''}" data-spel="${k}" ${!s.baas || k === s.spel || bezig ? 'disabled' : ''}><svg viewBox="0 0 64 64" aria-hidden="true">${i}</svg><span><b>${n}</b>${t}</span><i>${bezig === k ? 'Even wachten' : k === s.spel ? 'Hier' : ''}</i></button>`).join('')}
${vraag === 'weg' ? `<div class="q"><p>${s.baas && s.ikhost ? 'Jij gaat van boord, en iemand anders wordt host.' : 'Jij gaat van boord. De anderen spelen verder.'}</p><div class="r"><button type="button" class="ja" data-wegja="1">Ja, van boord</button><button type="button" class="nee" data-nee="1">Nee</button></div></div>` : '<button type="button" class="w" data-avond="1">Avondstand over alle spellen</button><button type="button" class="w" data-weg="1">Alleen van boord gaan</button>'}</div>`;
    if (uit !== vorig) { const f = document.activeElement, wat = d.contains(f) ? Object.entries(f.dataset)[0] : null; vorig = d.innerHTML = uit; if (wat) d.querySelector(`[data-${wat[0]}="${wat[1]}"]:not(:disabled)`)?.focus() }
  }
  // Alleen naar Stille Waters: de link neemt een geheim mee, zodat je level daar bij je account hoort. Lukt dat niet snel, dan ga je gewoon zonder.
  const lok = k => { try { return localStorage.getItem(k) } catch { return null } };
  async function naarStille(wacht = 2500) {
    let l = []; try { l = (JSON.parse(lok('lv-accounts')) || []).filter(x => x?.code).sort((a, b) => b.t - a.t) } catch { }
    const c = lok('lv-prof') || l[0]?.code; if (!c) return PAGINA.stillewaters;
    try {
      const r = await fetch('/api/koppel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: AbortSignal.timeout(wacht), body: JSON.stringify({ profiel: c, kaart: l.find(x => x.code === c)?.kaart || lok('lv-kaart') || undefined }) });
      const j = await r.json(); if (/^[0-9a-f]{8}\.[0-9a-f]{40}$/.test(j.koppel)) return PAGINA.stillewaters + '#k=' + j.koppel;
    } catch { }
    return PAGINA.stillewaters;
  }
  return { naarStille, start(x) { h = x }, open() { if (!h.stand()) return; maak(); vorig = ''; if (!d.open) d.showModal(); ververs() }, ververs, get aan() { return !!d?.open } };
})();
