"""Prototipe pencarian berita transportasi. Jalankan: streamlit run app.py"""
import html
import re

import pandas as pd
import streamlit as st

import ir_core as ic

st.set_page_config(page_title="Pencarian Berita Transportasi", page_icon="🔎", layout="wide")

CONTOH = [
    "potongan harga tiket kapal saat liburan",
    "mahalnya ongkos naik pesawat",
    "penerbangan dibatalkan karena gunung meletus",
    "sejarah perkeretaapian Indonesia",
]
METODE = {
    "Semantic Search": "Cosine similarity antara embedding query dan embedding dokumen.",
    "BM25": "Kecocokan kata setelah stemming; k1 = 1,2 dan b = 0,75.",
    "Hybrid (RRF)": "Gabungan peringkat BM25 dan Semantic Search dengan k = 60.",
}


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


df, bm25, sem = load_engine()

st.title("Pencarian Berita Transportasi")
st.caption(f"{len(df)} artikel ANTARA News hasil crawling Tugas 1 · model {ic.MODEL_NAME}")

tab_cari, tab_banding, tab_eval = st.tabs(["Cari", "Bandingkan metode", "Hasil evaluasi"])

with tab_cari:
    query = st.text_input("Query", key="query", placeholder="Tulis pertanyaan atau topik berita")
    st.pills("Contoh query", CONTOH, key="contoh", on_change=pilih_contoh)
    kiri, kanan = st.columns([2, 1])
    metode = kiri.radio("Metode", list(METODE), horizontal=True)
    top_k = kanan.slider("Jumlah hasil", 5, 20, 5)
    st.caption(METODE[metode])

    if query.strip():
        scores = all_scores(query)[metode]
        order = [i for i in ic.ranking(scores)[:top_k] if scores[i] > 0]
        if not order:
            st.warning("Tidak ada dokumen yang memuat kata pada query. Coba kata lain atau pakai Semantic Search.")
        else:
            snippets = ic.best_passages(sem, query, df["body"].iloc[order].tolist())
            for rank, (i, snip) in enumerate(zip(order, snippets), 1):
                row = df.iloc[i]
                with st.container(border=True):
                    a, b = st.columns([5, 1])
                    a.markdown(f"**{rank}. [{row['title']}]({row['url']})**")
                    a.markdown(highlight(snip, query), unsafe_allow_html=True)
                    a.caption(f"{row['doc_id']} · diambil {row['crawl_date'][:10]}")
                    b.metric("Skor", f"{scores[i]:.4f}")
            st.caption("Cuplikan adalah bagian isi berita yang paling dekat dengan query. Skor antar metode "
                       "berbeda skala. Skor tinggi berarti vektornya berdekatan, bukan jaminan dokumen relevan.")

with tab_banding:
    if not query.strip():
        st.info("Isi query di tab Cari untuk melihat Top-5 ketiga metode berdampingan.")
    else:
        st.write(f"Top-5 untuk query: **{query}**")
        for col, (nama, scores) in zip(st.columns(3), all_scores(query).items()):
            col.subheader(nama)
            for rank, i in enumerate(ic.ranking(scores)[:5], 1):
                if scores[i] > 0:
                    col.markdown(f"{rank}. [{df['title'][i]}]({df['url'][i]})  \n"
                                 f"{df['doc_id'][i]} · skor {scores[i]:.4f}")

with tab_eval:
    hasil = ic.ROOT / "hasil" / "ringkasan_metrik.csv"
    if hasil.exists():
        st.write("Rata-rata 15 query uji, K = 10.")
        st.dataframe(pd.read_csv(hasil), hide_index=True)
        st.write("Average Precision per query")
        st.dataframe(pd.read_csv(ic.ROOT / "hasil" / "ap_per_query.csv"), hide_index=True)
    else:
        st.info("Jalankan notebook terlebih dahulu untuk membuat tabel evaluasi.")
