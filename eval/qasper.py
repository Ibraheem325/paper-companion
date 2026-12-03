"""Step 5 eval: retrieval (hit rank) + answer quality (token F1) on QASPER."""

import argparse
import json
import re
import string
from collections import Counter
from pathlib import Path

import httpx
from datasets import load_dataset

import paper_companion.generate.answer as ans_mod
from paper_companion.index.vectors import build_index, save_index
from paper_companion.retrieve.search import search

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "eval"

SHORT_RULE = (
    "Answer in as few words as possible: a name, number, short phrase, or Yes/No. "
    "Then give its section in brackets, copied exactly from the context, "
    "for example: 500 images [2 Data Collection]. "
    "If the context does not contain the answer, reply only: I do not know."
)


def qasper_to_paper(ex):
    sections = [{"title": "Abstract", "text": ex["abstract"]}]
    ft = ex["full_text"]
    for name, paras in zip(ft["section_name"], ft["paragraphs"]):
        text = " ".join(p for p in paras if p)
        if text.strip():
            sections.append({"title": name or "Untitled", "text": text})
    return {"arxiv_id": ex["id"], "sections": sections}


def norm(t):
    return " ".join(t.split())


def evidence(a):
    return [norm(e) for e in a["highlighted_evidence"] if e.strip() and not e.startswith("FLOAT SELECTED")]


def first_hit_rank(q, ev, chunks, vectors, k=5):
    for rank, c in enumerate(search(q, chunks, vectors, k=k), start=1):
        if any(e in norm(c["text"]) for e in ev):
            return rank
    return None


def gold_text(a):
    if a["unanswerable"]:
        return "UNANSWERABLE"
    if a["yes_no"] is not None:
        return "Yes" if a["yes_no"] else "No"
    return "; ".join(a["extractive_spans"]) or a["free_form_answer"]


def normalize(t):
    t = "".join(ch for ch in t.lower() if ch not in string.punctuation)
    return re.sub(r"\b(a|an|the)\b", " ", t).split()


def token_f1(pred, gold):
    p, g = normalize(pred), normalize(gold)
    common = sum((Counter(p) & Counter(g)).values())
    if common == 0:
        return 0.0, 0.0
    prec, rec = common / len(p), common / len(g)
    return 2 * prec * rec / (prec + rec), rec


def clean_pred(pred):
    if pred.strip().lower().startswith("i do not know"):
        return "UNANSWERABLE"
    return re.sub(r"\[[^\]]*\]", " ", pred)


def label(pred, f1, a0, ev, rank):
    if pred.startswith("ERROR"):
        return "server error"
    if f1 >= 0.5:
        return "ok"
    if a0["unanswerable"]:
        return "unanswerable answered"
    if not ev:
        return "table evidence"
    if rank is None:
        return "retrieval miss"
    return "generation miss"


def ask(q, paper_id, k):
    try:
        pred, _ = ans_mod.answer(q, paper_id, k=k, temperature=0.0)
    except httpx.HTTPStatusError as e:
        pred = f"ERROR: HTTP {e.response.status_code}"
    except httpx.HTTPError as e:
        pred = f"ERROR: {type(e).__name__}"
    return pred


def run(n_papers=20, k=5):
    ans_mod.FORMAT_RULE = SHORT_RULE
    ds = load_dataset("allenai/qasper", split="validation", revision="refs/convert/parquet")
    results = []
    for i, ex in enumerate(ds.select(range(n_papers)), start=1):
        chunks, vectors = build_index(qasper_to_paper(ex))
        save_index(ex["id"], chunks, vectors)
        print(f"\n=== paper {i}/{n_papers}: {ex['id']} ===")
        for q, ans in zip(ex["qas"]["question"], ex["qas"]["answers"]):
            a0 = ans["answer"][0]
            ev = evidence(a0)
            rank = first_hit_rank(q, ev, chunks, vectors, k=k) if ev else None
            pred = ask(q, ex["id"], k)
            f1, rec = max(token_f1(clean_pred(pred), gold_text(a)) for a in ans["answer"])
            cause = label(pred, f1, a0, ev, rank)
            results.append({"paper": ex["id"], "q": q, "gold": gold_text(a0), "pred": pred,
                            "f1": f1, "recall": rec, "rank": rank, "cause": cause})
            print(f"{cause:<22} F1 {f1:.2f}  rank {rank}  {q}")
    return results


def summarize(results):
    n = len(results)
    print(f"\nquestions: {n}")
    print(f"mean F1: {sum(r['f1'] for r in results)/n:.2f}   "
          f"mean recall: {sum(r['recall'] for r in results)/n:.2f}")
    print(Counter(r["cause"] for r in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--papers", type=int, default=20)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--out", default="qasper_results.json")
    args = parser.parse_args()

    results = run(args.papers, args.k)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / args.out
    out.write_text(json.dumps(results, indent=2))
    summarize(results)
    print(f"saved → {out}")