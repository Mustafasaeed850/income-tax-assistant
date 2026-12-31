"""Fine-tunes multilingual-e5-small to find the passage of Pakistan's tax law that answers a question in English, Urdu or Roman Urdu.

Needs PyTorch, tokenizers and huggingface_hub. The app itself needs no PyTorch: src/search_model.py computes the same network with NumPy.
    python -m training.data                   collects what it learns from (with the app's own Python)
    python -m training.finetune prepare       cuts the vocabulary to these three languages
    python -m training.finetune train         trains it on the processor of a laptop (about 20 minutes)
    python -m training.finetune harder        trains it on the passages it still confuses (about 15 minutes); can be repeated
    python -m training.finetune save          writes data/search_model for the app, with the vectors of all passages
    python -m training.finetune compare       scores it before and after on the questions in evaluation/
"""
import json
import random
import re
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from tokenizers import Tokenizer


MODEL = dict(repo_id="intfloat/multilingual-e5-small", revision="614241f622f53c4eeff9890bdc4f31cfecc418b3")
WORK = Path("training/work")                     # not in git
COMMON = 30_000                                  # English pieces of words to keep; every Urdu piece is kept
HEADS, LONGEST = 12, 256                          # as in src/search_model.py
BATCH, LENGTH, TEMPERATURE, RATE = 24, 160, 0.02, 3e-5
torch.set_num_threads(8)


# ---------- The model: BERT with mean pooling ----------

def names(layer):
    start = f"encoder.layer.{layer}."
    return {"q": start + "attention.self.query", "k": start + "attention.self.key", "v": start + "attention.self.value", "o": start + "attention.output.dense",
            "n1": start + "attention.output.LayerNorm", "up": start + "intermediate.dense", "down": start + "output.dense", "n2": start + "output.LayerNorm"}


def read_safetensors(path):
    with open(path, "rb") as f:
        head = json.loads(f.read(int.from_bytes(f.read(8), "little")))
        data = f.read()
    kinds = {"F32": np.float32, "F16": np.float16, "I64": np.int64}
    return {n: torch.from_numpy(np.frombuffer(data, kinds[d["dtype"]], offset=d["data_offsets"][0], count=int(np.prod(d["shape"]))).reshape(d["shape"]).copy())
            for n, d in head.items() if n != "__metadata__"}


def encode(w, tokenizer, texts, length=LENGTH, drop=0.0):
    ids = [e.ids[:length - 1] + [2] if len(e.ids) > length else e.ids for e in tokenizer.encode_batch(texts)]
    longest = max(map(len, ids))
    mask = torch.tensor([[1] * len(i) + [0] * (longest - len(i)) for i in ids], dtype=torch.bool)
    ids = torch.tensor([i + [1] * (longest - len(i)) for i in ids])
    norm = lambda x, n: F.layer_norm(x, (x.shape[-1],), w[n + ".weight"], w[n + ".bias"], 1e-12)
    dense = lambda x, n: F.linear(x, w[n + ".weight"], w[n + ".bias"])
    split = lambda x: x.view(x.shape[0], longest, HEADS, -1).transpose(1, 2)
    x = F.dropout(norm(w["words"][ids] + w["places"][:longest], "start"), drop, drop > 0)
    layer = 0
    while f"{layer}.q.weight" in w:
        q, k, v = (split(dense(x, f"{layer}.{part}")) for part in "qkv")
        seen = F.scaled_dot_product_attention(q, k, v, attn_mask=mask[:, None, None, :]).transpose(1, 2).reshape(x.shape)
        x = norm(x + F.dropout(dense(seen, f"{layer}.o"), drop, drop > 0), f"{layer}.n1")
        x = norm(x + F.dropout(dense(F.gelu(dense(x, f"{layer}.up"), approximate="tanh"), f"{layer}.down"), drop, drop > 0), f"{layer}.n2")
        layer += 1
    return F.normalize((x * mask[..., None]).sum(1) / mask.sum(1, keepdim=True), dim=-1)


def data():
    return json.loads((WORK / "data.json").read_text(encoding="utf-8"))


# ---------- Scores ----------

@torch.no_grad()
def vectors(w, tokenizer, texts, size=32):
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    out = torch.cat([encode(w, tokenizer, [texts[i] for i in order[n:n + size]], LONGEST) for n in range(0, len(texts), size)])
    return out[torch.argsort(torch.tensor(order))]


def score(w, tokenizer, asked, chunks):
    """For each question: is a passage of the right section among the first three, and among the first eight?"""
    best = (vectors(w, tokenizer, ["query: " + q["question"] for q in asked]) @ vectors(w, tokenizer, ["passage: " + c["text"] for c in chunks]).T).topk(8).indices
    hits = [[chunks[i]["section"].startswith(tuple(q["sections"])) for i in row] for q, row in zip(asked, best.tolist())]
    return [any(h[:3]) for h in hits], [any(h) for h in hits]


# ---------- Steps ----------

def prepare():
    from huggingface_hub import hf_hub_download
    WORK.mkdir(parents=True, exist_ok=True)
    settings = json.loads(Path(hf_hub_download(filename="tokenizer.json", **MODEL)).read_text(encoding="utf-8"))
    vocabulary = settings["model"]["vocab"]
    whole = Tokenizer.from_str(json.dumps(settings))
    d = data()
    texts = [c["text"] for c in d["chunks"]] + [t for kind in ("law", "faqs", "titles", "explanations") for row in d[kind] for t in row[:2]]
    texts += [q["question"] for q in d["questions"] + d["held_out"]] + ["query: ", "passage: "]
    keep = {0, 1, 2, 3} | {i for e in whole.encode_batch(texts) for i in e.ids}
    keep |= set([i for i, (piece, _) in enumerate(vocabulary) if piece.replace("▁", "").isascii()][:COMMON])
    keep |= {i for i, (piece, _) in enumerate(vocabulary) if re.search("[\u0600-\u06ff]", piece)}
    keep = sorted(keep - {len(vocabulary) - 1})                                         # the last one is <mask>
    settings["model"]["vocab"] = [vocabulary[i] for i in keep]
    settings["added_tokens"] = settings["added_tokens"][:4]
    (WORK / "tokenizer.json").write_text(json.dumps(settings, ensure_ascii=False), encoding="utf-8")
    raw = read_safetensors(hf_hub_download(filename="model.safetensors", **MODEL))
    w = {"words": raw["embeddings.word_embeddings.weight"][keep], "places": raw["embeddings.position_embeddings.weight"] + raw["embeddings.token_type_embeddings.weight"][0],
         "start.weight": raw["embeddings.LayerNorm.weight"], "start.bias": raw["embeddings.LayerNorm.bias"]}
    for layer in range(12):
        for short, name in names(layer).items():
            for part in ("weight", "bias"):
                w[f"{layer}.{short}.{part}"] = raw[f"{name}.{part}"]
    torch.save(w, WORK / "base.pt")
    print(f"Vocabulary {len(vocabulary):,} -> {len(keep):,}. Numbers in the model: {sum(v.numel() for v in w.values()):,}")
    start = time.time()
    three, _ = score(w, load_tokenizer(), d["held_out"], d["chunks"])
    print(f"Before training: the right section is in the first 3 for {sum(three)} of {len(three)} held-out questions ({time.time() - start:.0f} s)")


def load_tokenizer():
    return Tokenizer.from_file(str(WORK / "tokenizer.json"))


def first_batches(d, rng):
    """Each batch mixes the sources. The passages of the other questions are the wrong answers."""
    while True:
        batch = [(q["question"], rng.choice(d["passages"][q["topic"]]), q["topic"]) for q in rng.sample(d["questions"], 10)]
        yield batch + rng.sample(d["explanations"], 3) + rng.sample(d["titles"], 4) + rng.sample(d["faqs"], 1) + rng.sample(d["law"], BATCH - 18), []


def hard_batches(d, rng, w, tokenizer):
    """The wrong answers are now the passages that the model itself confuses with the right ones."""
    vectors_of = vectors(w, tokenizer, ["passage: " + c["text"] for c in d["chunks"]])
    best = (vectors(w, tokenizer, ["query: " + q["question"] for q in d["questions"]]) @ vectors_of.T).topk(30).indices.tolist()
    for q, row in zip(d["questions"], best):
        q["wrong"] = [i for i in row if not d["chunks"][i]["section"].startswith(tuple(q["sections"]))][:10]
    while True:
        asked = rng.sample(d["questions"], 14)
        batch = [(q["question"], rng.choice(d["passages"][q["topic"]]), q["topic"]) for q in asked]
        wrong = [d["chunks"][i] for i in {rng.choice(q["wrong"]) for q in asked}]
        sections = [tuple(q["sections"]) for q in asked]
        batch += rng.sample(d["explanations"], 4) + rng.sample(d["titles"], 2) + rng.sample(d["law"], 4)
        yield batch, [(c["text"], [i for i, s in enumerate(sections) if c["section"].startswith(s)] + [i for i, row in enumerate(batch) if i >= len(asked) and row[1] == c["text"]]) for c in wrong]


def train(steps=200, hard=False):
    tokenizer, rng, d = load_tokenizer(), random.Random(3), data()
    w = torch.load(WORK / ("tuned.pt" if hard else "base.pt"), weights_only=True)
    torch.manual_seed(3)
    batches = hard_batches(d, rng, w, tokenizer) if hard else first_batches(d, rng)
    batch = next(batches)                                                              # finds the hard passages before the training starts
    moving = {n: v.requires_grad_(True) for n, v in w.items() if n not in ("words", "places")}        # the word vectors stay as they are: few examples, many words
    optimiser = torch.optim.AdamW([{"params": [v for v in moving.values() if v.dim() > 1], "weight_decay": .01}, {"params": [v for v in moving.values() if v.dim() == 1], "weight_decay": 0}], lr=RATE)
    best, start, losses = sum(score(w, tokenizer, d["held_out"], d["chunks"])[0]) if hard else 0, time.time(), []
    for step in range(1, steps + 1):
        pairs, wrong = batch
        for group in optimiser.param_groups:
            group["lr"] = RATE * min(step / 20, (steps - step + 1) / (steps - 19))
        q = encode(w, tokenizer, ["query: " + a for a, _, _ in pairs], 64, .1)
        p = encode(w, tokenizer, ["passage: " + b for _, b, _ in pairs] + ["passage: " + text for text, _ in wrong], LENGTH, .1)
        scores = q @ p.T / TEMPERATURE
        for i, one in enumerate(pairs):                                                # another right answer is not a wrong one
            for j, other in enumerate(pairs):
                if i != j and (one[2] == other[2] or one[1] == other[1]):
                    scores[i, j] = -1e4
        for j, (_, right_for) in enumerate(wrong, len(pairs)):
            scores[right_for, j] = -1e4
        target = torch.arange(len(pairs))
        loss = (F.cross_entropy(scores, target) + F.cross_entropy(scores[:, :len(pairs)].T, target)) / 2
        optimiser.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(moving.values(), 1.0)
        optimiser.step()
        losses.append(loss.item())
        if step % 10 == 0:
            print(f"step {step}  loss {sum(losses[-10:]) / 10:.3f}  {time.time() - start:.0f} s", flush=True)
        if step % 100 == 0 or step == steps:
            right = sum(score(w, tokenizer, d["held_out"], d["chunks"])[0])
            print(f"step {step}  right section in the first 3: {right} of {len(d['held_out'])} held-out questions", flush=True)
            if right > best:
                best = right
                torch.save({n: v.detach().clone() for n, v in w.items()}, WORK / "tuned.pt")
        batch = next(batches)


def harder(steps=150):
    train(steps, hard=True)


def save():
    w, folder = torch.load(WORK / "tuned.pt", weights_only=True), Path("data/search_model")
    folder.mkdir(parents=True, exist_ok=True)
    small = {}
    for name, v in w.items():
        v = v.numpy()
        if v.ndim == 2 and name != "places":
            scale = np.abs(v).max(1, keepdims=True) / 127 + 1e-12
            small |= {name: np.round(v / scale).astype(np.int8), name + ".scale": scale.astype(np.float32)}
        else:
            small[name] = v.astype(np.float16)
    np.savez_compressed(folder / "weights.npz", **small)
    (folder / "tokenizer.json").write_bytes((WORK / "tokenizer.json").read_bytes())
    texts = [c["text"] for c in data()["chunks"]]
    np.savez_compressed(folder / "passages.npz", signs=np.array([zlib.crc32(t.encode()) for t in texts]),
                        vectors=vectors(w, load_tokenizer(), ["passage: " + t for t in texts]).numpy().astype(np.float16))
    print(*(f"{p.name}: {p.stat().st_size / 1e6:.1f} MB" for p in folder.iterdir()))


def compare():
    tokenizer, d, result = load_tokenizer(), data(), {}
    law = [{"question": q, "sections": [section]} for q, _, section in d["law_test"]]       # questions about the Ordinance that were kept out of the training
    for name, file in (("before", "base"), ("after", "tuned")):
        w = torch.load(WORK / f"{file}.pt", weights_only=True)
        three, eight = score(w, tokenizer, law, d["chunks"])
        result[name] = {"the Ordinance": {"questions": len(law), "in the first 3": sum(three), "in the first 8": sum(eight)}}
        three, eight = score(w, tokenizer, d["test"], d["chunks"])
        for language in ("all", "english", "roman_urdu", "urdu"):
            rows = [i for i, q in enumerate(d["test"]) if language in ("all", q["language"])]
            result[name][language] = {"questions": len(rows), "in the first 3": sum(three[i] for i in rows), "in the first 8": sum(eight[i] for i in rows)}
        print(name, result[name])
    Path("evaluation/search_model_results.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    {"prepare": prepare, "train": train, "harder": harder, "save": save, "compare": compare}[sys.argv[1]](*map(int, sys.argv[2:]))
