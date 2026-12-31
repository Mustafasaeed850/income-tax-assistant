"""Search by meaning, on this computer. A question in English, Urdu or Roman Urdu finds the English passage of the law that answers it.

The model is multilingual-e5-small, fine-tuned for this app by training/finetune.py. That script needs PyTorch; the app does not, because
the network is computed here with NumPy. The vectors of the passages are stored, so only the question is read when somebody asks.
"""
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np

from src import retrieval

FOLDER = Path("data/search_model")
HEADS, LONGEST = 12, 256


def available():
    return (FOLDER / "weights.npz").exists()


@lru_cache
def _weights():
    """Stored as whole numbers from -127 to 127 with one scale for each row, which makes the file four times smaller."""
    with np.load(FOLDER / "weights.npz") as f:
        w = {name: f[name] for name in f.files}
    small = {"words": w.pop("words"), "words.scale": w.pop("words.scale")}                # looked up word by word, so it can stay small in memory
    return small | {n: v.astype(np.float32) * w[n + ".scale"] if n + ".scale" in w else v.astype(np.float32) for n, v in w.items() if not n.endswith(".scale")}


@lru_cache
def _tokenizer():
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file(str(FOLDER / "tokenizer.json"))
    return tokenizer.compile() if hasattr(tokenizer, "compile") else tokenizer             # version 1 needs this step, earlier ones do not have it


def _norm(x, w, name):
    x = x - x.mean(-1, keepdims=True)
    return x / np.sqrt((x ** 2).mean(-1, keepdims=True) + 1e-12) * w[name + ".weight"] + w[name + ".bias"]


def embed(text):
    """The meaning of a text as 384 numbers. text starts with "query: " or "passage: ", as the model was trained."""
    w, ids = _weights(), _tokenizer().encode(text).ids
    ids = ids[:LONGEST - 1] + ids[-1:] if len(ids) > LONGEST else ids             # the last one marks the end
    dense = lambda x, name: x @ w[name + ".weight"].T + w[name + ".bias"]
    x = _norm(w["words"][ids].astype(np.float32) * w["words.scale"][ids] + w["places"][:len(ids)], w, "start")
    split = lambda y: y.reshape(len(ids), HEADS, -1).transpose(1, 0, 2)
    layer = 0
    while f"{layer}.q.weight" in w:
        q, k, v = (split(dense(x, f"{layer}.{part}")) for part in "qkv")
        scores = q @ k.transpose(0, 2, 1) / q.shape[-1] ** .5
        scores = np.exp(scores - scores.max(-1, keepdims=True))
        seen = (scores / scores.sum(-1, keepdims=True) @ v).transpose(1, 0, 2).reshape(len(ids), -1)
        x = _norm(x + dense(seen, f"{layer}.o"), w, f"{layer}.n1")
        h = dense(x, f"{layer}.up")
        h = .5 * h * (1 + np.tanh((2 / np.pi) ** .5 * (h + .044715 * h ** 3)))                                 # GELU
        x = _norm(x + dense(h, f"{layer}.down"), w, f"{layer}.n2")
        layer += 1
    mean = x.mean(0)
    return mean / np.linalg.norm(mean)


def _sign(text):
    return zlib.crc32(text.encode())


@lru_cache(maxsize=2)
def _passages(chunks_file):
    """One row for each chunk. A passage that a newer Ordinance changed has no stored vector, so it is read now (about 0.1 seconds each)."""
    with np.load(FOLDER / "passages.npz") as f:
        stored = dict(zip(f["signs"].tolist(), f["vectors"].astype(np.float32)))
    return np.array([stored[s] if (s := _sign(c["text"])) in stored else embed("passage: " + c["text"]) for c in retrieval.load_chunks()])


def search(question, k=retrieval.TOP_K):
    scores = _passages(str(retrieval.CHUNKS_FILE)) @ embed("query: " + question)
    return [retrieval.load_chunks()[i] for i in np.argsort(-scores)[:k]]
