# Progress

Where I am *inside* the current step. The step number itself lives at the top
of `../docs/design.md`; update both when a step is finished.

Last synced commit: (none yet; run `/kb-sync`)

## Current step: 6, Improve retrieval (chunking, hybrid keyword + vector, reranker), measured

**Goal:** cut the 13 retrieval misses from the Step 5 baseline (F1 0.45, hit@5 63%), changing one thing at a time and re-running `eval/qasper.py` after each change.

**Done so far:** nothing yet.

**Next action:**
- Review the pipeline before starting (Phase A: fetch → chunk → embed → save; Phase B: embed question → search → prompt → Llama); dashboard "Pipeline & repo map" shows it live

**Open questions:**
- Some retrieval misses may be false (evidence longer than one chunk can't match as one substring): check before trusting hit@k changes
- BERT 1810.04805 "What are the two pre-training tasks?" is the Step 6 test case (MLM chunk not retrieved)

## Finished: Step 5d, Docker: containerize the API ✅ (2026-12-03)

Files: `Dockerfile`, `.dockerignore` (repo root). Build: `docker build -t paper-companion-api .`; run: `docker run --rm -p 8002:8000 -v "$PWD/data:/app/data" paper-companion-api`.
- Docker Desktop via Homebrew, memory capped at 3 GB; `hello-world` pulled the `arm64v8` image
- `python:3.12-slim` + uv; dependencies layer first (`uv sync --frozen --no-dev --no-install-project`, 86 s), then `src` (2 s), then bge-small baked in (44 s)
- `LLM_URL=http://host.docker.internal:8080/...`: llama-server stays on the Mac (no M1 GPU inside Docker)
- `/health` and `/ask` worked from the container: same answer and sources as on the Mac; scores differ in the 7th decimal (Linux CPU vs macOS rounding), ranking identical
- README: "Run with Docker" section

**Gotchas hit:**
- Port 8000 is the harness dashboard (`harness/site/server.py`), which was also why `fastapi dev` failed in 5b
- The Dockerfile must be named exactly `Dockerfile` (no extension)
- `datasets` is still a main dependency, so it ships in the image (decision #20 says eval shouldn't)

## Finished: Step 5, the v1 milestone ✅

All four "v1 is done when" points in `docs/design.md` §1 are met (answers with section citations, "I do not know" when the answer isn't there, local Llama 3.2 3B, a measured QASPER score), and 5b–5d made it a runnable, tested, documented, containerized service.

## Finished: Step 5c, README + a few tests ✅ (2026-12-03)

- `uv add --dev pytest`; `uv run pytest` → 7 passed, ~8 s (mostly importing torch/sentence-transformers)
- `tests/test_chunking.py` (4): one chunk for short text, count and size, neighbours share the overlap, no word lost (size 5, overlap 2 on 10 words)
- `tests/test_api.py` (3, FastAPI `TestClient`, no server/LLM/internet): `/health` 200, `/ask` unknown paper 404, missing `question` 422
- `README.md`: what it is, pipeline, results (baseline + error analysis), demo with curl, how to run, limitations, roadmap

**Gotchas hit:**
- Test file first landed in `src/paper_companion/api/tests/` → moved to root `tests/` (design §5); `rmdir` failed because of `__pycache__/` → `rm -r`
- 5 `DeprecationWarning`s about SWIG come from PyMuPDF (imported via `api/main.py` → `ingest/arxiv.py`): harmless
- README with nested code fences broke the chat box → inner code indented by 4 spaces instead

## Finished: Step 5b, REST API with FastAPI ✅ (2026-12-03)

Module: `src/paper_companion/api/main.py`. Run: `uv run fastapi dev src/paper_companion/api/main.py --port 8001`.
- `GET /health` → `{"status": "ok"}`
- `POST /papers {arxiv_id}` → fetch → chunk + embed → save index; 201 Created; 404 if arXiv has neither HTML nor PDF, 502 if arXiv unreachable. BERT 1810.04805 → html, 7 sections, 39 chunks
- `POST /ask {arxiv_id, question, k=3}` → `{answer, sources[section, chunk, score]}`; 404 if no index, 503 if llama-server is down; 422 automatic on a bad request body
- Pydantic models define request/response shapes; `/docs` page generated automatically
- `/ask` uses `answer()`'s default `temperature=0`, so answers repeat run to run (near-ties aside)

**Gotchas hit:**
- `[Errno 48] Address already in use` on port 8000 (another server, probably `http.server`) → `--port 8001`
- `uv run` must be run from the repo root to find the project

**Step 6 test case (BERT 1810.04805, "What are the two pre-training tasks?"):** retrieval miss: no top-3 chunk mentions "masked" (MLM), one mentions "next sentence" (NSP). Llama got NSP, filled the 2nd slot with "unidirectional language models", and invented the citation `[3 BERT C.2]`. Causes: subsections merged into one big `3 BERT` section; nothing checks citations against retrieved sections

## Finished: Step 5, Evaluation v1 on a QASPER subset ✅ (2026-12-03)

Script: `eval/qasper.py` (repo root, decision #20) → `uv run python eval/qasper.py --papers 20`. Notebook: `06_Qasper.ipynb`. Smoke test on 2 papers matched the notebook exactly (7 questions, 6 ok, 1 generation miss).

**Plan change (2026-11-30, decision #17):** keep this step small, then 5b API → 5c README + tests → 5d Docker.

**What we did** (in `notebooks/06_Qasper.ipynb`):
- Loaded QASPER validation (281 papers); looked at one answer's fields (`extractive_spans`, `evidence`, …)
- Answer types for the first answer of each question (1005 questions): extractive 530, abstractive 264, yes/no 116, unanswerable 95
- `qasper_to_paper()` turns a QASPER paper into our `paper` format → `build_index()`: 1912.01214 → 18 sections, 30 chunks
- Retrieval, 20 papers / 49 questions with evidence: hit@1 16%, hit@3 41%, hit@5 63%
- Answers (Llama, k=5), 5 papers / 14 questions, scored with token F1 (best over annotators):
  - Default prompt: F1 0.32, recall 0.58 → Llama often *found* the gold answer but padded it with words (recall 1.00, F1 0.17–0.22)
  - Short-answer `FORMAT_RULE` (patched in the notebook only, decision #19): F1 0.56, then 0.44 on a rerun with the same setup → answers change run to run (server default temperature 0.8)
- Error analysis (short format, 5 papers): 7 ok, **0 retrieval misses**, 3 generation misses (made-up language pairs; "1.6 million" for Reddit topics; "I do not know" when the answer was "No"), 2 unanswerable questions answered anyway instead of "I do not know", 1 answer only in a table (`qasper_to_paper` skips `figures_and_tables`), 1 metric miss (right names vs gold `BIBREF19`)
- Lesson: on these papers the 3B model is the bottleneck, not retrieval; 14 questions is too few to trust one score
- `answer()` now sends `temperature` (default 0, decision #18); one self-contained labelling cell at the bottom of the notebook (no earlier cells needed)
- **Baseline (20 papers, 55 questions, temperature 0, short `FORMAT_RULE`, k=5):** mean F1 0.45, recall 0.43; ok 26, retrieval miss 13, generation miss 12, unanswerable answered 3, table evidence 1. Saved in `data/eval/step5_baseline.json`
- Lesson: at 55 questions, retrieval misses ≈ generation misses (5 papers showed 0 retrieval misses); some retrieval misses may be false (evidence longer than one chunk can never match as one substring). Recall < F1 now: short answers are sometimes too short

**Gotchas hit:**
- `ConnectError: Connection refused` → llama-server wasn't running (start it in its own terminal)
- After a kernel restart the `FORMAT_RULE` patch is gone; keep the patch in the same cell as the run
- 5 `HTTPStatusError`s at the end of the 20-paper run; the same questions passed on retry → transient server error. `eval/qasper.py` now logs the status code

## Finished: Step 4, Answer with Llama 3.2 3B via a llama.cpp server, with citations ✅ (2026-11-14)

Module: `src/paper_companion/generate/answer.py` → `answer(question, arxiv_id)`. Notebook: `05_answer.ipynb`.
- llama.cpp via Homebrew; `llama-server -hf bartowski/Llama-3.2-3B-Instruct-GGUF:Q4_K_M -c 4096 --port 8080` (decisions #12, #13)
- Without context: "unable to verify" (no hallucination, but useless) → with the abstract pasted in: correct answer
- Prompt lessons: question must match the context (paper ID → "I do not know"); format rule goes last; a refusal invented "[Context]"; the format example was copied word for word → neutral example
- "How many layers does the encoder have?" → "N = 6 … [3 Model Architecture]"; image-classification question → "I do not know."
- Speed: ~80–95 tok/s reading the prompt, ~10–13 tok/s writing; prefix caching reused up to 151 tokens
- Citations are section-level only (all 3 hits from one section)

## Finished: Step 3, Chunk, embed, vector search (without frameworks) ✅ (2026-11-12)

Modules: `src/paper_companion/index/vectors.py` (chunk, embed, save/load) and `src/paper_companion/retrieve/search.py` (`search()`). Notebook: `04_chunk_embed.ipynb`. Index saved in `data/index/`.
- 1706.03762 → 29 chunks (200 words, 40 overlap, per section; decision #9) → vectors `[29, 384]` with bge-small (decision #8)
- "What are end-to-end memory networks based on?": right chunk (Background #1) ranked #3 without the prefix, #1 with bge's query prefix (decision #10); scores bunch together (~0.68–0.73), so rank matters, not score
- "How many layers does the encoder have?": answer (`$N=6$`) in the #1 chunk
- Lessons: dilution (one answer sentence in a 200-word chunk), top-k, one question is an anecdote → measure in Step 5

## Finished: Step 2, Fetch an arXiv paper and split it by section ✅ (2026-11-11)

Module: `src/paper_companion/ingest/arxiv.py` → `fetch_paper(arxiv_id)` (HTML first, PDF fallback). Notebooks: `02_ingest.ipynb`, `03_testing.ipynb`.
- HTML page ~490k chars, mostly markup; LaTeXML tags make sections easy to find
- Cleaning: removed figure captions and repeated titles, squeezed whitespace (decision #5)
- Tested on 2410.22360 (arxivDIGESTables) and 1706.03762 (Attention Is All You Need)
- Math was duplicated (visual + LaTeX) → kept once as LaTeX (decision #4); empty sections skipped
- Abstract included; references and appendices skipped for now (decision #6)
- PDF fallback with PyMuPDF, split by page (decision #7); PDF text readable but loses headings, subscripts and has line-break noise
- First paper saved to `data/papers/2410.22360.json`; `data/` is gitignored

## Finished: Step 1, Tokens and transformers by hand ✅ (2026-11-11)

All in `notebooks/01_tokens.ipynb`, with SmolLM2-135M (decision #3):
- Tokenizer: "Paper Companion reads arXiv papers." → 6 tokens; "Ibraheem uses tokenization." → 8 (rare name split into 4 pieces)
- Logits: shape `[1, 5, 49152]` = sentences × tokens × vocabulary; top next token after "The capital of France is" = `' the'` (26%), `' Paris'` 8%
- Greedy loop (25 tokens) fell into a repetition loop ("department of department of…")
- Sampling with temperature breaks loops; results change run to run
- `model.generate()` matched the loop until a near-tie; with `use_cache=False` it matched exactly (KV cache rounding)

**Open questions:**
- PDF fallback is basic (PyMuPDF, split by page); compare better parsers in Step 7

---

## Log

Newest first. One line per session: date, what I tried, what I learned.

| Date | Step | What I did | What I learned |
|---|---|---|---|
| 2026-12-03 | 5d ✅ | Merged GitHub README edits; built the dashboard pipeline/repo map; Dockerfile for the API, ran it with the LLM on the host | Image vs container, layers and caching, port mapping, volumes, host.docker.internal; pull before pushing after editing on GitHub |
| 2026-12-03 | 5c ✅ | pytest tests for chunking + API (TestClient); wrote the README | Tests pin down behaviour so later changes can't silently break it; tests live next to `src/`, not in it; a README shows score + limitations honestly |
| 2026-12-03 | 5 ✅, 5b ✅ | Moved eval into `eval/qasper.py` (smoke test matched notebook); built FastAPI `/health`, `/papers`, `/ask`; diagnosed a wrong BERT answer | Eval code belongs next to `src/`, not in it; endpoints + Pydantic models + status codes; the API made a retrieval miss visible (MLM never retrieved) |
| 2026-12-03 | 5 | Added temperature=0 to `answer()`; ran labelling on 20 papers (55 questions); re-ran 5 server errors | Baseline F1 0.45; retrieval misses ≈ generation misses at scale; small samples hide whole failure types |
| 2026-12-01 | 5 | QASPER → our format; hit@k on 20 papers; Llama answers scored with token F1; short-answer prompt; labelled each failure (retrieval / generation / unanswerable / table) | Padding lowers precision, not recall; one score on 14 questions swings (0.56 vs 0.44) → temperature 0 + more questions; retrieval wasn't the bottleneck on 5 papers, the 3B model was |
| 2026-11-14 | 4 ✅ | Installed llama.cpp, served Llama 3.2 3B Q4, did RAG by hand with curl, then in Python, moved it into `generate/answer.py` | Server + OpenAI API; system vs user message; grounding; prompt order matters; example leakage; prefix caching |
| 2026-11-12 | 3 ✅ | Chunked a paper, embedded with bge-small, searched by cosine similarity, tried the query prefix, moved it into `index/` + `retrieve/` | Chunks & overlap; embeddings = one fixed-size vector per chunk; dot product of normalized vectors; rank over score; kernel restarts wipe variables |
| 2026-11-11 | 2 ✅ | Fetched arXiv HTML, split by section, cleaned text, tested a 2nd paper, moved code into `ingest/arxiv.py`, added PDF fallback | Why HTML beats PDF (structure, LaTeX); parsers leave junk (captions, duplicated math) you must inspect; notebook → module |
| 2026-11-11 | 1 ✅ | Installed transformers + torch; notebook: tokenizer, logits, softmax, greedy + sampling loops, compared with `generate()` | Tokens & subwords; logits → softmax; one token per run, fed back in; greedy repeats, temperature adds randomness; KV cache can flip near-ties. Colab is paid (200 units/month) |
| 2026-10-22 | 0 | Finished the project skeleton (`uv init`) and wrote the design doc | — |
