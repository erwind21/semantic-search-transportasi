/* Kaca cair: membuat lensa pembias sesuai ukuran tiap elemen, sehingga latar di tepinya ikut melengkung.
   Browser yang belum mendukung (Safari, Firefox) tetap memakai kaca buram biasa dari CSS. */
const SASARAN = '[data-testid="stForm"] [data-testid="stHorizontalBlock"], .st-key-metode [role="radiogroup"], .st-key-jumlah [role="radiogroup"]';
const NS = "http://www.w3.org/2000/svg";
let nomor = 0;

function peta(w, h) {
  // arah pembiasan disimpan sebagai warna: merah untuk mendatar, hijau untuk tegak
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const x = c.getContext("2d"), g = x.createImageData(w, h), r = Math.min(w, h) / 2, tebal = Math.min(r, 22);
  for (let j = 0, k = 0; j < h; j++) for (let i = 0; i < w; i++, k += 4) {
    const px = i + .5 - w / 2, py = j + .5 - h / 2;
    const dx = Math.max(Math.abs(px) - (w / 2 - r), 0) * Math.sign(px), dy = Math.max(Math.abs(py) - (h / 2 - r), 0) * Math.sign(py);
    const n = Math.hypot(dx, dy) || 1, kuat = Math.min(1, Math.max(0, 1 - (r - n) / tebal)) ** 2;
    g.data[k] = 128 - 127 * dx / n * kuat; g.data[k + 1] = 128 - 127 * dy / n * kuat; g.data[k + 2] = 128; g.data[k + 3] = 255;
  }
  x.putImageData(g, 0, 0);
  return c.toDataURL();
}

function lensa(el) {
  const w = Math.round(el.offsetWidth), h = Math.round(el.offsetHeight);
  if (!w || !h || el._ukuran === w + "x" + h) return;
  el._ukuran = w + "x" + h; el._svg?.remove();
  const id = "lensa" + ++nomor, svg = document.createElementNS(NS, "svg");
  svg.setAttribute("aria-hidden", "true"); svg.style.cssText = "position:absolute;width:0;height:0;pointer-events:none";
  svg.innerHTML = `<filter id="${id}" filterUnits="userSpaceOnUse" x="0" y="0" width="${w}" height="${h}" color-interpolation-filters="sRGB">
    <feImage href="${peta(w, h)}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="m"/>
    <feDisplacementMap in="SourceGraphic" in2="m" scale="${Math.min(70, h)}" xChannelSelector="R" yChannelSelector="G"/></filter>`;
  const akar = el.getRootNode(); (akar === document ? document.body : akar).append(svg);
  el._svg = svg; el.style.setProperty("--lensa", `url(#${id})`);
}

export default function () {
  if (!/Chrome\//.test(navigator.userAgent)) return;
  const dikenal = new Set(), ro = new ResizeObserver((es) => es.forEach((e) => lensa(e.target)));
  let id = 0;
  const cari = () => {
    id = 0;
    for (const el of dikenal) if (!el.isConnected) { ro.unobserve(el); el._svg?.remove(); el._ukuran = ""; dikenal.delete(el); }
    const akar = [document, ...[...document.querySelectorAll(".st-key-pembuka *, .st-key-pilihan *")].map((e) => e.shadowRoot).filter(Boolean)];
    for (const a of akar) for (const el of a.querySelectorAll(SASARAN)) if (!dikenal.has(el)) { dikenal.add(el); ro.observe(el); }
  };
  const mo = new MutationObserver(() => { id ||= requestAnimationFrame(cari); });
  mo.observe(document.body, { childList: true, subtree: true }); cari();
  const ulang = setTimeout(cari, 1500);
  return () => { mo.disconnect(); ro.disconnect(); clearTimeout(ulang); cancelAnimationFrame(id); dikenal.forEach((el) => { el._svg?.remove(); el._ukuran = ""; el.style.removeProperty("--lensa"); }); };
}
