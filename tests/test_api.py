from fastapi.testclient import TestClient

from paper_companion.api.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_ask_unknown_paper_is_404():
    r = client.post("/ask", json={"arxiv_id": "0000.00000", "question": "test"})
    assert r.status_code == 404
    assert "Add the paper first" in r.json()["detail"]


def test_ask_without_question_is_422():
    r = client.post("/ask", json={"arxiv_id": "1706.03762"})
    assert r.status_code == 422
    