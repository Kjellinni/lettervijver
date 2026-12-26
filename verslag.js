// Het avondverslag: een foto van de avond met de winnaar, de gekste tekening en de beste Snoek, om te delen in de groepschat.
// Dit bestand is in lettervijver en stille-waters (public/) precies hetzelfde: wijzig je het, kopieer het dan ook naar de andere.
//   Verslag.vul(element, gegevens, knop)   zet de foto in een element, met een deelknop
//   Verslag.blad(tekening)                 een tekening op een kaartje, om te bewaren
//   Verslag.bewaar(canvas, naam)           deelt op een gsm, en bewaart op een pc
// gegevens: { letter, boot, spellen, rij: [{ plek, naam, tot, svg }], tekening, snoek }   tekening en snoek komen van de server, snoek met svg erbij. Een svg is vierkant en staat op zichzelf.
window.Verslag = (() => {
  const KL = ['#fdf8ec', '#14283a', '#8a97a0', '#8a5a34', '#e0342f', '#f58a1f', '#ffd02e', '#3aa655', '#1f6b45', '#8fd0f0', '#2f7fd0', '#8a4fc9', '#f48fb8'], DIK = [8, 18, 40];      // kleur 0 is de gom, en ook het papier
  const B = 1080, H = 1350, NACHT = '#0f2a3f', WATER = '#1d6470', MAAN = '#ffd76a', PAPIER = '#fdf8ec', INKT = '#14283a', ROZE = '#ff8f73';
  const noem = l => l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' en ' + l.at(-1), veel = (n, een, meer) => `${n} ${n === 1 ? een : meer}`;
  const SNOEK = '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="320" viewBox="-125 -52 250 100"><path d="M-120 4Q-96-20-30-26 40-32 82-8L120-30Q112 0 122 28L84 12Q40 34-30 26-70 22-118 12L-70 6z" fill="#86a855"/><path d="M30-26l26-22 8 26zM30 24l24 20 6-24z" fill="#5f7d3a"/><path d="M-120 4Q-96-20-30-26 40-32 82-8 20-20-40-12-80-6-120 4z" fill="#a9c878"/><path d="M-108 5l4 7 5-7 5 7 5-7 5 7 5-7 5 7 5-7" fill="#fff"/><circle cx="-52" cy="-10" r="7" fill="#ffdc82"/><circle cx="-53" cy="-10" r="3" fill="#12292c"/></svg>';

  // Tekent de opdrachten uit Tekenvijver (zie tekenvijver.py) op een vierkant van g breed
  function teken(c, ops, x, y, g) {
    const l = [];
    for (const o of ops) if (o[0] === 'l') l.push({ k: o[1], d: o[2], p: [] }); else if (o[0] === 'u') l.pop(); else if (o[0] === 'w') l.length = 0; else l.at(-1)?.p.push(...o);
    c.save(); c.translate(x, y); c.scale(g / 1000, g / 1000); c.beginPath(); c.rect(0, 0, 1000, 1000); c.clip(); c.fillStyle = KL[0]; c.fillRect(0, 0, 1000, 1000); c.lineCap = c.lineJoin = 'round';
    for (const { k, d, p } of l) { if (!p.length) continue; c.strokeStyle = KL[k]; c.lineWidth = DIK[d]; c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(p[0], p[1] + .01); for (let i = 2; i < p.length; i += 2) c.lineTo(p[i], p[i + 1]); c.stroke() }
    c.restore();
  }
  const lees = ops => { try { return typeof ops === 'string' ? JSON.parse(ops) : ops || [] } catch { return [] } };
  const plaatje = svg => new Promise(ok => { if (!svg) return ok(null); const i = new Image; i.onload = () => ok(i); i.onerror = () => ok(null); i.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg) });
  const wachtLetters = letter => Promise.race([Promise.all([document.fonts.load(`400 60px "${letter}"`), document.fonts.load('700 30px Nunito')]).catch(() => { }), new Promise(r => setTimeout(r, 2500))]);

  // Schrijft een regel die altijd past: eerst kleiner, daarna afgekapt
  const pen = (c, letter) => (t, x, y, g, kleur, breed, plek = 'center', gewoon = false) => {
    t = String(t); const min = g * (gewoon ? .72 : .5); c.fillStyle = kleur; c.textAlign = plek; c.textBaseline = 'alphabetic';
    const font = () => c.font = gewoon ? `700 ${g}px Nunito, system-ui, sans-serif` : `400 ${g}px "${letter}", Nunito, system-ui, sans-serif`;
    for (font(); c.measureText(t).width > breed && g > min; font()) g -= 2;
    if (c.measureText(t).width > breed) { while (t.length > 2 && c.measureText(t + '…').width > breed) t = t.slice(0, -1).trimEnd(); t += '…' }
    c.fillText(t, x, y);
  };
  const vak = (c, x, y, b, h, r, f) => { c.fillStyle = f; c.beginPath(); c.roundRect ? c.roundRect(x, y, b, h, r) : c.rect(x, y, b, h); c.fill() };

  const waarom = t => t.n ? `${veel(t.n, 'keer', 'keer')} gelachen` : !t.goed ? 'Niemand raadde het' : t.goed < t.van ? `Maar ${t.goed} van de ${t.van} ${t.goed === 1 ? 'raadde' : 'raadden'} het` : 'Iedereen raadde het';
  const vangst = s => [s.hap ? `${veel(s.hap, 'kikker', 'kikkers')} opgehapt` : 'Geen enkele hap nodig', s.won && s.vrij ? 'Gewonnen en nooit gepakt' : s.won ? 'Gepakt, maar toch gewonnen' : s.vrij ? 'Nooit gepakt' : 'Daarna wel gepakt'];

  async function maak(d) {
    const letter = d.letter || 'Nunito', win = d.rij.filter(r => r.plek === 1).slice(0, 3), rest = d.rij.filter(r => r.plek > 1), [koppen, jager, vis] = await Promise.all([Promise.all(win.map(w => plaatje(w.svg))), plaatje(d.snoek?.svg), plaatje(d.snoek && SNOEK), wachtLetters(letter)]);
    const k = document.createElement('canvas'), c = k.getContext('2d'), t = pen(c, letter); k.width = B; k.height = H;
    // De nacht boven, de vijver onder, en de winnaar in de maan
    c.fillStyle = NACHT; c.fillRect(0, 0, B, H);
    c.fillStyle = '#cfe3ee'; for (let i = 0; i < 26; i++) { c.globalAlpha = .35 + i % 3 * .2; c.beginPath(); c.arc((i * 389 + 70) % B, 40 + i * 211 % 560, 2 + i % 3, 0, 7); c.fill() } c.globalAlpha = 1;
    const golf = (y, f) => { c.fillStyle = f; c.beginPath(); c.moveTo(0, H); c.lineTo(0, y); for (let x = 0; x < B; x += 180) c.quadraticCurveTo(x + 45, y - 22, x + 90, y), c.quadraticCurveTo(x + 135, y + 22, x + 180, y); c.lineTo(B, H); c.fill() };
    c.fillStyle = MAAN; c.beginPath(); c.arc(B / 2, 345, 188, 0, 7); c.fill(); c.fillStyle = '#f0c04e'; for (const [x, y, r] of [[420, 275, 20], [668, 300, 14], [640, 470, 24], [425, 430, 12]]) { c.beginPath(); c.arc(x, y, r, 0, 7); c.fill() }
    golf(700, WATER); c.strokeStyle = '#2f8390'; c.lineWidth = 7; c.lineCap = 'round';
    for (const [x, y] of [[-30, 770], [500, 790], [990, 850], [-60, 960], [548, 905], [1000, 1040], [-40, 1180], [1010, 1200]]) { c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + 30, y - 16, x + 60, y); c.quadraticCurveTo(x + 90, y + 16, x + 120, y); c.stroke() }
    t('Onze avond aan de vijver', B / 2, 82, 58, PAPIER, 960);
    t([new Date().toLocaleDateString('nl-BE', { day: 'numeric', month: 'long', year: 'numeric' }), d.boot].filter(Boolean).join(', '), B / 2, 126, 30, '#b9d3e0', 960, 'center', true);
    const g = [0, 290, 215, 180][win.length], stap = g * .66; koppen.forEach((p, i) => p && c.drawImage(p, B / 2 - g / 2 + (i - (win.length - 1) / 2) * stap, 345 - g / 2, g, g));
    t(`${noem(win.map(w => w.naam))} ${win.length > 1 ? 'winnen' : 'wint'} de avond!`, B / 2, 612, 84, MAAN, 1000);
    t(`${veel(win[0].tot, 'punt', 'punten')}${win.length > 1 ? ' elk' : ''} uit ${veel(d.spellen, 'spel', 'spellen')}`, B / 2, 660, 34, PAPIER, 960, 'center', true);

    // Wat er niet is, laat plaats voor de stand
    const lijst = (l, x, y, b, max) => l.slice(0, max).forEach((r, i) => { vak(c, x, y + i * 78, b, 66, 33, '#134652'); t(r.plek, x + 38, y + 45 + i * 78, 36, MAAN, 50); t(r.naam, x + 76, y + 44 + i * 78, 32, '#fff', b - 190, 'left', true); t(r.tot, x + b - 28, y + 45 + i * 78, 36, '#fff', 90, 'right') });
    const beide = d.tekening && d.snoek, onder = beide ? 1262 : 1320;
    if (d.tekening) {
      const h = 520, x = 56, y = beide ? 742 : 762; c.save(); c.translate(x + 235, y + h / 2); c.rotate(-.035); c.translate(-235, -h / 2);
      c.fillStyle = '#0a1e3066'; c.fillRect(8, 12, 470, h); c.fillStyle = '#fff'; c.fillRect(0, 0, 470, h); c.fillStyle = PAPIER; c.fillRect(20, 20, 430, 398); teken(c, lees(d.tekening.ops), 36, 20, 398);
      t(d.tekening.woord, 235, 462, 46, INKT, 430); t(`${d.tekening.naam}. ${waarom(d.tekening)}`, 235, 500, 25, '#4b6070', 440, 'center', true);
      vak(c, 85, -26, 300, 56, 10, ROZE); t('Gekste tekening', 235, 13, 36, INKT, 280); c.restore();
    } else if (rest.length) lijst(rest, 56, 770, d.snoek ? 470 : 968, 6);
    if (d.snoek) {
      const m = 796, y = beide ? 742 : 762, [een, twee] = vangst(d.snoek); vak(c, m - 160, y - 26, 320, 56, 10, ROZE); t('Beste Snoek', m, y + 13, 36, INKT, 290);
      if (jager) c.drawImage(jager, m - 105, y + 36, 210, 210); if (vis) c.drawImage(vis, m - 220, y + 176, 440, 176);
      t(d.snoek.naam, m, y + 420, 64, '#fff', 440); t(een, m, y + 466, 30, PAPIER, 440, 'center', true); t(twee, m, y + 504, 30, PAPIER, 440, 'center', true);
    } else if (d.tekening && rest.length) lijst(rest, 566, 770, 458, 6);
    if (beide && rest.length) { const l = rest.slice(0, 3), b = 968 / l.length; l.forEach((r, i) => { vak(c, 56 + i * b + 5, onder + 14, b - 10, 58, 29, '#134652'); t(`${r.plek}. ${r.naam}`, 56 + i * b + 28, onder + 53, 28, '#fff', b - 110, 'left', true); t(r.tot, 56 + (i + 1) * b - 26, onder + 54, 32, MAAN, 70, 'right') }) }
    k.alt = [`${noem(win.map(w => w.naam))} ${win.length > 1 ? 'winnen' : 'wint'} de avond met ${veel(win[0].tot, 'punt', 'punten')}`, d.tekening && `Gekste tekening: ${d.tekening.woord}, van ${d.tekening.naam}`, d.snoek && `Beste Snoek: ${d.snoek.naam}, ${vangst(d.snoek).join(', ').toLowerCase()}`].filter(Boolean).join('. ');
    return k;
  }

  function blad(g, letter = 'Caveat Brush') {
    const k = document.createElement('canvas'), c = k.getContext('2d'), t = pen(c, letter); k.width = 1080; k.height = 1240; c.fillStyle = '#fff'; c.fillRect(0, 0, 1080, 1240);
    teken(c, lees(g.ops), 40, 40, 1000); c.strokeStyle = '#e6dfcc'; c.lineWidth = 4; c.strokeRect(40, 40, 1000, 1000);
    t(g.woord, 540, 1134, 84, INKT, 980); t(`Getekend door ${g.naam}, ${new Date().toLocaleDateString('nl-BE', { day: 'numeric', month: 'long', year: 'numeric' })}`, 540, 1190, 34, '#4b6070', 980, 'center', true); return k;
  }

  // Zonder wachten tussen de tik en het delen, anders weigert een iPhone
  async function bewaar(k, naam) {
    const url = k.toDataURL('image/png'), f = new File([Uint8Array.from(atob(url.split(',')[1]), x => x.charCodeAt(0))], naam + '.png', { type: 'image/png' });
    if (matchMedia('(pointer:coarse)').matches && navigator.canShare?.({ files: [f] })) try { return await navigator.share({ files: [f] }) } catch (e) { if (e.name === 'AbortError') return }
    const a = document.createElement('a'); a.href = url; a.download = naam + '.png'; document.body.append(a); a.click(); a.remove();
  }
  const bestand = t => String(t).toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'tekening';

  let vorig = { sleutel: '', foto: null };
  async function vul(el, d, knop = true) {
    const sleutel = JSON.stringify(d); el.dataset.sleutel = sleutel;
    if (vorig.sleutel !== sleutel) { if (!el.childElementCount) el.innerHTML = '<p>De foto wordt gemaakt.</p>'; const foto = await maak(d); vorig = { sleutel, foto } }
    if (el.dataset.sleutel !== sleutel || vorig.sleutel !== sleutel) return;
    const i = new Image; i.src = vorig.foto.toDataURL('image/png'); i.alt = vorig.foto.alt; i.className = 'foto9'; el.replaceChildren(i); if (!knop) return;
    const b = document.createElement('button'); b.type = 'button'; b.className = 'deel9 knop'; b.textContent = 'Deel of bewaar de foto'; const foto = vorig.foto; b.onclick = e => { e.stopPropagation(); bewaar(foto, 'onze-avond') };
    const p = document.createElement('p'); p.textContent = 'Lukt dat niet? Hou de foto ingedrukt en kies Bewaren.'; el.append(b, p);
  }
  return { KL, DIK, teken, lees, blad, bewaar, bestand, maak, vul };
})();
