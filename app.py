"""Prototipe pencarian berita transportasi. Jalankan: streamlit run app.py"""
import html
import re

import pandas as pd
import streamlit as st

import ir_core as ic

st.set_page_config(page_title="Pencarian Berita Transportasi", page_icon=":material/sailing:", layout="wide")
st.html(ic.ROOT / "gaya.css")

COMMONS = "https://upload.wikimedia.org/wikipedia/commons/thumb/"
# Foto dari Wikimedia Commons: (berkas lokal, alamat, lebar, judul, fotografer, lisensi).
FOTO = {
    "pembuka": ("pembuka.jpg", "b/b8/Sunset_in_Labuan_Bajo_%2817118707882%29.jpg", 1920, "Labuan Bajo", "Jorge Láscar", "CC BY 2.0"),
    "laut": ("laut.jpg", "0/06/Bali-Strait_Indonesia_KMP-Niaga-Ferry-II-01.jpg", 1280, "Feri di Selat Bali", "CEphoto, Uwe Aranas", "CC BY-SA 3.0"),
    "udara": ("udara.jpg", "0/0c/PK-GFA_Boeing_738WL_Garuda_Indonesia_%2812236227404%29.jpg", 1280, "Garuda Indonesia", "Aeroprints.com", "CC BY-SA 3.0"),
    "gunung": ("gunung.jpg", "4/44/Mount_Bromo_East_Java.jpg", 1280, "Bromo dan Semeru", "Trizul", "CC BY-SA 4.0"),
    "rel": ("rel.jpg", "d/df/Whoosh_High-speed_Train_in_Tegalluar.jpg", 1280, "Whoosh di Tegalluar", "NFarras", "CC BY-SA 4.0"),
    "jalan": ("jalan.jpg", "6/68/Transjakarta_DMR-250298.jpg", 1280, "Transjakarta", "デスタサトリア", "CC BY-SA 4.0"),
}
# Topik pilihan. Kata dasar (hasil stemming) dipakai untuk menghitung berita yang menyebut topik itu.
TOPIK = {
    "laut": dict(nama="Laut", ikon="directions_boat", query="potongan harga tiket kapal saat liburan", posisi="60% 50%",
                 desk="Pelabuhan, kapal feri, dan penyeberangan antarpulau, dari diskon tiket sampai antrean kendaraan.",
                 kata={"kapal", "labuh", "feri"}),
    "udara": dict(nama="Udara", ikon="flight", query="mahalnya ongkos naik pesawat", posisi="9% 50%",
                  desk="Tarif batas atas, maskapai, dan bandara. Query ini sengaja tidak memakai kata tiket atau tarif.",
                  kata={"pesawat", "terbang", "bandara", "maskapai"}),
    "gunung": dict(nama="Erupsi", ikon="volcano", query="penerbangan dibatalkan karena gunung meletus", posisi="48% 50%",
                   desk="Abu vulkanik yang menutup bandara dan mengubah jadwal penerbangan.",
                   kata={"erupsi", "vulkanik", "letus"}),
    "rel": dict(nama="Rel", ikon="train", query="sejarah perkeretaapian Indonesia", posisi="58% 50%",
                desk="Whoosh, KRL, LRT, MRT, dan kereta antarkota. Topik yang paling banyak muncul di koleksi ini.",
                kata={"kereta", "perkeretaapian", "krl", "lrt", "mrt", "whoosh"}),
    "jalan": dict(nama="Bus", ikon="directions_bus", query="tarif dan layanan bus Transjakarta", posisi="52% 50%",
                  desk="Bus kota dan bus listrik: tarif, rute baru, dan rencana penambahan armada.",
                  kata={"bus", "transjakarta"}),
}
CONTOH = {t["query"]: t for t in TOPIK.values()}
METODE = {
    "Semantic Search": "Cosine similarity antara embedding query dan embedding dokumen.",
    "BM25": "Kecocokan kata setelah stemming; k1 = 1,2 dan b = 0,75.",
    "Hybrid (RRF)": "Gabungan peringkat BM25 dan Semantic Search dengan k = 60.",
}
WARNA = {"TF-IDF/VSM": "tfidf", "BM25": "bm25", "Semantic Search": "semantic", "Hybrid (RRF)": "hybrid"}


@st.cache_resource(show_spinner="Memuat model dan indeks, sekitar setengah menit pada pemakaian pertama...")
def load_engine():
    df = ic.load_docs()
    return df, ic.BM25(ic.load_tokens(df)), ic.SemanticSearch(df["text"].tolist())


def all_scores(query):
    bm, se = bm25.scores(query), sem.scores(query)
    return {"Semantic Search": se, "BM25": bm, "Hybrid (RRF)": ic.rrf([bm, se])}


def highlight(text, query):
    """Tebalkan kata yang akar katanya sama dengan kata pada query."""
    terms = set(ic.preprocess(query))
    return "".join(
        f"<mark>{html.escape(w)}</mark>" if set(ic.preprocess(w)) & terms else html.escape(w)
        for w in re.split(r"([A-Za-z0-9]+)", text)
    )


def buka_hasil(query):
    st.session_state.query, st.session_state.contoh = query, query if query in CONTOH else None
    st.session_state.buka_hasil = True


def pilih_contoh():
    if st.session_state.contoh:
        st.session_state.query = st.session_state.contoh


def pilih_topik():
    buka_hasil(st.session_state.pilihan.pilih)


def cari():
    """Tombol atau Enter: buka hasil, dan lepas tanda contoh bila query-nya lain."""
    if st.session_state.query.strip():
        buka_hasil(st.session_state.query)
    else:
        st.session_state.contoh = None


def hentian(rank, i, skor, isi="", ket=""):
    """Satu hasil pencarian sebagai perhentian pada jalur."""
    judul, url = html.escape(df["title"][i]), html.escape(df["url"][i], quote=True)
    return (f'<li class="henti" style="--n:{rank}"><span class="henti-no">{rank}</span>'
            f'<div class="henti-kepala"><a href="{url}" target="_blank" rel="noopener">{judul}</a>'
            f'{f"""<span class="skor">{koma(skor, 4)}</span>""" if isi else ""}</div>'
            f'{f"<p>{isi}</p>" if isi else ""}<small>{ket}</small></li>')


def koma(v, n=3):
    return f"{v:.{n}f}".replace(".", ",")


def foto(nama):
    """Alamat foto: berkas di folder static bila ada, selain itu langsung dari Wikimedia Commons."""
    berkas, alamat, lebar, *_ = FOTO[nama]
    if (ic.ROOT / "static" / berkas).exists():
        return f"app/static/{berkas}"
    return f"{COMMONS}{alamat}/{lebar}px-{alamat.rsplit('/', 1)[1]}"


def kolom_cari(kunci="cari"):
    with st.container(key=kunci):
        with st.form("form_cari", border=False):
            a, b = st.columns([5, 1], vertical_alignment="center")
            a.text_input("Berita apa yang Anda cari?", key="query", placeholder="Contoh: diskon tiket kapal", icon=":material/search:", label_visibility="collapsed")
            b.form_submit_button("Cari", width="stretch", on_click=cari)


def kepala(judul, ket):
    st.session_state.pop("buka_hasil", None)
    st.html(f'<div class="kepala"><h1>{judul}</h1><p>{ket}</p></div>')
    kolom_cari()
    st.pills("Contoh pencarian", list(CONTOH), key="contoh", on_change=pilih_contoh,
             format_func=lambda q: f":material/{CONTOH[q]['ikon']}: {CONTOH[q]['nama']}")
    return st.session_state.query


@st.cache_data(show_spinner=False)
def ringkasan():
    """Angka koleksi untuk Beranda, dihitung langsung dari korpus."""
    tokens = [set(t) for t in ic.load_tokens(df)]
    return {
        "berita": len(df),
        "kata": round(df["body"].str.split().str.len().mean()),
        "kosakata": len(bm25.index),
        "query": len(pd.read_csv(ic.DATA / "queries.csv")),
        "topik": {k: sum(bool(t & v["kata"]) for t in tokens) for k, v in TOPIK.items()},
    }


def ribuan(n):
    return f"{n:,}".replace(",", ".")


def baca(nama):
    return (ic.ROOT / "tampilan" / nama).read_text(encoding="utf-8")


GAYA = baca("komponen.css")
kaca = st.components.v2.component("kaca", js=baca("kaca.js"))
pembuka = st.components.v2.component("pembuka", css=GAYA, js=baca("pembuka.js"), html="""
<section class="pembuka"><img alt="Perahu di Labuan Bajo saat matahari terbenam"><canvas aria-hidden="true"></canvas>
<div class="isi"><h1><span>Pencarian</span> <span>Berita</span> <span>Transportasi</span></h1>
<p class="ket"></p></div></section>""")
pilihan = st.components.v2.component("pilihan", css=GAYA, js=baca("pilihan.js"), html="""
<section class="pilihan" aria-label="Pilih topik"><div class="cahaya" aria-hidden="true"></div>
<div class="atas"><h2>Pilih topik</h2></div>
<div class="rel"></div>
<div class="rinci" aria-live="polite"><div><h3 class="nama"></h3><p class="banyak"><span class="jumlah"></span> berita</p></div>
<div><p class="desk"></p><p class="contoh">Contoh pencarian: <span class="query"></span></p></div>
<button type="button" class="cari">Lihat beritanya</button></div>
<div class="posisi"><span class="urut"></span><span class="garis"><i></i></span><span class="total"></span></div></section>""")


# ---------- Halaman ----------
def beranda():
    if st.session_state.pop("buka_hasil", False):
        st.switch_page(hal_cari)
    r = ringkasan()
    pembuka(key="pembuka", data={"foto": foto("pembuka"), "ket": f"{len(df)} berita ANTARA News, dikumpulkan Oktober 2026"})

    with st.container(key="keterangan"):
        st.html("<h2>Tulis saja seperti Anda bertanya</h2><p>Semantic Search mencari berita yang maknanya dekat, walaupun katanya berbeda. "
                "BM25 mencari berita yang katanya sama. Hybrid menggabungkan urutan keduanya.</p>")
        kolom_cari("cari_utama")

    pilihan(key="pilihan", on_pilih_change=pilih_topik, data={"awal": 1, "topik": [
        {**{k: t[k] for k in ("nama", "desk", "query", "posisi")}, "foto": foto(k), "alt": FOTO[k][3], "jumlah": r["topik"][k]}
        for k, t in TOPIK.items()]})

    with st.container(key="koleksi"):
        angka = [(r["berita"], "Berita", "Artikel transportasi dari ANTARA News"),
                 (r["kosakata"], "Kata dasar unik", "Setelah stopword dibuang dan kata di-stemming"),
                 (r["kata"], "Kata per berita", "Rata-rata panjang isi artikel"),
                 (r["query"], "Query uji", "Dipakai untuk mengukur keempat metode")]
        st.html('<section class="angka"><h2>Isi koleksi</h2><dl>'
                + "".join(f"<div><dd>{ribuan(n)}</dd><dt>{a}</dt><p>{b}</p></div>" for n, a, b in angka) + "</dl></section>")
        berkas = ic.ROOT / "hasil" / "ringkasan_metrik.csv"
        if berkas.exists():
            nilai = pd.read_csv(berkas, index_col=0)["MAP@10"].sort_values(ascending=False)
            palang = "".join(f'<li style="--v:{v};--line:var(--{WARNA[m]})"><span>{m}</span><i></i><b>{koma(v)}</b></li>' for m, v in nilai.items())
            st.html(f'<section class="tepat"><div><h2>{nilai.index[0].split(" (")[0]} paling tepat</h2>'
                    f"<p>MAP@10 pada {r['query']} query uji. Makin dekat ke 1, makin baik urutan hasilnya.</p></div><ul>{palang}</ul></section>")
        st.html('<p class="kredit">Foto dari Wikimedia Commons, dipotong dan digerakkan: ' + "; ".join(
            f'<a href="https://commons.wikimedia.org/wiki/File:{alamat.rsplit("/", 1)[1]}" target="_blank" rel="noopener">{judul}</a>, {oleh}, {lis}'
            for _, alamat, _, judul, oleh, lis in FOTO.values()) + ".</p>")


def pencarian():
    query = kepala("Hasil pencarian", "Pilih metode untuk melihat bagaimana urutannya berubah.")
    with st.container(horizontal=True, gap="large", key="atur"):
        metode = st.segmented_control("Metode", list(METODE), key="metode", width="content") or "Semantic Search"
        top_k = st.segmented_control("Jumlah hasil", [5, 10, 15, 20], key="jumlah", width="content") or 5
    st.caption(METODE[metode])

    if not query.strip():
        st.html('<p class="kosong">Tulis query di atas, atau pilih salah satu contoh.</p>')
    else:
        scores = all_scores(query)[metode]
        order = [i for i in ic.ranking(scores)[:top_k] if scores[i] > 0]
        if not order:
            st.warning("Tidak ada berita yang memuat kata pada query. Coba kata lain atau pakai Semantic Search.")
        else:
            snippets = ic.best_passages(sem, query, df["body"].iloc[order].tolist())
            isi = "".join(
                hentian(n, i, scores[i], highlight(snip, query), f"{df['doc_id'][i]}, diambil {df['crawl_date'][i][:10]}")
                for n, (i, snip) in enumerate(zip(order, snippets), 1))
            st.html(f'<ol class="jalur" style="--line:var(--{WARNA[metode]})">{isi}</ol>')
            st.caption("Cuplikan adalah bagian isi berita yang paling dekat dengan query. Angka di kanan adalah skor; "
                       "skalanya berbeda antar metode. Skor tinggi berarti vektornya berdekatan, bukan jaminan dokumen relevan.")


def perbandingan():
    query = kepala("Bandingkan metode", "Lima hasil teratas dari ketiga metode untuk query yang sama.")
    if not query.strip():
        st.html('<p class="kosong">Tulis query di atas untuk melihat lima hasil teratas ketiga metode berdampingan.</p>')
    else:
        semua = all_scores(query)
        top5 = {m: [i for i in ic.ranking(s)[:5] if s[i] > 0] for m, s in semua.items()}
        for col, (m, urut) in zip(st.columns(3, gap="medium"), top5.items()):
            isi = ""
            for n, i in enumerate(urut, 1):
                lain = [x for x in top5 if x != m and i in top5[x]]
                ket = f"{df['doc_id'][i]}, skor {koma(semua[m][i], 4)}" + (f"<br>Juga di {' dan '.join(lain)}" if lain else "")
                isi += hentian(n, i, semua[m][i], ket=ket)
            col.html(f'<div class="lajur" style="--line:var(--{WARNA[m]})"><h3>{m}</h3>'
                     + (f'<ol class="jalur">{isi}</ol>' if isi else "<p>Tidak ada berita yang memuat kata pada query.</p>") + "</div>")


def evaluasi():
    st.html('<div class="kepala"><h1>Evaluasi</h1><p>Seberapa tepat tiap metode menurut label relevansi pada ground truth.</p></div>')
    hasil = ic.ROOT / "hasil" / "ringkasan_metrik.csv"
    if not hasil.exists():
        st.info("Jalankan notebook terlebih dahulu untuk membuat tabel evaluasi.")
    else:
        rata = pd.read_csv(hasil)
        baris = "".join(
            f'<tr style="--line:var(--{WARNA[r[0]]})"><th scope="row">{r[0]}</th>'
            + "".join(f'<td><div class="batang"><i style="--v:{v}"></i>{koma(v)}</div></td>' for v in r[1:]) + "</tr>"
            for r in rata.values.tolist())
        st.subheader("Rata-rata 15 query uji, K = 10")
        st.html('<div class="gulir"><table class="nilai"><thead><tr><th>Metode</th>'
                + "".join(f"<th>{c}</th>" for c in rata.columns[1:]) + f"</tr></thead><tbody>{baris}</tbody></table></div>")

        ap = pd.read_csv(ic.ROOT / "hasil" / "ap_per_query.csv")
        teks = pd.read_csv(ic.DATA / "queries.csv").set_index("query_id")["query"]
        baris = "".join(
            f'<tr><th scope="row">{r[0]} {html.escape(teks[r[0]])}</th>'
            + "".join(f'<td style="background:color-mix(in srgb, #f0a868 {4 + 96 * v:.0f}%, #17262e);color:{"#1c1206" if v > .5 else "#f3ede2"}">{koma(v, 2)}</td>'
                      for v in r[1:]) + "</tr>"
            for r in ap.values.tolist())
        st.subheader("Average Precision per query")
        st.caption("Makin terang, makin baik urutan hasilnya. Tidak ada metode yang terbaik di semua query.")
        st.html('<div class="gulir"><table class="nilai peta"><thead><tr><th>Query</th>'
                + "".join(f"<th>{c}</th>" for c in ap.columns[1:]) + f"</tr></thead><tbody>{baris}</tbody></table></div>")


# Streamlit menghapus isi widget saat berpindah halaman; penugasan ulang ini mempertahankannya.
for kunci, awal in {"query": "", "contoh": None, "metode": "Semantic Search", "jumlah": 5}.items():
    st.session_state[kunci] = st.session_state.get(kunci, awal)

df, bm25, sem = load_engine()
st.html(f'<style>:root {{ --foto: url("{foto("pembuka")}"); }}</style>')
kaca(key="kaca")
hal_cari = st.Page(pencarian, title="Pencarian", url_path="pencarian")
st.navigation([st.Page(beranda, title="Beranda", default=True), hal_cari,
               st.Page(perbandingan, title="Perbandingan", url_path="perbandingan"),
               st.Page(evaluasi, title="Evaluasi", url_path="evaluasi")], position="top").run()
