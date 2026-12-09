from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import ai_assistant
from app.core.auth import User, current_user


def _client():
    app = FastAPI()
    app.include_router(ai_assistant.router)
    app.dependency_overrides[current_user] = lambda: User(id="ai-test", role="farmer")
    return TestClient(app)


def test_text_assistant_uses_rag_and_returns_sources(monkeypatch):
    async def fake_retrieve(prompt, crop_id=None, k=3):
        return [{"source": "crop-guide.pdf", "page": 2, "snippet": "Rice needs balanced irrigation.", "similarity": 0.91}]

    async def fake_chat(messages, max_tokens=900, temperature=0.2):
        assert "crop-guide.pdf" in messages[0]["content"]
        return "আপনার প্রশ্নের উত্তর।"

    monkeypatch.setattr(ai_assistant.rag, "retrieve", fake_retrieve)
    monkeypatch.setattr(ai_assistant.llm, "chat", fake_chat)
    monkeypatch.setattr(ai_assistant.get_settings(), "groq_api_key", "")
    monkeypatch.setattr(ai_assistant.get_settings(), "xai_api_key", "test-xai-key")

    response = _client().post("/ai/chat", data={"prompt": "ধানের সেচ কেমন হবে?", "use_rag": "true"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "আপনার প্রশ্নের উত্তর।"
    assert body["rag_used"] is True
    assert body["sources"][0]["source"] == "crop-guide.pdf"


def test_image_assistant_rejects_unsupported_mime():
    response = _client().post(
        "/ai/chat",
        data={"prompt": "ছবিতে কী আছে?", "use_rag": "false"},
        files={"image": ("file.gif", b"GIF89a", "image/gif")},
    )
    assert response.status_code == 415
