/* Pilihan topik: deretan foto yang bisa digeser, diklik, atau dipindah dengan panah di keyboard. */
export default function ({ parentElement, data, setTriggerValue }) {
  const akar = parentElement.querySelector(".pilihan");
  akar._kirim = (q) => setTriggerValue("pilih", q);
  if (akar.dataset.siap) return;
  akar.dataset.siap = "1";

  const $ = (s) => akar.querySelector(s);
  const rel = $(".rel"), topik = data.topik, halus = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  let aktif = -1, seret = null, id = 0;

  const kartu = topik.map((t, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "kartu"; b.setAttribute("aria-label", t.nama);
    const g = document.createElement("img");
    g.src = t.foto; g.alt = t.alt; g.draggable = false; g.style.objectPosition = t.posisi;
    const f = document.createElement("span"); f.className = "bingkai";
    f.append(g); b.append(f); rel.append(b);
    const c = document.createElement("i"); c.style.backgroundImage = `url("${t.foto}")`; $(".cahaya").append(c);
    b.onclick = () => { if (!akar.classList.contains("diseret")) ke(i); };
    return b;
  });

  const tengah = (i) => kartu[i].offsetLeft + kartu[i].offsetWidth / 2 - rel.clientWidth / 2;
  const ke = (i, cara) => rel.scrollTo({ left: tengah(Math.max(0, Math.min(topik.length - 1, i))), behavior: cara || (halus ? "smooth" : "auto") });

  const tulis = (i) => {
    if (i === aktif) return;
    aktif = i;
    const t = topik[i];
    $(".nama").textContent = t.nama; $(".desk").textContent = t.desk;
    $(".jumlah").textContent = t.jumlah; $(".query").textContent = t.query;
    $(".urut").textContent = i + 1; $(".garis i").style.transform = `scaleX(${(i + 1) / topik.length})`;
    kartu.forEach((k, n) => k.setAttribute("aria-current", n === i));
    [...$(".cahaya").children].forEach((c, n) => c.classList.toggle("nyala", n === i));
    if (halus) akar.querySelectorAll(".rinci > *").forEach((e) =>
      e.animate([{ opacity: 0 }, { opacity: getComputedStyle(e).opacity }], { duration: 420, easing: "ease-out" }));
  };

  const atur = () => {
    id = 0;
    const c = rel.scrollLeft + rel.clientWidth / 2;
    let dekat = 0, jarak = Infinity;
    kartu.forEach((k, i) => {
      const x = (k.offsetLeft + k.offsetWidth / 2 - c) / k.offsetWidth, a = Math.min(Math.abs(x), 1.6);
      if (Math.abs(x) < jarak) { jarak = Math.abs(x); dekat = i; }
      k.style.transform = `scale(${1 - a * .17})`;
      k.style.setProperty("--redup", Math.min(a, 1) * .62);
      k.querySelector("img").style.transform = `scale(1.16) translateX(${-x * 6}%)`;      // foto bergeser lebih lambat dari bingkai
    });
    tulis(dekat);
  };
  rel.addEventListener("scroll", () => { id ||= requestAnimationFrame(atur); }, { passive: true });

  // geser dengan tetikus; layar sentuh memakai geseran bawaan
  rel.addEventListener("pointerdown", (e) => { if (e.pointerType === "mouse" && e.button === 0) seret = { x: e.clientX, kiri: rel.scrollLeft, dari: aktif }; });
  const gerak = (e) => {
    if (!seret) return;
    const dx = e.clientX - seret.x;
    if (Math.abs(dx) > 6) akar.classList.add("diseret");
    if (akar.classList.contains("diseret")) rel.scrollLeft = seret.kiri - dx;
  };
  const lepas = (e) => {
    if (!seret) return;
    const dx = e.clientX - seret.x, dari = seret.dari; seret = null;
    if (akar.classList.contains("diseret")) {
      ke(aktif === dari && Math.abs(dx) > 40 ? dari - Math.sign(dx) : aktif);
      setTimeout(() => akar.classList.remove("diseret"), halus ? 450 : 0);
    }
  };
  addEventListener("pointermove", gerak); addEventListener("pointerup", lepas);

  $(".total").textContent = topik.length;
  akar.addEventListener("keydown", (e) => {
    const n = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (n) { e.preventDefault(); ke(aktif + n); }
  });
  $(".cari").onclick = () => akar._kirim(topik[aktif].query);

  let lebar = 0;
  const ro = new ResizeObserver(() => { if (rel.clientWidth !== lebar) { lebar = rel.clientWidth; ke(aktif < 0 ? data.awal : aktif, "auto"); atur(); } });
  ro.observe(rel);
  return () => { ro.disconnect(); cancelAnimationFrame(id); removeEventListener("pointermove", gerak); removeEventListener("pointerup", lepas); };
}
