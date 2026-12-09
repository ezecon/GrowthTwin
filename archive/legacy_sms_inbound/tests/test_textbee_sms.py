import asyncio
import hashlib
import hmac
import json
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import messaging
from app.core.config import get_settings
from app.services import notify


def run(coro):
    return asyncio.run(coro)


def signed(body: bytes, secret: str) -> str:
    stamp = str(int(time.time()))
    digest = hmac.new(secret.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return f"t={stamp},v1={digest}"


def test_textbee_signature_accepts_valid_and_rejects_tampered_or_stale():
    secret = "test-secret-that-is-long-enough-123"
    body = b'{"webhookEvent":"MESSAGE_RECEIVED"}'
    header = signed(body, secret)
    assert messaging.verify_textbee_signature(body, header, secret)
    assert not messaging.verify_textbee_signature(body + b" ", header, secret)
    stale = str(int(time.time()) - 600)
    digest = hmac.new(secret.encode(), stale.encode() + b"." + body, hashlib.sha256).hexdigest()
    assert not messaging.verify_textbee_signature(body, f"t={stale},v1={digest}", secret)
    assert not messaging.verify_textbee_signature(body, None, secret)


def test_textbee_webhook_runs_crop_advice_and_sends_reply(monkeypatch):
    secret = "webhook-secret-longer-than-twenty-chars"
    settings = get_settings()
    old_secret = settings.textbee_webhook_secret
    settings.textbee_webhook_secret = secret
    calls = []

    async def fake_process(msg):
        calls.append(("process", msg))
        return ["আপনার জমিতে সেচের প্রয়োজন।"]

    async def fake_send(phone, text, message_id=None):
        calls.append(("send", phone, text, message_id))
        return "accepted"

    monkeypatch.setattr(messaging.chat_flow, "process_inbound", fake_process)
    monkeypatch.setattr(messaging.notify, "send_textbee_sms", fake_send)

    app = FastAPI()
    app.include_router(messaging.router)
    client = TestClient(app)
    payload = {
        "smsId": "sms-123",
        "idempotencyKey": "retry-stable-key",
        "message": "আমার ধানের জমিতে পানি কম, কী করব?",
        "sender": "+8801712345678",
        "webhookEvent": "MESSAGE_RECEIVED",
    }
    raw = json.dumps(payload, ensure_ascii=False).encode()
    try:
        response = client.post(
            "/messaging/textbee/webhook",
            content=raw,
            headers={"content-type": "application/json", "x-textbee-signature": signed(raw, secret)},
        )
        assert response.status_code == 200
        assert response.json() == {"status": "accepted"}
        assert calls[0][0] == "process"
        assert calls[0][1]["phone"] == "01712345678"
        assert calls[0][1]["channel"] == "sms"
        assert calls[0][1]["text"] == payload["message"]
        assert calls[1] == ("send", "01712345678", "আপনার জমিতে সেচের প্রয়োজন।", "retry-stable-key")
    finally:
        settings.textbee_webhook_secret = old_secret


def test_textbee_webhook_rejects_missing_secret_and_bad_signature():
    settings = get_settings()
    old = settings.textbee_webhook_secret
    settings.textbee_webhook_secret = ""
    app = FastAPI()
    app.include_router(messaging.router)
    client = TestClient(app)
    try:
        assert client.post("/messaging/textbee/webhook", json={}).status_code == 503
        settings.textbee_webhook_secret = "webhook-secret-longer-than-twenty-chars"
        assert client.post("/messaging/textbee/webhook", json={}, headers={"x-textbee-signature": "bad"}).status_code == 401
    finally:
        settings.textbee_webhook_secret = old


def test_textbee_sender_does_not_truncate_bangla_or_drop_sms_options(monkeypatch):
    settings = get_settings()
    old = (settings.textbee_api_key, settings.textbee_api_url)
    settings.textbee_api_key = "test-api-key"
    settings.textbee_api_url = "https://api.textbee.dev/api/v1/gateway/send-sms"
    captured = {}

    class FakeResponse:
        is_success = True
        def json(self):
            return {"data": {"success": True, "smsBatchId": "batch-1"}}

    class FakeClient:
        def __init__(self, timeout):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def post(self, url, headers, json):
            captured.update(url=url, headers=headers, payload=json)
            return FakeResponse()

    monkeypatch.setattr(notify.httpx, "AsyncClient", FakeClient)
    message = "কোন মৌসুম? ১=রবি ২=খরিফ-১ ৩=খরিফ-২ " + ("পরামর্শ " * 35)
    try:
        assert run(notify.send_textbee_sms("01712345678", message)) == "accepted"
        assert captured["payload"]["message"] == message
        assert captured["payload"]["recipients"] == ["+8801712345678"]
        assert captured["headers"]["x-api-key"] == "test-api-key"
    finally:
        settings.textbee_api_key, settings.textbee_api_url = old


def test_textbee_sender_requires_api_success(monkeypatch):
    settings = get_settings()
    old = settings.textbee_api_key
    settings.textbee_api_key = "test-api-key"

    class FakeResponse:
        is_success = True
        def json(self):
            return {"data": {"success": False}}

    class FakeClient:
        def __init__(self, timeout): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def post(self, *args, **kwargs): return FakeResponse()

    monkeypatch.setattr(notify.httpx, "AsyncClient", FakeClient)
    try:
        assert run(notify.send_textbee_sms("01712345678", "test")) == "failed"
    finally:
        settings.textbee_api_key = old
