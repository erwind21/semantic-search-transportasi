"""Prototipe pencarian berita transportasi. Jalankan: streamlit run app.py"""
import base64
import html
import re

import pandas as pd
import streamlit as st

import ir_core as ic

st.set_page_config(page_title="Pencarian Berita Transportasi", page_icon=":material/signpost:", layout="wide")
st.html(ic.ROOT / "gaya.css")

CONTOH = {
    "potongan harga tiket kapal saat liburan": "directions_boat",
    "mahalnya ongkos naik pesawat": "flight",
    "penerbangan dibatalkan karena gunung meletus": "volcano",
    "sejarah perkeretaapian Indonesia": "train",
}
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


def pilih_contoh():
    if st.session_state.contoh:
        st.session_state.query = st.session_state.contoh


def lepas_contoh():
    """Hapus tanda pada contoh bila pengguna mencari query lain."""
    if st.session_state.query != st.session_state.get("contoh"):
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


df, bm25, sem = load_engine()

jalan = base64.b64encode((ic.ROOT / "jalan.svg").read_bytes()).decode()
st.html(f"""
<div class="rambu"><div class="rambu-isi">
  <div><h1>Pencarian Berita Transportasi</h1>
  <p>Cari di {len(df)} berita ANTARA News menurut makna, kata, atau gabungan keduanya.</p></div>
  <div class="peta-jalan"><img src="data:image/svg+xml;base64,{jalan}" alt="Jalur Semantic Search dan BM25 menyatu menjadi Hybrid">
  <span>Semantic Search</span><span>BM25</span><span>Hybrid</span></div>
</div></div>""")

with st.container(key="cari"):
    with st.form("form_cari", border=False):
        a, b = st.columns([5, 1.15], vertical_alignment="bottom")
        query = a.text_input("Berita apa yang Anda cari?", key="query", placeholder="Misalnya: diskon tiket kapal waktu libur")
        b.form_submit_button("Cari berita", icon=":material/arrow_forward:", icon_position="right", width="stretch",
                             on_click=lepas_contoh)
st.pills("Contoh pencarian", list(CONTOH), key="contoh", on_change=pilih_contoh, width="stretch",
         format_func=lambda q: f":material/{CONTOH[q]}: {q}")

tab_cari, tab_banding, tab_eval = st.tabs(["Hasil", "Bandingkan metode", "Evaluasi"])

with tab_cari:
    kiri, kanan = st.columns([2, 1], gap="large")
    metode = kiri.segmented_control("Metode", list(METODE), default="Semantic Search", key="metode") or "Semantic Search"
    top_k = kanan.segmented_control("Jumlah hasil", [5, 10, 15, 20], default=5, key="jumlah") or 5
    kiri.caption(METODE[metode])

    if not query.strip():
        st.html('<p class="kosong">Tulis query atau pilih salah satu contoh di atas.</p>')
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

with tab_banding:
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

with tab_eval:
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
            + "".join(f'<td style="background:color-mix(in srgb, #1746a2 {6 + 94 * v:.0f}%, #fff);color:{"#fff" if v > .64 else "#1a2333"}">{koma(v, 2)}</td>'
                      for v in r[1:]) + "</tr>"
            for r in ap.values.tolist())
        st.subheader("Average Precision per query")
        st.caption("Makin gelap, makin baik urutan hasilnya. Tidak ada metode yang terbaik di semua query.")
        st.html('<div class="gulir"><table class="nilai peta"><thead><tr><th>Query</th>'
                + "".join(f"<th>{c}</th>" for c in ap.columns[1:]) + f"</tr></thead><tbody>{baris}</tbody></table></div>")
