"""Paper Companion REST API."""

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from paper_companion.generate.answer import answer
from paper_companion.index.vectors import build_index, save_index
from paper_companion.ingest.arxiv import fetch_paper

app = FastAPI(title="Paper Companion")


class AddPaperRequest(BaseModel):
    arxiv_id: str


class AddPaperResponse(BaseModel):
    arxiv_id: str
    title: str
    source: str
    sections: int
    chunks: int


class AskRequest(BaseModel):
    arxiv_id: str
    question: str
    k: int = 3


class Source(BaseModel):
    section: str
    chunk: int
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/papers", response_model=AddPaperResponse, status_code=201)
def add_paper(req: AddPaperRequest):
    try:
        paper = fetch_paper(req.arxiv_id)
    except httpx.HTTPStatusError:
        raise HTTPException(404, f"Paper {req.arxiv_id} not found on arXiv.")
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach arXiv.")
    chunks, vectors = build_index(paper)
    save_index(req.arxiv_id, chunks, vectors)
    return AddPaperResponse(
        arxiv_id=req.arxiv_id,
        title=paper["title"],
        source=paper["source"],
        sections=len(paper["sections"]),
        chunks=len(chunks),
    )


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    try:
        text, hits = answer(req.question, req.arxiv_id, k=req.k)
    except FileNotFoundError:
        raise HTTPException(404, f"No index for paper {req.arxiv_id}. Add the paper first.")
    except httpx.ConnectError:
        raise HTTPException(503, "LLM server is not running.")
    sources = [Source(section=h["section"], chunk=h["chunk"], score=h["score"]) for h in hits]
    return AskResponse(answer=text, sources=sources)