import re
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import messaging
from app.core.auth import User, current_user
from app.core.channel_store import get_channel_store
from app.services import channels


def test_otp_is_sent_and_verified_in_web_app(monkeypatch):
    app = FastAPI()
    app.include_router(messaging.router)
    app.dependency_overrides[current_user] = lambda: User(id="wa-otp-user", role="farmer", phone="01712345678")
    client = TestClient(app)
    sent = {}

    async def fake_send(phone, message):
        sent["phone"] = phone
        sent["message"] = message
        return "sent"

    monkeypatch.setattr(channels, "wa_send_text", fake_send)
    store = get_channel_store()
    response = client.post("/messaging/link-request")
    assert response.status_code == 200
    assert sent["phone"] == "01712345678"
    code = re.search(r"\b(\d{6})\b", sent["message"]).group(1)

    wrong = store.consume_code_for_user(code, "another-user")
    import asyncio
    assert asyncio.run(wrong) is False

    verified = client.post("/messaging/link-verify", json={"code": code})
    assert verified.status_code == 200
    assert verified.json()["linked"] is True
    assert client.get("/messaging/status").json()["linked"] is True


def test_account_phone_can_be_saved_before_otp(monkeypatch):
    from app.api import auth

    app = FastAPI()
    app.include_router(auth.router)
    app.dependency_overrides[current_user] = lambda: User(id="phone-save-user", role="farmer")

    async def fake_gotrue(method, path, *, json=None, params=None, bearer=None):
        assert method == "PUT" and path == "/user"
        assert json == {"data": {"phone": "01712345678"}}
        assert bearer == "access-token"
        return {"user_metadata": {"phone": "01712345678"}}

    monkeypatch.setattr(auth, "_gotrue", fake_gotrue)
    response = TestClient(app).put(
        "/auth/phone",
        json={"phone": "01712345678"},
        headers={"Authorization": "Bearer access-token"},
    )
    assert response.status_code == 200
    assert response.json()["phone"] == "01712345678"
