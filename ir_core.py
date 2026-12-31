"""Inti sistem temu kembali Tugas 3: TF-IDF/VSM, BM25, Semantic Search, dan Hybrid (RRF).

Modul ini dipakai bersama oleh notebook dan aplikasi Streamlit sehingga hasil keduanya sama.
"""
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

# Model publik: abaikan token Hugging Face lama yang mungkin tersimpan di komputer.
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

MODEL_NAME = "intfloat/multilingual-e5-small"
K1, B = 1.2, 0.75      # parameter BM25, sama dengan nilai awal pada Tugas 2
RRF_K = 60             # konstanta RRF (Cormack dkk., 2009)

# Stopword: kata tugas umum, ditambah kata kerja kutipan berita (kata, ujar, tutur, ucap).
STOPWORDS = set("""
ada adalah agar akan antara apa apabila atas atau bagi bagaimana bahwa baik banyak beberapa belum
bisa bukan dalam dan dapat dari dengan di dia guna hal hanya harus hingga ia ini itu jadi jika juga
kami karena kata ke kepada ketika kita lagi lain lalu lebih maka masih mereka namun oleh pada para
per pun saat saja sampai sangat saya sebagai sebuah secara sedang sehingga sejak sekitar selain
selama seluruh semua seperti serta setelah setiap suatu sudah supaya tak telah tentang terhadap
tersebut tetapi tidak untuk yaitu yakni yang ujar tutur ucap
""".split())


def load_docs(path=DATA / "dataset_transportasi_artikel.csv"):
    """Baca korpus Tugas 1, buang baris kosong/duplikat, dan bentuk teks yang diindeks."""
    df = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
    for col in ["title", "content"]:
        df[col] = df[col].str.replace("\u200e", "", regex=False)
        df[col] = df[col].str.replace(r"\s+", " ", regex=True).str.strip()
    df = df[(df["title"] != "") & (df["content"] != "")]
    df = df.drop_duplicates("url").drop_duplicates("content").reset_index(drop=True)
    # Awalan "Kota (ANTARA) -" ada di semua artikel dan tidak membawa informasi topik.
    df["body"] = df["content"].str.replace(r"^.{0,80}?\(ANTARA\)\s*[-–—]\s*", "", regex=True)
    df["text"] = df["title"] + ". " + df["body"]
    return df


# ---------- Prapemrosesan untuk metode klasik ----------
_stemmer = None
_stem_cache = {}


def stem(word):
    global _stemmer
    if word not in _stem_cache:
        if _stemmer is None:
            from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
            _stemmer = StemmerFactory().create_stemmer()
        _stem_cache[word] = _stemmer.stem(word) if word.isalpha() else word
    return _stem_cache[word]


def preprocess(text):
    """Case folding -> tokenisasi -> stopword removal -> stemming Sastrawi."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [stem(w) for w in words if len(w) > 1 and w not in STOPWORDS]


def load_tokens(df, cache=DATA / "tokens.json"):
    """Token korpus; disimpan di berkas karena stemming Sastrawi lambat."""
    if cache.exists():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if list(saved) == df["doc_id"].tolist():
            return list(saved.values())
    tokens = [preprocess(t) for t in df["text"]]
    cache.write_text(json.dumps(dict(zip(df["doc_id"], tokens)), ensure_ascii=False), encoding="utf-8")
    return tokens


# ---------- Metode klasik ----------
class TfidfVSM:
    """Vector Space Model: bobot (1 + ln tf) * idf, vektor dinormalisasi, skor cosine."""

    def __init__(self, tokens):
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.vec = TfidfVectorizer(analyzer=lambda t: t, sublinear_tf=True, norm="l2")
        self.X = self.vec.fit_transform(tokens)

    def scores(self, query):
        return (self.X @ self.vec.transform([preprocess(query)]).T).toarray().ravel()


class BM25:
    """BM25 dengan inverted index: term -> [(indeks dokumen, tf), ...]."""

    def __init__(self, tokens, k1=K1, b=B):
        self.N = len(tokens)
        self.k1, self.b = k1, b
        self.dl = np.array([len(t) for t in tokens], dtype=float)
        self.avgdl = self.dl.mean()
        self.index = defaultdict(list)
        for i, toks in enumerate(tokens):
            for term, tf in Counter(toks).items():
                self.index[term].append((i, tf))

    def idf(self, term):
        df = len(self.index.get(term, ()))
        return np.log(1 + (self.N - df + 0.5) / (df + 0.5))

    def scores(self, query):
        s = np.zeros(self.N)
        for term in preprocess(query):
            idf = self.idf(term)
            for i, tf in self.index.get(term, ()):
                norm = self.k1 * (1 - self.b + self.b * self.dl[i] / self.avgdl)
                s[i] += idf * tf * (self.k1 + 1) / (tf + norm)
        return s


# ---------- Metode modern ----------
class SemanticSearch:
    """Embedding Sentence Transformers; vektor dinormalisasi sehingga dot product = cosine."""

    def __init__(self, texts, model_name=MODEL_NAME, cache=DATA / "embeddings_e5_small.npy"):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name, device="cpu")
        # Model keluarga E5 dilatih dengan awalan "query: " dan "passage: ".
        e5 = "e5" in model_name.lower()
        self.q_prefix, self.p_prefix = ("query: ", "passage: ") if e5 else ("", "")
        self.emb = None
        if cache is not None and Path(cache).exists():
            saved = np.load(cache)
            if len(saved) == len(texts):
                self.emb = saved
        if self.emb is None:
            self.emb = self.encode_passages(texts, progress=True)
            if cache is not None:
                np.save(cache, self.emb)

    def encode_passages(self, texts, progress=False):
        return self.model.encode([self.p_prefix + t for t in texts], batch_size=16,
                                 normalize_embeddings=True, show_progress_bar=progress)

    def encode_query(self, query):
        return self.model.encode(self.q_prefix + query, normalize_embeddings=True)

    def scores(self, query):
        return self.emb @ self.encode_query(query)


def ranking(scores):
    """Indeks dokumen terurut dari skor tertinggi (urutan stabil bila skor sama)."""
    return np.argsort(-scores, kind="stable")


def rrf(score_lists, k=RRF_K):
    """Reciprocal Rank Fusion: RRF(d) = jumlah 1 / (k + rank_i(d))."""
    fused = np.zeros(len(score_lists[0]))
    for scores in score_lists:
        rank = np.empty(len(scores))
        rank[ranking(scores)] = np.arange(1, len(scores) + 1)
        fused += 1 / (k + rank)
    return fused


def split_passages(text, size=2):
    """Potong isi berita menjadi cuplikan berisi `size` kalimat."""
    sents = [s for s in re.split(r"(?<=[.!?])[\"”]?\s+(?=[\"“A-Z0-9])", text) if len(s) > 20]
    return [" ".join(sents[i:i + size]) for i in range(0, len(sents), size)] or [text[:300]]


def best_passages(sem, query, bodies):
    """Cuplikan tiap dokumen yang embedding-nya paling dekat dengan query."""
    parts = [split_passages(b) for b in bodies]
    sims = sem.encode_passages([p for ps in parts for p in ps]) @ sem.encode_query(query)
    out, start = [], 0
    for ps in parts:
        out.append(ps[int(sims[start:start + len(ps)].argmax())])
        start += len(ps)
    return out

# ---------- Evaluasi ----------
def evaluate(ranked_ids, relevant, k=10):
    """Precision@K, Recall@K, RR@K, dan AP@K untuk satu query."""
    hits = [d in relevant for d in ranked_ids[:k]]
    prec = [sum(hits[:i + 1]) / (i + 1) for i in range(len(hits))]
    return {
        "P": sum(hits) / k,
        "R": sum(hits) / len(relevant),
        "RR": next((1 / (i + 1) for i, h in enumerate(hits) if h), 0.0),
        "AP": sum(p for p, h in zip(prec, hits) if h) / min(len(relevant), k),
    }
