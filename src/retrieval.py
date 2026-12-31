"""Hybrid search over the FBR chunks: BM25 keywords + embeddings, merged by reciprocal rank fusion.

BM25 works without an API key. The vector index needs OPENAI_API_KEY; build it once with:
    python -m src.retrieval
"""
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock

from rank_bm25 import BM25Okapi

CHUNKS_FILE = Path("data/processed/chunks.jsonl")
CHROMA_DIR = "chroma_db"
EMBED_MODEL = "text-embedding-3-small"
TOP_K = 8
POOL = 20          # hits taken from each search before merging
RRF_C = 60         # standard reciprocal rank fusion constant


@lru_cache
def load_chunks():
    with open(CHUNKS_FILE, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def tokenize(text):
    return re.findall(r"[a-z0-9]+(?:[.,]\d+)*", text.lower())


@lru_cache
def _bm25():
    return BM25Okapi([tokenize(c["text"]) for c in load_chunks()])


def search_bm25(query, k=TOP_K):
    scores = _bm25().get_scores(tokenize(query))
    order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
    return [load_chunks()[i] for i in order if scores[i] > 0]


_opening = Lock()


def vector_store():
    with _opening:                      # Chroma fails if two threads open the same folder at once
        return _open_store(CHROMA_DIR)


@lru_cache
def _open_store(folder):
    from langchain_chroma import Chroma
    from langchain_openai import OpenAIEmbeddings
    return Chroma(collection_name="fbr_income_tax", embedding_function=OpenAIEmbeddings(model=EMBED_MODEL),
                  persist_directory=folder, collection_metadata={"hnsw:space": "cosine"})


def use(chunks_file, chroma_dir):
    """Search another set of documents from now on (see src/updates.py)."""
    global CHUNKS_FILE, CHROMA_DIR
    CHUNKS_FILE, CHROMA_DIR = chunks_file, chroma_dir
    load_chunks.cache_clear()
    _bm25.cache_clear()


def build_vector_index(chunks=None, store=None):
    """Embed the chunks. Does nothing if the stored index already matches chunks.jsonl."""
    chunks, store = chunks or load_chunks(), store or vector_store()
    stored = store.get()
    if dict(zip(stored["ids"], stored["documents"])) == {c["chunk_id"]: c["text"] for c in chunks}:
        return 0
    if stored["ids"]:
        store.reset_collection()
    for i in range(0, len(chunks), 500):
        batch = chunks[i:i + 500]
        store.add_texts([c["text"] for c in batch], ids=[c["chunk_id"] for c in batch])
    return len(chunks)


def search_vector(query, k=TOP_K):
    by_id = {c["chunk_id"]: c for c in load_chunks()}
    return [by_id[d.id] for d in vector_store().similarity_search(query, k=k)]


def merge(*rankings, k=TOP_K):
    """Reciprocal rank fusion of ranked chunk lists."""
    scores, by_id = {}, {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, 1):
            by_id[chunk["chunk_id"]] = chunk
            scores[chunk["chunk_id"]] = scores.get(chunk["chunk_id"], 0) + 1 / (RRF_C + rank)
    return [by_id[i] for i in sorted(scores, key=lambda i: -scores[i])[:k]]


def search(*queries, k=TOP_K):
    """Hybrid search. The two best passages for each query come first, so that a query about one part of the question is not outvoted."""
    hits = {q: [find(q, POOL) for find in (search_bm25, search_vector)] for q in queries}
    best = [c for q in hits for c in merge(*hits[q], k=2)]
    rest = merge(*(ranking for q in hits for ranking in hits[q]), k=k)
    return list({c["chunk_id"]: c for c in best + rest}.values())[:k]


def with_neighbours(chunks):
    """Add the pieces just before and after each chunk in the same section: the answer to a question is often split over two."""
    everything = load_chunks()
    place = {c["chunk_id"]: i for i, c in enumerate(everything)}
    near = [everything[j] for c in chunks for j in (place[c["chunk_id"]] - 1, place[c["chunk_id"]] + 1)
            if 0 <= j < len(everything) and (everything[j]["doc_id"], everything[j]["section"]) == (c["doc_id"], c["section"])]
    return list({c["chunk_id"]: c for c in chunks + near}.values())


if __name__ == "__main__":
    if not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit("Set OPENAI_API_KEY first. Keyword search (search_bm25) works without it.")
    n = build_vector_index()
    print(f"Embedded {n} chunks" if n else "Index already up to date")
