import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agritrust.database import Base, get_db
from app.agritrust import models as m
from app.main import app

H_FARMER = {"X-Dev-User": "at-farmer", "X-Dev-Role": "farmer"}
H_ADMIN = {"X-Dev-User": "at-admin", "X-Dev-Role": "admin"}


@pytest.fixture()
def client():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng, autoflush=False, autocommit=False)

    def _db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _db
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)


def _png():
    b = io.BytesIO()
    Image.new("RGB", (200, 200), "white").save(b, "PNG")
    return b.getvalue()


def test_requires_login_identity_and_maps_roles(client):
    assert client.get("/agritrust/me", headers=H_FARMER).json()["role"] == "farmer"
    assert client.get("/agritrust/me", headers=H_ADMIN).json()["role"] == "admin"
    assert client.get("/agritrust/admin/summary", headers=H_FARMER).status_code == 403
    assert client.get("/agritrust/admin/summary", headers=H_ADMIN).status_code == 200


def test_product_crud_and_search(client):
    body = {"name": "Test Urea", "category": "fertilizer", "registration_number": "FERT-001"}
    assert client.post("/agritrust/products", json=body, headers=H_FARMER).status_code == 403
    pid = client.post("/agritrust/products", json=body, headers=H_ADMIN).json()["id"]
    client.post(f"/agritrust/products/{pid}/evidence", headers=H_ADMIN,
                json={"source_name": "DAE", "source_type": "official", "notes": "listed"})
    rows = client.get("/agritrust/products?q=urea", headers=H_FARMER).json()
    assert [r["id"] for r in rows] == [pid] and rows[0]["status"] == "unverified"
    assert client.get(f"/agritrust/products/{pid}", headers=H_FARMER).json()["evidence"][0]["source_name"] == "DAE"


def test_scan_assess_and_privacy(client):
    r = client.post("/agritrust/scans", files={"file": ("p.png", _png(), "image/png")}, headers=H_FARMER)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    a = client.post(f"/agritrust/scans/{sid}/assess", headers=H_FARMER).json()
    # a blank photo cannot be verified: it must NOT come back as "low risk"
    assert a["verdict"] == "unreadable" and a["score"] is None and a["level"] == "unknown"
    assert a["limitations"] and a["advice_bn"] and a["reasons_bn"]
    assert client.get(f"/agritrust/scans/{sid}", headers={"X-Dev-User": "other"}).status_code == 403
    assert client.get(f"/agritrust/scans/{sid}", headers=H_ADMIN).status_code == 200


def test_rejects_non_image_upload(client):
    r = client.post("/agritrust/scans", files={"file": ("x.png", b"not an image", "image/png")}, headers=H_FARMER)
    assert r.status_code == 415


def test_report_and_alert_flow(client):
    r = client.post("/agritrust/community/reports", data={"description": "Fake pesticide sold at shop", "district": "Bogura"}, headers=H_FARMER)
    assert r.status_code == 201
    assert len(client.get("/agritrust/community/reports/mine", headers=H_FARMER).json()) == 1
    client.patch("/agritrust/farmer/profile", json={"district": "Bogura"}, headers=H_FARMER)
    for d in ("Bogura", "Rajshahi"):
        client.post("/agritrust/admin/alerts", headers=H_ADMIN, json={"title": f"Alert {d}", "body": "Check batch numbers", "district": d})
    titles = [a["title"] for a in client.get("/agritrust/alerts", headers=H_FARMER).json()]
    assert titles == ["Alert Bogura"]


def _seed_product(client, reg="DEMO-AP-1001", status_verified=True):
    pid = client.post("/agritrust/products", headers=H_ADMIN, json={
        "name": "Demo Neem Guard", "category": "pesticide", "brand": "NeemGuard", "registration_number": reg}).json()["id"]
    if status_verified:
        client.patch(f"/agritrust/products/{pid}", headers=H_ADMIN, json={
            "name": "Demo Neem Guard", "category": "pesticide", "brand": "NeemGuard", "registration_number": reg,
            "status": "verified"})
    return pid


def test_check_number_matches_any_category_and_reports_unknown(client):
    _seed_product(client)
    hit = client.post("/agritrust/check-number", json={"registration_number": "demo ap 1001"}, headers=H_FARMER).json()
    assert hit["verdict"] in {"verified", "matched_unverified"} and hit["matched_product"]["registration_number"] == "DEMO-AP-1001"
    miss = client.post("/agritrust/check-number", json={"registration_number": "DEMO-AP-9999"}, headers=H_FARMER).json()
    assert miss["verdict"] == "not_found" and miss["matched_product"] is None
    assert client.post("/agritrust/check-number", json={"registration_number": "x"}, headers=H_FARMER).status_code == 422


def test_recheck_lets_farmer_correct_ocr_and_reassesses(client):
    _seed_product(client)
    sid = client.post("/agritrust/scans", files={"file": ("p.png", _png(), "image/png")}, headers=H_FARMER).json()["id"]
    r = client.post(f"/agritrust/scans/{sid}/recheck", json={"registration_number": "DEMO-AP-1001", "expiry_text": "03/2020"}, headers=H_FARMER)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["scan"]["manually_corrected"] is True and body["scan"]["matched_product"]["registration_number"] == "DEMO-AP-1001"
    assert body["assessment"]["verdict"] == "expired"
    assert client.post(f"/agritrust/scans/{sid}/recheck", json={}, headers=H_FARMER).status_code == 422
    assert client.post(f"/agritrust/scans/{sid}/recheck", json={"registration_number": "X1234"}, headers={"X-Dev-User": "other"}).status_code == 403


def test_feedback_and_summary(client):
    sid = client.post("/agritrust/scans", files={"file": ("p.png", _png(), "image/png")}, headers=H_FARMER).json()["id"]
    client.post(f"/agritrust/scans/{sid}/assess", headers=H_FARMER)
    assert client.post(f"/agritrust/scans/{sid}/feedback", json={"is_correct": "yes"}, headers=H_FARMER).status_code == 422
    assert client.post(f"/agritrust/scans/{sid}/feedback", json={"is_correct": False, "note": "number was visible"}, headers=H_FARMER).status_code == 201
    s = client.get("/agritrust/admin/scan-feedback/summary", headers=H_ADMIN).json()
    assert s["total"] == 1 and s["by_verdict"]["unreadable"]["wrong"] == 1
    assert client.get("/agritrust/admin/scan-feedback/summary", headers=H_FARMER).status_code == 403


def test_repeated_reports_create_area_signal_and_alert_suggestion(client):
    pid = _seed_product(client)
    client.patch("/agritrust/farmer/profile", json={"district": "Bogura"}, headers=H_FARMER)
    for i in range(3):
        r = client.post("/agritrust/community/reports", headers={"X-Dev-User": f"f{i}", "X-Dev-Role": "farmer"},
                        data={"description": "Product did not work, looked fake", "district": "Bogura", "product_id": str(pid)})
        assert r.status_code == 201
    sig = client.get("/agritrust/area-signals", headers=H_FARMER).json()
    assert sig["signals"] and sig["signals"][0]["reports"] == 3
    sug = client.get("/agritrust/admin/alerts/suggestions", headers=H_ADMIN).json()
    assert sug and sug[0]["reports"] == 3 and sug[0]["district"] == "bogura"
    client.post("/agritrust/admin/alerts", headers=H_ADMIN, json={"title": "Demo Neem Guard alert", "body": "check", "district": "Bogura"})
    assert client.get("/agritrust/admin/alerts/suggestions", headers=H_ADMIN).json() == []


def test_reports_raise_risk_on_later_scans(client):
    pid = _seed_product(client)
    for i in range(4):
        client.post("/agritrust/community/reports", headers={"X-Dev-User": f"g{i}", "X-Dev-Role": "farmer"},
                    data={"description": "Suspected fake batch in the market", "district": "Rajshahi", "product_id": str(pid)})
    sid = client.post("/agritrust/scans", files={"file": ("p.png", _png(), "image/png")}, headers=H_FARMER).json()["id"]
    r = client.post(f"/agritrust/scans/{sid}/recheck", json={"registration_number": "DEMO-AP-1001", "expiry_text": "12/2030"}, headers=H_FARMER).json()
    assert r["assessment"]["verdict"] == "suspicious" and r["assessment"]["report_count_90d"] == 4


def test_phase5_admin_review_history_attachment_and_alert_controls(client, tmp_path, monkeypatch):
    from app.agritrust.config import settings
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))

    submitted = client.post("/agritrust/community/reports", headers=H_FARMER,
        data={"description": "Package seal looked tampered at local shop", "district": "Bogura", "upazila": "Sadar"},
        files={"file": ("evidence.png", _png(), "image/png")})
    assert submitted.status_code == 201, submitted.text
    report_id = submitted.json()["id"]

    # Evidence is private to its submitter and administrators.
    queue = client.get("/agritrust/admin/community/reports", headers=H_ADMIN)
    assert queue.status_code == 200
    item = next(x for x in queue.json() if x["id"] == report_id)
    assert item["reporter"] and item["district"] == "Bogura" and len(item["attachments"]) == 1
    attachment = item["attachments"][0]
    assert client.get(attachment["url"], headers={"X-Dev-User": "someone-else", "X-Dev-Role": "farmer"}).status_code == 403
    assert client.get(attachment["url"], headers=H_FARMER).status_code == 200
    assert client.get(attachment["url"], headers=H_ADMIN).status_code == 200

    changed = client.patch(f"/agritrust/admin/community/reports/{report_id}?status=investigating&note=Batch%20check%20started", headers=H_ADMIN)
    assert changed.status_code == 200 and changed.json()["status"] == "investigating"
    history = client.get(f"/agritrust/admin/community/reports/{report_id}/history", headers=H_ADMIN)
    assert history.status_code == 200 and history.json()[0]["new_status"] == "investigating"
    assert history.json()[0]["note"] == "Batch check started"
    assert client.get(f"/agritrust/admin/community/reports/{report_id}/history", headers=H_FARMER).status_code == 403

    created = client.post("/agritrust/admin/alerts", headers=H_ADMIN, json={
        "title": "Bogura market input advisory", "body": "Check batch and registration details before purchase.",
        "severity": "warning", "district": "Bogura", "upazila": "Sadar"})
    assert created.status_code == 201
    listing = client.get("/agritrust/admin/alerts", headers=H_ADMIN)
    assert listing.status_code == 200 and listing.json()[0]["is_active"] is True
    assert client.get("/agritrust/admin/alerts", headers=H_FARMER).status_code == 403
    off = client.patch(f"/agritrust/admin/alerts/{created.json()['id']}?is_active=false", headers=H_ADMIN)
    assert off.status_code == 200 and off.json()["is_active"] is False
