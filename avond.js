// De avondstand over alle spellen, voor Lettervijver en Tekenvijver. De telling zelf staat in avond.py.
// Een pagina roept Avond.start(...) een keer aan en Avond.ververs(merk) bij elke nieuwe stand. Elke knop met data-avond opent het venster.
window.Avond = (() => {
  const SPEL = [['lettervijver', 'Letter', 'Lettervijver'], ['tekenvijver', 'Teken', 'Tekenvijver'], ['stillewaters', 'Stille', 'Stille Waters']];
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const noem = l => l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' en ' + l.at(-1);
  const punten = n => `${n} ${n === 1 ? 'punt' : 'punten'}`;
  const BEKER = '<svg viewBox="0 0 64 64" aria-hidden="true"><path d="M18 10h28v16a14 14 0 0 1-28 0zM18 15H8q0 14 12 15M46 15h10q0 14-12 15" fill="none" stroke="#0c3338" stroke-width="5" stroke-linejoin="round"/><path d="M18 10h28v16a14 14 0 0 1-28 0z" fill="#ffd23f" stroke="#0c3338" stroke-width="4"/><path d="M32 40v10M20 54h24" stroke="#0c3338" stroke-width="6" stroke-linecap="round"/></svg>';
  let h, d, m = null, data = null, vraag = '', fout = '', vorig = '', halen = 0;
  const gezien = { get: () => { try { return sessionStorage.getItem('lv-avond') } catch { return null } }, set: v => { try { sessionStorage.setItem('lv-avond', v) } catch { } } };

  function maak() {
    if (d) return;
    const st = document.createElement('style');
    st.textContent = `#avo9{--v:var(--card,var(--vak));--a:var(--bg,var(--diep));--t:var(--ink,var(--wit));border:0;padding:0;border-radius:26px;background:var(--a);color:var(--t);width:min(620px,calc(100vw - 20px));max-height:calc(100dvh - 24px);overflow-y:auto}
#avo9::backdrop{background:#04222899}#avo9>div{padding:18px;display:grid;gap:12px}#avo9 .k{display:flex;align-items:center;gap:10px}#avo9 h2{flex:1;font-size:28px;margin:0}#avo9 p{margin:0;font-weight:700}#avo9 button{min-height:46px}
#avo9 table{width:100%;border-collapse:separate;border-spacing:0 5px;font:700 16px/1.25 Nunito,system-ui,sans-serif}#avo9 th{font-size:14px;font-weight:800;text-align:right;padding:0 8px}#avo9 th:nth-child(2){text-align:left}#avo9 td{background:var(--v);padding:7px 8px;text-align:right;font-variant-numeric:tabular-nums}#avo9 td:first-child{border-radius:14px 0 0 14px;width:38px;text-align:center;font-weight:800}#avo9 td:nth-child(2){text-align:left;overflow-wrap:anywhere}#avo9 td:last-child{border-radius:0 14px 14px 0;font-size:21px;font-weight:800}#avo9 .ik td{box-shadow:inset 0 3px var(--t),inset 0 -3px var(--t)}#avo9 .een td:first-child{background:#ffd23f;color:#0c3338}
#avo9 .w9{background:#ffd23f;color:#0c3338;border-radius:22px;padding:16px;display:grid;gap:6px;justify-items:center;text-align:center}#avo9 .w9 h2{font-size:clamp(28px,7vw,44px);line-height:1.1;color:inherit;overflow-wrap:anywhere}#avo9 .w9 .f{display:flex;flex-wrap:wrap;gap:8px;justify-content:center}#avo9 .w9 .f>*{width:84px;height:84px}#avo9 .w9>svg{width:64px;height:64px}
#avo9 .fv{display:grid;gap:8px;justify-items:center;text-align:center}#avo9 .fv p{font-size:15px}#avo9 .foto9{display:block;width:100%;max-width:440px;height:auto;border-radius:18px}#avo9 .deel9{background:#ffd23f;color:#0c3338;width:100%;max-width:440px;min-height:56px;font-size:20px}
#avo9 .q{background:var(--v);border-radius:22px;padding:14px;display:grid;gap:10px}#avo9 .r{display:flex;flex-wrap:wrap;gap:8px}#avo9 .r button{flex:1 1 160px}#avo9 .ja{background:#c92f55;color:#fff}#avo9 .nee,#avo9 .x{background:none;box-shadow:inset 0 0 0 2px var(--t);color:var(--t)}
@media(min-width:1000px){#avo9.kijkt{width:min(980px,90vw)}#avo9.kijkt table{font-size:24px}#avo9.kijkt td:last-child{font-size:32px}#avo9.kijkt .w9 h2{font-size:64px}#avo9.kijkt.foto{width:min(1240px,94vw)}#avo9.kijkt.foto>div{grid-template-columns:auto minmax(0,1fr);align-items:start}#avo9.kijkt.foto .k{grid-column:1/-1}#avo9.kijkt.foto .fv{grid-row:2/9}#avo9.kijkt .foto9{width:auto;max-width:none;height:min(74vh,900px)}}`;
    d = document.createElement('dialog'); d.id = 'avo9'; d.setAttribute('aria-labelledby', 'avo9t'); document.body.append(st, d);
    d.addEventListener('close', () => { vraag = fout = '' });
    d.onclick = e => {
      const b = e.target.closest('button');
      if (e.target === d || b?.dataset.x) return d.close();
      if (!b) return;
      if ('vraag' in b.dataset) { vraag = b.dataset.vraag; fout = ''; return teken() }
      if (b.dataset.doe) { b.disabled = true; vraag = ''; haal(b.dataset.doe) }
    };
  }
  // Het poppetje van deze pagina als los plaatje, met plaats voor een hoed
  const los = i => { const p = i && h.pop(i); return !p ? null : p.replace(/viewBox="[^"]*"/, 'xmlns="http://www.w3.org/2000/svg" width="432" height="432" viewBox="-14 -24 92 92"').replace(/style="[^"]*"([^>]*)>/, `$1><defs>${h.filters}</defs>`) };
  const foto = n => ({ letter: h.letter, boot: data.boot, spellen: n, rij: data.rij.slice(0, 12).map(x => ({ plek: x.plek, naam: x.naam, tot: x.tot, svg: x.plek === 1 ? los(x.wie) : null })), tekening: data.verslag.tekening, snoek: data.verslag.snoek && { ...data.verslag.snoek, svg: los(data.verslag.snoek.wie) } });
  async function haal(actie = 'avond') {
    const nr = ++halen;
    try { const j = await h.api(actie); if (nr !== halen) return; data = j; m = j.merk; fout = ''; if (m?.klaar) gezien.set(m.klaar) }
    catch (e) { if (nr !== halen) return; fout = e.spel ? e.message : 'De avondstand kon niet laden. Probeer het zo nog eens.' }
    teken();
  }
  function teken() {
    if (!d?.open) return;
    const s = h.stand() || {}, rij = data?.rij || [], klaar = !!data?.merk?.klaar, win = rij.filter(x => x.plek === 1), n = data?.n || [0, 0, 0], samen = n.reduce((a, b) => a + b, 0);
    const kolom = SPEL.map((x, i) => i).filter(i => n[i]);
    const uit = `<div><div class="k"><h2 id="avo9t">Avondstand</h2><button type="button" class="x" data-x="1">Sluiten</button></div>
${fout ? `<p role="alert">${esc(fout)}</p>` : ''}${!data ? fout ? '' : '<p>Laden</p>' : !rij.length ? '<p>Er is nog geen spel uitgespeeld. Na elk spel komen hier punten bij, ook als jullie van spel wisselen.</p>'
        : `${klaar && data.verslag ? '<div class="fv"></div>' : klaar ? `<div class="w9">${win.some(x => x.wie) ? `<div class="f">${win.slice(0, 4).map(x => x.wie ? h.pop(x.wie) : '').join('')}</div>` : BEKER}<h2>${esc(noem(win.map(x => x.naam)))} ${win.length > 1 ? 'winnen' : 'wint'} de avond!</h2><p>Met ${punten(win[0].tot)}${win.length > 1 ? ' elk' : ''} uit ${samen} ${samen === 1 ? 'spel' : 'spellen'}</p></div>` : ''}
<table><thead><tr><th></th><th>Speler</th>${kolom.map(i => `<th><abbr title="${SPEL[i][2]}, ${n[i]} keer gespeeld" style="text-decoration:none">${SPEL[i][1]}</abbr></th>`).join('')}<th>Totaal</th></tr></thead><tbody>${rij.map(x => `<tr class="${x.wie && x.wie === s.ik ? 'ik' : ''} ${x.plek === 1 ? 'een' : ''}"><td>${x.plek}</td><td>${esc(x.naam)}</td>${kolom.map(i => `<td>${x.pt[i]}</td>`).join('')}<td>${x.tot}</td></tr>`).join('')}</tbody></table>`}
<p style="font-size:15px">Per spel verdien je 2 tot 10 punten. Van Lettervijver, Tekenvijver en Stille Waters tellen telkens je beste 3 keren, zodat geen enkel spel doorweegt. Een spel dat halverwege stopt, telt niet mee.</p>
${data?.tek ? `<button type="button" data-galerij="1">Tekeningen van de avond (${data.tek})</button>` : ''}
${klaar || !rij.length ? '' : '<p style="font-size:15px">Sluit de host de avond af, dan krijgt iedereen een foto met de winnaar, de gekste tekening en de beste Snoek.</p>'}
${!s.baas || !rij.length ? '' : vraag === 'nieuw' ? '<div class="q"><p>Alle punten en tekeningen van deze avond verdwijnen, voor iedereen. Bewaar eerst wat je wil houden.</p><div class="r"><button type="button" class="ja" data-doe="avondnieuw">Ja, begin opnieuw</button><button type="button" class="nee" data-vraag="">Annuleren</button></div></div>'
        : s.loopt ? '<p>Na dit spel kan je hier de avond afsluiten.</p>' : `<div class="r">${klaar ? '<button type="button" data-doe="avondverder">Toch nog verder spelen</button>' : '<button type="button" class="ja" data-doe="avondklaar">Avond afsluiten en winnaar tonen</button>'}<button type="button" class="nee" data-vraag="nieuw">Nieuwe avond</button></div>`}</div>`;
    d.classList.toggle('kijkt', !!s.kijkt); d.classList.toggle('foto', !!(klaar && data.verslag));
    if (uit !== vorig) { const f = d.contains(document.activeElement); vorig = d.innerHTML = uit; if (f) d.querySelector('button')?.focus() }
    const v = d.querySelector('.fv'); if (v) Verslag.vul(v, foto(samen), !s.kijkt).catch(() => { v.innerHTML = '<p>De foto lukt niet op dit toestel.</p>' });
  }
  function open() { if (!h?.stand()) return; maak(); vorig = ''; if (!d.open) d.showModal(); teken(); haal() }
  // Een knop op het eindscherm, die ook op het grote scherm toont wie er voor staat
  const regel = () => !m ? '' : `${BEKER}<span><b>Avondstand</b>${esc(noem([...m.top, ...(m.meer ? [`${m.meer} anderen`] : [])]))} ${m.top.length > 1 ? 'staan' : 'staat'} eerst met ${punten(m.tot)}.${m.ik && m.ik[0] > 1 ? ` Jij staat ${m.ik[0]}${m.ik[0] === 8 || m.ik[0] > 19 ? 'ste' : 'de'} met ${m.ik[1]}.` : ''}</span>`;
  function ververs(nieuw) {
    const oud = m; m = nieuw || null;
    if (m?.klaar && m.klaar !== gezien.get()) { gezien.set(m.klaar); if (!d?.open) return open() }      // de host sluit de avond af: iedereen ziet de winnaar
    if (d?.open) { if (oud?.v !== m?.v || oud?.klaar !== m?.klaar) haal(); else teken() }
  }
  document.addEventListener('click', e => { if (e.target.closest('[data-avond]')) { document.querySelectorAll('dialog[open]').forEach(x => x.close()); open() } });
  return { start(x) { h = x }, open, ververs, regel };
})();
