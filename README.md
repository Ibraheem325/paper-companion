# Paper Companion

**Ask questions about any arXiv paper and get answers grounded in the paper's own text, with a citation to the section each answer came from. It runs fully locally on my 8 GB MacBook Air with Llama 3.2 3B.**

![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![uv](https://img.shields.io/badge/managed%20with-uv-purple)
![Status](https://img.shields.io/badge/status-v1%20done%20(step%205d%2F16)-orange)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

I'm building this to learn the modern LLM stack hands-on: **RAG, Hugging Face transformers, llama.cpp, vLLM, SGLang, LangChain/LangGraph, evaluation, Docker and Kubernetes**. Each part of the app gives me a reason to learn one technology properly. The core pipeline is written **from scratch first**, without frameworks, so I understand every layer before swapping in a framework and measuring the difference.

---

## What works today

~~~text
Paper:    1706.03762 ("Attention Is All You Need")
Question: How many layers does the encoder have?
Answer:   The encoder is composed of a stack of N = 6 identical layers [3 Model Architecture].

Question: (something the paper doesn't cover)
Answer:   I do not know.
~~~
*Real outputs from the local pipeline.*

- **Ingestion:** fetches a paper by arXiv ID, parses the HTML version into clean sections, and falls back to the PDF when no HTML exists.
- **Retrieval:** splits sections into chunks, embeds them, and finds the passages closest in meaning to the question.
- **Grounded generation:** a local Llama 3.2 3B (4-bit, via llama.cpp) answers **only from the retrieved text**, cites the section, and says "I do not know" instead of guessing.
- **REST API:** FastAPI endpoints to add a paper and ask questions, with interactive docs at `/docs`.
- **Evaluation:** a QASPER benchmark script that scores retrieval and answers, and labels each failure by cause.
- **Tests:** pytest tests for chunking and the API that run without an LLM server.

## How it works

~~~mermaid
flowchart LR
    A[arXiv ID] --> B["Ingest<br/>HTML → sections<br/>(PDF fallback)"]
    B --> C["Chunk<br/>200 words, 40 overlap,<br/>never across sections"]
    C --> D["Embed<br/>bge-small-en-v1.5"]
    D --> E[("Index<br/>NumPy + JSON")]
    Q[Question] --> F["Retrieve<br/>top-k cosine similarity"]
    E --> F
    F --> G["Generate<br/>Llama 3.2 3B · llama.cpp<br/>OpenAI-compatible API"]
    G --> H["Answer + [Section] citations"]
~~~

| Stage | Code | What it does |
|---|---|---|
| Ingest | [`ingest/arxiv.py`](src/paper_companion/ingest/arxiv.py) | arXiv HTML → sections with BeautifulSoup; strips figures, keeps each formula once as LaTeX; PyMuPDF page-level fallback |
| Index | [`index/vectors.py`](src/paper_companion/index/vectors.py) | Section-aware chunking; `sentence-transformers` embeddings; saves vectors and chunks per paper |
| Retrieve | [`retrieve/search.py`](src/paper_companion/retrieve/search.py) | Dot product over normalized vectors (cosine similarity), with the model's query-instruction prefix |
| Generate | [`generate/answer.py`](src/paper_companion/generate/answer.py) | Builds a grounded prompt and calls any OpenAI-compatible server through `LLM_URL`, at temperature 0 |
| API | [`api/main.py`](src/paper_companion/api/main.py) | FastAPI: `POST /papers`, `POST /ask`, `GET /health`, with Pydantic request/response models |
| Evaluate | [`eval/qasper.py`](eval/qasper.py) | Hit rank of the gold evidence, token F1 of the answer, and a failure label per question |

## Results

Evaluated on [QASPER](https://huggingface.co/datasets/allenai/qasper) (questions about NLP papers, with gold answers and evidence): first 20 validation papers, 55 questions, k=5, temperature 0.

| Metric | Score |
|---|---|
| Retrieval: hit@1 / hit@3 / hit@5 (49 questions with text evidence) | 16% / 41% / 63% |
| Answer token F1 (mean) | 0.45 |
| Answers with F1 ≥ 0.5 | 26 / 55 |

Error analysis of the 29 weaker answers:

| Cause | Count |
|---|---|
| Retrieval miss: evidence not in the top 5 chunks | 13 |
| Generation miss: evidence retrieved, answer still wrong | 12 |
| Answered a question that has no answer in the paper | 3 |
| Evidence only in a table (tables not indexed yet) | 1 |

Retrieval and generation fail about equally often, so Step 6 (better retrieval) and a stronger model both matter.

## What else I've measured

- **Generation speed on the M1:** about 80–95 tokens/s reading the prompt and 10–13 tokens/s writing, with llama.cpp reusing cached prompt prefixes.
- **The query prefix matters:** on a test question, bge's query instruction moved the correct passage from rank 3 to rank 1.
- **Temperature 0 for evaluation:** with the server's default sampling, the same 14-question run scored F1 0.56 and then 0.44. Greedy decoding makes runs comparable.
- **Answer length vs F1:** padded sentence-style answers scored F1 0.32; a short-answer prompt raised it to 0.56 on the same questions.

## API demo

Add a paper:

~~~bash
curl -X POST http://127.0.0.1:8000/papers -H "Content-Type: application/json" -d '{"arxiv_id": "1810.04805"}'
~~~

~~~json
{"arxiv_id": "1810.04805", "title": "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding", "source": "html", "sections": 7, "chunks": 39}
~~~

Ask a question:

~~~bash
curl -X POST http://127.0.0.1:8000/ask -H "Content-Type: application/json" -d '{"arxiv_id": "1706.03762", "question": "How many layers does the encoder have?"}'
~~~

~~~json
{"answer": "The encoder is composed of a stack of N = 6 identical layers [3 Model Architecture].", "sources": [{"section": "3 Model Architecture", "chunk": 0, "score": 0.748}, ...]}
~~~

Errors return proper status codes: unknown paper → 404, malformed request → 422, LLM server down → 503.

## Run it locally

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), and [llama.cpp](https://github.com/ggml-org/llama.cpp) (`brew install llama.cpp` on macOS).

~~~bash
git clone https://github.com/Ibraheem325/paper-companion.git
cd paper-companion
uv sync

# Terminal 1: start the local LLM (downloads about 2 GB the first time)
llama-server -hf bartowski/Llama-3.2-3B-Instruct-GGUF:Q4_K_M -c 4096 --port 8080

# Terminal 2: start the API, then open http://127.0.0.1:8000/docs
uv run fastapi dev src/paper_companion/api/main.py
~~~

Or from Python:

~~~python
from paper_companion.ingest.arxiv import fetch_paper
from paper_companion.index.vectors import build_index, save_index
from paper_companion.generate.answer import answer

paper = fetch_paper("1706.03762")                 # Attention Is All You Need
save_index(paper["arxiv_id"], *build_index(paper))

text, sources = answer("How many layers does the encoder have?", "1706.03762")
print(text)
~~~

Run the evaluation (about 25 minutes on an M1) and the tests (no LLM server needed):

~~~bash
uv run python eval/qasper.py --papers 20
uv run pytest
~~~

To use a different engine, point `LLM_URL` at any OpenAI-compatible chat endpoint.

## Run with Docker

The API runs in a container; the LLM stays on the host (Docker on macOS can't use the Apple GPU), reached through `host.docker.internal`.

~~~bash
# Terminal 1: the LLM on the host
llama-server -hf bartowski/Llama-3.2-3B-Instruct-GGUF:Q4_K_M -c 4096 --port 8080

# Terminal 2: build and run the API container
docker build -t paper-companion-api .
docker run --rm -p 8000:8000 -v "$PWD/data:/app/data" paper-companion-api
~~~

`-v` shares `data/` so indexed papers persist. To use another LLM server, add `-e LLM_URL=...`.

## Limitations

- Subsections are merged into their parent section, so long sections dilute retrieval: for BERT, the "Masked LM" chunk is not retrieved for "What are the two pre-training tasks?".
- Citations are not checked: the model can cite a section that was not retrieved.
- Tables, figures, references and appendices are not indexed yet.
- The 3B model sometimes answers when it should say "I do not know".

## Roadmap

v1 (a measured score on a QASPER subset) is done. Steps 5b–5d make it a runnable service before the deeper experiments.

| # | Step | Technologies | Status |
|---|---|---|---|
| 0 | Project skeleton | uv, git | ✅ |
| 1 | Tokens, logits and generation by hand | Hugging Face transformers, PyTorch | ✅ |
| 2 | Fetch an arXiv paper and split it by section | httpx, BeautifulSoup, PyMuPDF | ✅ |
| 3 | Chunk, embed and search, without frameworks | sentence-transformers, NumPy | ✅ |
| 4 | Answer with citations from a local LLM | llama.cpp, Llama 3.2 3B | ✅ |
| 5 | **Evaluation v1 on QASPER** (v1 milestone) | HF datasets, retrieval and answer metrics | ✅ |
| 5b | REST API | FastAPI, Pydantic | ✅ |
| 5c | README and tests | pytest | ✅ |
| 5d | Containerize the API | Docker | 🔄 next |
| 6 | Better retrieval: chunking, keyword + vector hybrid, reranker | BM25, cross-encoders | ⬜ |
| 7 | PDF parser comparison, scored against arXiv HTML | PDF parsers | ⬜ |
| 8 | Rebuild the pipeline in LangChain and compare | LangChain | ⬜ |
| 9 | Paper summary cards with structured JSON output | vLLM, constrained decoding | ⬜ |
| 10 | Serving benchmarks: throughput, KV cache, prefix caching | transformers vs vLLM vs SGLang | ⬜ |
| 11 | Answer → verify → retry agent loop | LangGraph | ⬜ |
| 12 | Multi-paper comparison tables, scored on ArxivDIGESTables | Synthesis, evaluation | ⬜ |
| 13 | Related-paper discovery | Semantic Scholar API, SPECTER2 | ⬜ |
| 14 | Containerize the remaining services | Docker | ⬜ |
| 15 | Run on a local cluster | Kubernetes | ⬜ |
| 16 | Optional: fine-tune an embedding model | transformers | ⬜ |

The full plan, hardware constraints and reasoning are in the [design doc](docs/design.md).

## Repository layout

~~~
paper-companion/
├── src/paper_companion/
│   ├── ingest/      # arXiv HTML/PDF → clean sections
│   ├── index/       # chunking, embeddings, save/load
│   ├── retrieve/    # similarity search
│   ├── generate/    # grounded prompting + LLM client
│   └── api/         # FastAPI REST API
├── eval/            # QASPER evaluation script
├── tests/           # pytest tests (chunking, API)
├── notebooks/       # one notebook per step: experiments before code moves into src/
├── docs/design.md   # goals, decisions, build order
└── harness/         # my AI tutor setup for this project (see below)
~~~

## How I work on it

- **Notebook first, then module.** Each step starts as an experiment in [`notebooks/`](notebooks), and only the parts that hold up move into `src/`.
- **Decisions are written down.** Each choice is logged with its reason and the alternatives (see the [design doc](docs/design.md) and the [decisions log](harness/context/decisions.md)).
- **Measure, don't guess.** Every change to retrieval or prompting is checked against the QASPER baseline.
- **An AI tutor built for this repo.** [`harness/`](harness) configures Claude Code as a project tutor: rules, project notes, two custom skills, and a local dashboard with a chat. It explains concepts, reviews my code against the design doc, and tracks progress, but leaves the code to me. See the [harness README](harness/README.md).

## License

[MIT](LICENSE)