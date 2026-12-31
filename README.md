# Semantic Search dan Hybrid Search Berita Transportasi

Tugas 3 Temu Kembali Informasi, Kelas C, Kelompok 17: Kelvin Pratama (202310370311382) dan Erwin Dinata (202310370311370).

Sistem mencari 499 berita ANTARA News hasil crawling Tugas 1 dengan TF-IDF/VSM, BM25, Semantic Search (`intfloat/multilingual-e5-small`), dan Hybrid Search (RRF).

## Hasil (15 query, K = 10)

| Metode | Precision | Recall | MRR | MAP |
|---|---|---|---|---|
| TF-IDF/VSM | 0,653 | 0,726 | 1,000 | 0,702 |
| BM25 | 0,687 | 0,771 | 1,000 | 0,760 |
| Semantic Search | 0,633 | 0,694 | 0,913 | 0,698 |
| Hybrid (RRF) | 0,687 | 0,772 | 1,000 | 0,789 |

Uji tambahan: artikel dipecah menjadi potongan 200 kata (tumpang tindih 40) agar tidak terpotong pada 512 token. MAP Semantic Search menjadi 0,719 dan Hybrid Search 0,788. Aplikasi tetap memakai satu vektor per artikel.

## Menjalankan

```
pip install -r requirements.txt
streamlit run app.py
```

Gunakan Python 3.13, termasuk pada Streamlit Cloud. Model (sekitar 470 MB) diunduh otomatis saat pertama kali dijalankan. Untuk notebook, buka `Tugas3_Semantic_Search_Transportasi.ipynb` dan jalankan semua sel. Di Colab, unggah juga folder `data/`.

## Isi folder

| Berkas | Isi |
|---|---|
| `Tugas3_Semantic_Search_Transportasi.ipynb` | Embedding, pencarian, perbandingan, dan evaluasi |
| `app.py` | Prototipe Streamlit |
| `gaya.css`, `tampilan/`, `.streamlit/config.toml` | Tampilan aplikasi; `tampilan/` berisi layar pembuka dan pilihan topik |
| `ir_core.py` | Fungsi yang dipakai aplikasi (isinya sama dengan sel notebook) |
| `data/` | Korpus, query, ground truth, token, dan embedding tersimpan |
| `hasil/` | Tabel dan grafik evaluasi, dibuat oleh notebook |

Foto berasal dari Wikimedia Commons; judul, fotografer, dan lisensinya tertulis di `app.py` dan di bagian bawah Beranda.

Hapus `data/embeddings_*.npy` atau `data/tokens.json` jika korpus berubah agar dihitung ulang.
