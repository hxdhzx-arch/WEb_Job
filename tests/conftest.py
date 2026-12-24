import os
import socket

import pytest

os.environ["FLASK_ENV"] = "testing"
for key in ("GEMINI_API_KEYS", "SENTRY_DSN", "SMTP_HOST", "STRIPE_SECRET_KEY",
            "DATABASE_URL", "RATE_LIMIT_PER_MINUTE", "AI_DAILY_LIMIT"):
    os.environ.pop(key, None)

from app import app
from backend.extensions import db, limiter
from services import database


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail("unexpected network connection")

    monkeypatch.setattr(socket.socket, "connect", offline)
    limiter.reset()
    database._conn().close()
    database._local.c = None
    database.init_db()
    with app.app_context():
        db.drop_all()
        db.create_all()


@pytest.fixture
def client():
    return app.test_client()
