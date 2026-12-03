# Paper Companion

Ask questions about an arXiv paper and get answers grounded in the paper's text, with the section each answer came from. Runs fully locally on an 8 GB M1 Mac with Llama 3.2 3B via llama.cpp.

Built step by step, without frameworks first, as a hands-on way to learn RAG, transformers, evaluation and serving.

## How it works

    arXiv ID → fetch (HTML, PDF fallback) → split by section → 200-word chunks → bge-small embeddings
    question → embed → top-k chunks (cosine similarity) → Llama 3.2 3B (llama.cpp) → answer + [Section] citations

| Stage | Code |
|---|---|
| Fetch and split a paper | `src/paper_companion/ingest/arxiv.py` |
| Chunk, embed, save the index | `src/paper_companion/index/vectors.py` |
| Search | `src/paper_companion/retrieve/search.py` |
| Answer with citations | `src/paper_companion/generate/answer.py` |
| REST API | `src/paper_companion/api/main.py` |
| Evaluation | `eval/qasper.py` |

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

## Demo

Add a paper:

    curl -X POST http://127.0.0.1:8000/papers -H "Content-Type: application/json" -d '{"arxiv_id": "1810.04805"}'

    {"arxiv_id": "1810.04805", "title": "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding", "source": "html", "sections": 7, "chunks": 39}

Ask a question:

    curl -X POST http://127.0.0.1:8000/ask -H "Content-Type: application/json" -d '{"arxiv_id": "1706.03762", "question": "How many layers does the encoder have?"}'

    {"answer": "The encoder is composed of a stack of N = 6 identical layers [3 Model Architecture].", "sources": [{"section": "3 Model Architecture", "chunk": 0, "score": 0.748}, ...]}

Interactive API docs: http://127.0.0.1:8000/docs

## How to run

Requirements: macOS or Linux, [uv](https://docs.astral.sh/uv/), [llama.cpp](https://github.com/ggml-org/llama.cpp).

    uv sync
    brew install llama.cpp

1. Start the LLM server (downloads the ~2 GB model the first time):

        llama-server -hf bartowski/Llama-3.2-3B-Instruct-GGUF:Q4_K_M -c 4096 --port 8080

2. In a second terminal, start the API:

        uv run fastapi dev src/paper_companion/api/main.py

   The API finds the LLM at `http://127.0.0.1:8080/v1/chat/completions`; set `LLM_URL` to use another OpenAI-compatible server (vLLM, SGLang…).

3. Run the evaluation (about 25 minutes on an M1):

        uv run python eval/qasper.py --papers 20

4. Run the tests (no LLM server needed):

        uv run pytest

## Limitations

- Retrieval misses are as common as generation misses: subsections are merged into one section, so e.g. BERT's "Masked LM" chunk is not retrieved for "What are the two pre-training tasks?".
- Citations are not checked: the model can cite a section that was not retrieved.
- Tables, figures, references and appendices are not indexed yet.
- The 3B model sometimes answers when it should say "I do not know".

## Roadmap

Docker, better retrieval (hybrid keyword + vector search, reranker), LangChain/LangGraph versions, serving benchmarks (vLLM, SGLang), Kubernetes.