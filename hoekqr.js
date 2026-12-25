// De QR-code die in Tekenvijver op het grote scherm altijd in een hoek staat. Lettervijver heeft zijn eigen hoek in index.html.
// hoekQr(adres, code) toont hem, hoekQr() verbergt hem. De pagina laat rechts plaats, zodat hij niets bedekt. Waar ze zelf al een grote QR-code toont, blijft hij weg: nooit twee tegelijk.
window.hoekQr = (() => {
  let e, vorig = '';
  return (adres = '', code = '') => {
    if (!e && !adres) return;
    if (!e) {
      const st = document.createElement('style');
      st.textContent = `#hoekqr{position:fixed;right:16px;bottom:16px;z-index:9;width:var(--hq);background:#0c3338e6;color:#fff;border-radius:18px;padding:10px;text-align:center;font-weight:800;font-size:clamp(12px,1.9vh,20px);line-height:1.2;pointer-events:none}#hoekqr[hidden]{display:none}
#hoekqr div{background:#fff;border-radius:10px;overflow:hidden}#hoekqr svg{display:block;width:100%;height:auto}#hoekqr b{display:block;font-size:1.9em;letter-spacing:.1em;margin-right:-.1em}
:root{--hq:min(25vh,15vw)}@media(min-width:900px){body.methoekqr{padding-right:calc(var(--hq) + 24px)}}@media(max-width:899px){#hoekqr{display:none}}`;
      document.head.append(st);
      e = document.createElement('div'); e.id = 'hoekqr'; document.body.append(e);
    }
    e.hidden = !adres; document.body.classList.toggle('methoekqr', !!adres);
    if (!adres || vorig === adres + code) return;
    vorig = adres + code;
    const q = qrcode(0, 'M'); q.addData(adres); q.make();
    e.innerHTML = `<div role="img" aria-label="QR-code om mee te doen">${q.createSvgTag({ scalable: true, margin: 2 })}</div><b></b>Scan en doe mee`; e.querySelector('b').textContent = code;
  };
})();
