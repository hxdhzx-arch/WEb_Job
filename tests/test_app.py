import io
import json
from pathlib import Path
import os
import subprocess
import sys

import docx
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject
import pytest

from app import app
import config
from services import gemini_client
from services.verify import create_code
from services.database import _conn

CONSENT = {"X-AI-Consent": "gemini"}
DEMO = json.loads(Path("static/demo.json").read_text(encoding="utf8"))["resumeData"]


def test_no_key_cold_start():
    code = """
import socket
from apscheduler.schedulers.background import BackgroundScheduler
def blocked(*args, **kwargs):
    raise AssertionError("unexpected network or background thread")
socket.socket.connect = BackgroundScheduler.start = blocked
from app import app
assert app.testing and not app.config["AI_ENABLED"]
assert app.test_client().get("/healthz").status_code == 200
"""
    subprocess.run([sys.executable, "-c", code], check=True,
                   env={**os.environ, "FLASK_ENV": "testing"})


def test_health(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json["components"] == dict(database="ok", ai="not_configured",
                                        email="not_configured", payment="not_configured")


@pytest.mark.parametrize("path", ["/", "/resume", "/jd", "/builder", "/career-tools",
                                  "/dashboard", "/privacy", "/terms", "/personal-site"])
def test_pages(client, path):
    r = client.get(path)
    assert r.status_code == 200
    if path not in ("/dashboard", "/privacy", "/terms"):
        assert "AI 未配置" in r.text


def test_word_roundtrip(client):
    r = client.post("/api/export-word", json=DEMO)
    assert r.status_code == 200
    text = "\n".join(p.text for p in docx.Document(io.BytesIO(r.data)).paragraphs)
    for value in [DEMO["basic"]["name"], DEMO["intent"]["job"],
                  DEMO["work"][0]["duties"][0], DEMO["education"][0]["school"]]:
        assert value in text


@pytest.mark.parametrize("path,data", [
    ("analyze-resume", {}), ("analyze-resume", {"resume_text": "   "}),
    ("match-jd", {"resume_text": "demo", "jd_text": ""}),
    ("match-jd", {"resume_text": {}, "jd_text": "demo"}),
    ("export-word", {}), ("export-word", []), ("parse-resume-pdf", {}),
])
def test_bad_input(client, path, data):
    assert client.post("/api/"+path, json=data).status_code == 400


@pytest.mark.parametrize("path,data", [
    ("analyze-resume", {"resume_text": "demo"}),
    ("match-jd", {"resume_text": "demo", "jd_text": "QA"}),
    ("auto-fill", {"text": "demo"}), ("polish-resume", {"resume_text": "demo"}),
    ("inject-keywords", {"resume_text": "demo", "missing_keywords": ["QA"]}),
    ("career-advisor", {"user_query": "QA"}),
    ("v1/personal-site/generate", {"prompt": "demo"}),
])
def test_ai_unconfigured(client, path, data):
    r = client.post("/api/"+path, json=data)
    assert r.status_code == 503 and "未配置" in r.json["error"]


def make_pdf(pages=1, encrypted=False, text=False):
    writer = PdfWriter()
    for _ in range(pages):
        page = writer.add_blank_page(200, 200)
    if text:
        font = DictionaryObject({NameObject(k): NameObject(v) for k, v in
                                 [("/Type", "/Font"), ("/Subtype", "/Type1"), ("/BaseFont", "/Helvetica")]})
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 10 Tf 10 100 Td (Fictional QA Tester) Tj ET")
        page[NameObject("/Contents")] = stream
    if encrypted:
        writer.encrypt("demo")
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.mark.parametrize("raw,status", [
    (b"bad", 400), (b"%PDF-1.7\nbroken", 400), (make_pdf(), 400),
    (make_pdf(11), 400), (make_pdf(encrypted=True), 400),
    (bytes(5*1024*1024), 413), (make_pdf(text=True), 503),
], ids=["wrong-type", "broken", "blank", "too-many-pages", "encrypted", "oversize", "text-no-key"])
def test_pdf(client, raw, status):
    r = client.post("/api/parse-resume-pdf", data={"file": (io.BytesIO(raw), "demo.pdf")})
    assert r.status_code == status


def fake_model(monkeypatch, reply):
    monkeypatch.setitem(app.config, "AI_ENABLED", True)
    monkeypatch.setattr(gemini_client, "key_pool", config.KeyPool(["test-only"]))
    calls = []

    def fake(req, timeout):
        calls.append(req)
        data = {"candidates": [{"content": {"parts": [{"text": reply}]}}]}
        return io.BytesIO(json.dumps(data).encode())

    monkeypatch.setattr(gemini_client.urllib.request, "urlopen", fake)
    return calls


@pytest.mark.parametrize("path,field", [("analyze-resume", "overall_score"), ("match-jd", "match_score")])
def test_mock_model_and_privacy(client, path, field, monkeypatch, capsys, caplog):
    calls = fake_model(monkeypatch, json.dumps({field: 78, "suggestions": ["PRIVATE_RESULT"]}))
    data = {"resume_text": "PRIVATE_INPUT test@example.invalid", "jd_text": "13812345678"}
    assert client.post("/api/"+path, json=data).status_code == 403
    assert not calls
    client.post("/api/credits/init", json={})
    r = client.post("/api/"+path, json=data, headers=CONSENT)
    assert r.status_code == 200 and r.json[field] == 78
    assert len(calls) == 1 and "test-only" not in calls[0].full_url
    assert b"test@example.invalid" not in calls[0].data and b"13812345678" not in calls[0].data
    output = str(capsys.readouterr()) + caplog.text
    assert not any(x in output for x in ["PRIVATE_INPUT", "PRIVATE_RESULT", "test-only"])


def test_mock_pdf(client, monkeypatch):
    calls = fake_model(monkeypatch, '{"basic":{"name":"Fictional QA Tester"}}')
    r = client.post("/api/parse-resume-pdf", headers=CONSENT,
                    data={"file": (io.BytesIO(make_pdf(text=True)), "demo.pdf")})
    assert r.json["resumeData"]["basic"]["name"] == "Fictional QA Tester"
    assert b"Fictional QA Tester" in calls[0].data


@pytest.mark.parametrize("path,reply", [("analyze-resume", "invalid"),
                                         ("match-jd", "{}"), ("auto-fill", "提升80% PMP"),
                                         ("v1/personal-site/generate", "invalid")])
def test_reject_bad_model_output(client, path, reply, monkeypatch):
    fake_model(monkeypatch, reply)
    client.post("/api/credits/init", json={})
    r = client.post("/api/"+path, headers=CONSENT,
                    json=dict(text="测试", resume_text="demo", jd_text="QA", prompt="demo"))
    assert r.status_code == 502 and "data" not in r.json


def test_shared_ai_limit(client, monkeypatch):
    calls = fake_model(monkeypatch, '{"overall_score":70}')
    client.post("/api/credits/init", json={})
    monkeypatch.setitem(app.config, "RATE_LIMIT_PER_MINUTE", 1)
    assert client.post("/api/analyze-resume", json={"resume_text": "demo"}, headers=CONSENT).status_code == 200
    assert client.post("/api/auto-fill", json={"text": "demo"}, headers=CONSENT).status_code == 429
    assert len(calls) == 1


def test_legacy_isolation(client):
    other = app.test_client()
    for c, email in [(client, "a@example.invalid"), (other, "b@example.invalid")]:
        uid = c.post("/api/credits/init", json={"user_id": "spoof"}).json["user_id"]
        assert uid != "spoof"
        assert c.get("/api/resumes/list?user_id=spoof").status_code == 401
        code = create_code(_conn(), email, "bind")
        payload = {"email": email, "code": code}
        assert c.post("/api/bind-account", json=payload).status_code == 200
        assert c.post("/api/bind-account", json=payload).status_code == 400
    rid = client.post("/api/resumes/save", json={"resume_data": DEMO}).json["resume_id"]
    owner = client.post("/api/credits/init", json={}).json["user_id"]
    attack = dict(user_id=owner, resume_id=rid, resume_data={"intro": "changed"})
    assert other.get("/api/resumes/list", query_string={"user_id": owner}).json["resumes"] == []
    assert other.get("/api/resumes/load", query_string=attack).status_code == 404
    for op in ("save", "delete"):
        assert other.post("/api/resumes/"+op, json=attack).status_code == 400
    assert client.get(f"/api/resumes/load?resume_id={rid}").json["resume_data"] == DEMO
    assert client.post("/api/resumes/delete", json={"resume_id": rid}).status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/resumes/list").status_code == 401


def account(c, name):
    body = {"email": name+"@example.invalid", "password": "OnlyForTests-2026!"}
    assert c.post("/api/v1/auth/register", json=body).status_code == 200
    data = c.post("/api/v1/auth/login", json=body).json["data"]
    return {"Authorization": "Bearer "+data["access_token"]}


def test_jwt_isolation(client):
    a, b = account(client, "alpha"), account(client, "beta")
    save = "/api/v1/resume/auto-save"
    rid = client.post(save, headers=a, json={"resume_data": DEMO}).json["data"]["resume_id"]
    load = f"/api/v1/resume/{rid}"
    assert client.get(load).status_code == 401
    assert client.get(load, headers=b).status_code == 404
    assert client.post(save, headers=b, json={"resume_id": rid, "resume_data": {}}).status_code == 404
    delete = "/api/v1/dashboard/projects/delete"
    body = dict(type="resume", id=rid)
    assert client.post(delete, headers=b, json=body).status_code == 404
    assert client.get(load, headers=a).json["data"]["resume_data"] == DEMO
    assert client.post(delete, headers=a, json=body).status_code == 200
    assert client.get(load, headers=a).status_code == 404


def test_no_mail_or_payment(client, monkeypatch):
    headers = account(client, "tester")
    assert client.post("/api/verify/send", json={"target": "a@example.invalid"}).status_code == 503
    assert client.post("/api/verify/send", json={"target": "13812345678"}).status_code == 400
    assert client.post("/api/v1/payment/webhook/stripe", data=b"{}").status_code == 503
    monkeypatch.setattr(config, "TESTING", False)
    monkeypatch.setitem(app.config, "TESTING", False)
    for route in ["payment/simulate-pay", "subscription/create"]:
        assert client.post("/api/v1/"+route, headers=headers, json={}).status_code == 403


def test_daily_limit_across_addresses(client, monkeypatch):
    calls = fake_model(monkeypatch, "demo")
    monkeypatch.setitem(app.config, "AI_DAILY_LIMIT", 1)
    for ip, status in [("192.0.2.1", 200), ("192.0.2.2", 429)]:
        r = client.post("/api/auto-fill", json={"text": "demo"}, headers=CONSENT,
                        environ_overrides={"REMOTE_ADDR": ip})
        assert r.status_code == status
    assert len(calls) == 1


def test_credit_debit_on_server(client, monkeypatch):
    calls = fake_model(monkeypatch, '{"overall_score":75}')
    data = {"resume_text": "demo", "user_id": "spoof"}
    assert client.post("/api/analyze-resume", json=data, headers=CONSENT).status_code == 401
    client.post("/api/credits/init", json={})
    for expected in [200, 100, 0]:
        r = client.post("/api/analyze-resume", json=data, headers=CONSENT)
        assert r.status_code == 200 and int(r.headers["X-Credits"]) == expected
    assert client.post("/api/analyze-resume", json=data, headers=CONSENT).status_code == 403
    assert len(calls) == 3


def test_code_storage_attempt_limit_and_scope():
    from services.verify import verify_code
    target = "demo@example.invalid"
    code = create_code(_conn(), target, "bind")
    assert _conn().execute("SELECT code FROM verify_codes").fetchone()[0] != code
    assert not verify_code(_conn(), target, code, "login")[0]
    for _ in range(5):
        assert not verify_code(_conn(), target, "xxxxxx", "bind")[0]
    assert not verify_code(_conn(), target, code, "bind")[0]


def test_mock_mail_verification(client, monkeypatch):
    from backend.api import auth
    from backend.models.verify_code import VerifyCode
    sent = []

    def deliver(email, code, purpose):
        sent.append(code)
        return True, None

    monkeypatch.setattr(config, "SMTP_HOST", "example.invalid")
    monkeypatch.setattr(config, "SMTP_USER", "fake")
    monkeypatch.setattr(auth, "send_email_code", deliver)
    headers = account(client, "verify")
    base = "/api/v1/auth/verify-email/"
    assert client.post(base+"send", headers=headers).status_code == 200
    with app.app_context():
        assert VerifyCode.query.one().code != sent[0]
    for expected in [200, 400]:
        assert client.post(base+"confirm", headers=headers, json={"code": sent[0]}).status_code == expected


def test_reject_invented_pdf_qualification(client, monkeypatch):
    fake_model(monkeypatch, '{"basic":{},"certs":"PMP"}')
    r = client.post("/api/parse-resume-pdf", headers=CONSENT,
                    data={"file": (io.BytesIO(make_pdf(text=True)), "demo.pdf")})
    assert r.status_code == 502


def test_local_site_conversion(client):
    r = client.post("/api/v1/personal-site/generate", json={"resume_data": DEMO})
    assert r.status_code == 200 and r.json["data"]["source"] == "resume_convert"
    assert DEMO["basic"]["name"] in str(r.json)


def test_password_protected_resume(client):
    from backend.models.resume import Resume
    from backend.extensions import db
    headers = account(client, "share")
    rid = client.post("/api/v1/resume/auto-save", headers=headers,
                      json={"resume_data": DEMO}).json["data"]["resume_id"]
    with app.app_context():
        resume = db.session.get(Resume, rid)
        resume.slug = "fiction"
        resume.is_published = True
        resume.set_password("demo-secret")
        db.session.commit()
    path = "/r/fiction"
    assert "pw-error" in client.get(path).text
    assert client.post(path+"/verify", json={"password": "wrong"}).status_code == 403
    assert client.post(path+"/verify", json={"password": "demo-secret"}).json == {"success": True}
    for _ in range(2):
        r = client.get(path)
        assert r.status_code == 200 and "pw-error" not in r.text
        assert "sandbox" in r.headers["Content-Security-Policy"]
    assert "pw-error" in app.test_client().get(path).text


@pytest.mark.parametrize("path,body,reply,key", [
    ("career-advisor", {"user_query": "QA", "type": "offer_compare"}, '{"analysis":"demo"}', "analysis"),
    ("career-advisor", {"user_query": "QA"}, '{"salary_evaluation":"demo"}', "salary_evaluation"),
    ("inject-keywords", {"resume_text": "QA", "missing_keywords": ["QA"]}, "QA", "enhanced_resume"),
    ("polish-resume", {"resume_text": "QA"}, "QA", "polished_text"),
    ("v1/personal-site/generate", {"prompt": "demo"}, '{"blocks":[{"type":"about"}]}', "data"),
])
def test_mock_optional_tools(client, monkeypatch, path, body, reply, key):
    calls = fake_model(monkeypatch, reply)
    r = client.post("/api/"+path, json=body, headers=CONSENT)
    assert r.status_code == 200 and r.json[key] and len(calls) == 1


def test_provider_failure_is_generic(client, monkeypatch, capsys, caplog):
    fake_model(monkeypatch, "")

    def fail(*args, **kwargs):
        raise OSError("PRIVATE_PROVIDER_BODY")

    monkeypatch.setattr(gemini_client.urllib.request, "urlopen", fail)
    r = client.post("/api/auto-fill", json={"text": "demo"}, headers=CONSENT)
    assert r.status_code == 502
    assert "PRIVATE_PROVIDER_BODY" not in (r.text + str(capsys.readouterr()) + caplog.text)
