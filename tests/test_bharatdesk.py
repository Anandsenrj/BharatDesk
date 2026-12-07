import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Use isolated test DB
TEST_DB = ROOT / "test_bharatdesk.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["DEMO_OTP_MODE"] = "true"

from backend.database import engine  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()


def test_health_and_frontend_served(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    home = client.get("/")
    assert home.status_code == 200
    assert "BharatDesk" in home.text

    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/i18n.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/manifest.json").status_code == 200


def test_seeded_opportunities_and_filters(client):
    res = client.get("/api/opportunities")
    assert res.status_code == 200
    data = res.json()
    assert data["count"] >= 16

    jobs = client.get("/api/opportunities?module=govt_jobs").json()
    assert jobs["count"] >= 6
    assert all(item["module"] == "govt_jobs" for item in jobs["items"])

    search = client.get("/api/opportunities?search=Post-Matric").json()
    assert search["count"] >= 1


def test_otp_auth_profile_and_matching_engine(client):
    otp_res = client.post("/api/auth/request-otp", json={"phone": "9812345678"})
    assert otp_res.status_code == 200
    demo_otp = otp_res.json()["demo_otp"]

    verify_res = client.post("/api/auth/verify-otp", json={"phone": "9812345678", "otp": demo_otp})
    assert verify_res.status_code == 200
    body = verify_res.json()
    assert body["is_new_user"] is True
    token = body["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile: UP Male OBC Student, age 20, income 1.5L, Graduate, has Aadhaar & Bank Passbook
    upd = client.put(
        "/api/profile",
        headers=headers,
        json={
            "name": "Rohan Kumar",
            "age": 20,
            "state": "Uttar Pradesh",
            "gender": "Male",
            "category": "OBC",
            "annual_income": 150000,
            "education": "Graduate",
            "occupation": "Student",
            "documents": ["Aadhaar Card", "Bank Passbook", "10th Marksheet", "12th Marksheet", "Graduation Degree"],
        },
    )
    assert upd.status_code == 200
    assert upd.json()["profile_completion"] == 100

    # Check Hindi matches
    matches = client.get("/api/matches?lang=hi", headers=headers).json()
    assert matches["eligible_count"] >= 5
    eligible_slugs = {item["slug"]: item for item in matches["eligible"]}
    assert "up-post-matric-scholarship" in eligible_slugs
    up_sch = eligible_slugs["up-post-matric-scholarship"]
    assert "Income Certificate" in up_sch["eligibility"]["missing_documents"]
    assert up_sch["eligibility"]["ready_to_apply"] is False

    # Male student should NOT be eligible for AICTE Pragati for Girls
    not_el_slugs = {item["slug"]: item for item in matches["not_eligible"]}
    assert "aicte-pragati-girls-scholarship" in not_el_slugs
    assert len(not_el_slugs["aicte-pragati-girls-scholarship"]["eligibility"]["failed_reasons"]) >= 1

    # Save & Reminder workflow
    opp_id = up_sch["id"]
    save_res = client.post(
        f"/api/saved/{opp_id}",
        headers=headers,
        json={"reminder_days": 7, "application_status": "preparing_docs"},
    )
    assert save_res.status_code == 200

    saved_list = client.get("/api/saved", headers=headers).json()
    assert saved_list["count"] == 1
    assert saved_list["items"][0]["saved_meta"]["reminder_days"] == 7

    del_res = client.delete(f"/api/saved/{opp_id}", headers=headers)
    assert del_res.status_code == 200

    # Non-admin must be rejected from admin endpoint
    forbidden = client.post(
        "/api/admin/opportunities",
        headers=headers,
        json={
            "title": "Unauthorized Job",
            "organization": "Test",
            "module": "govt_jobs",
            "summary": "Should fail",
            "deadline": "2026-12-31",
            "official_url": "https://example.gov.in",
        },
    )
    assert forbidden.status_code == 403


def test_admin_crud_workflow(client):
    admin_login = client.post("/api/auth/demo-login?role=admin")
    assert admin_login.status_code == 200
    token = admin_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/admin/opportunities",
        headers=headers,
        json={
            "title": "UPPSC RO/ARO Examination 2026",
            "title_hi": "UPPSC समीक्षा अधिकारी परीक्षा 2026",
            "organization": "UPPSC Prayagraj",
            "module": "govt_jobs",
            "stage": "stage_1",
            "summary": "Review Officer & Assistant Review Officer recruitment in UP Secretariat.",
            "benefits": "Pay Level 7-8",
            "rules": {
                "min_age": 21,
                "max_age": 40,
                "min_education": "Graduate",
                "allowed_categories": ["All"],
                "allowed_states": ["All"],
            },
            "required_documents": ["Aadhaar Card", "Graduation Degree"],
            "deadline": "2026-12-30",
            "official_url": "https://uppsc.up.nic.in/",
        },
    )
    assert created.status_code == 201
    opp_id = created.json()["id"]

    updated = client.put(
        f"/api/admin/opportunities/{opp_id}",
        headers=headers,
        json={"benefits": "Pay Level 8 (₹47,600 - ₹1,51,100)"},
    )
    assert updated.status_code == 200
    assert "47,600" in updated.json()["benefits"]

    deleted = client.delete(f"/api/admin/opportunities/{opp_id}", headers=headers)
    assert deleted.status_code == 200


def test_auth_config_firebase_profile_persistence_and_dpdp_delete(client, monkeypatch):
    cfg = client.get("/api/auth/config")
    assert cfg.status_code == 200
    assert cfg.json()["auth_provider"] == "demo"

    # Mock Firebase token verification + ADMIN_PHONES auto-grant
    monkeypatch.setenv("ADMIN_PHONES", "+919988776655")
    monkeypatch.setattr("backend.main.verify_firebase_id_token", lambda tok: "+919988776655")

    login1 = client.post("/api/auth/firebase-login", json={"id_token": "x" * 30})
    assert login1.status_code == 200
    body1 = login1.json()
    assert body1["is_new_user"] is True
    assert body1["user"]["phone"] == "+919988776655"
    assert body1["user"]["is_admin"] is True

    headers = {"Authorization": f"Bearer {body1['access_token']}"}
    save_prof = client.put(
        "/api/profile",
        headers=headers,
        json={"name": "Priya Sharma", "age": 24, "state": "Uttar Pradesh", "education": "Graduate"},
    )
    assert save_prof.status_code == 200

    # Re-login with same phone -> profile must persist
    login2 = client.post("/api/auth/firebase-login", json={"id_token": "x" * 30})
    assert login2.status_code == 200
    body2 = login2.json()
    assert body2["is_new_user"] is False
    assert body2["user"]["name"] == "Priya Sharma"
    assert body2["user"]["age"] == 24
    assert body2["user"]["state"] == "Uttar Pradesh"

    # DPDP account deletion
    del_acc = client.delete("/api/profile", headers=headers)
    assert del_acc.status_code == 200
    assert client.get("/api/profile", headers=headers).status_code == 401


def test_otp_attempt_lockout(client):
    req = client.post("/api/auth/request-otp", json={"phone": "9123456789"})
    assert req.status_code == 200
    for _ in range(5):
        bad = client.post("/api/auth/verify-otp", json={"phone": "9123456789", "otp": "0000"})
        assert bad.status_code == 400
    locked = client.post("/api/auth/verify-otp", json={"phone": "9123456789", "otp": "0000"})
    assert locked.status_code == 429
