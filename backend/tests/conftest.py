"""Pytest fixtures providing an isolated test database and mocked Gemini client."""

import json
from pathlib import Path
import sys
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend/ is on sys.path for imports
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base
import app.models  # noqa: F401
from app.repositories import user_repo
from app.security import hash_password


class MockGeminiClient:
    """Deterministic Gemini mock returning valid structured JSON."""

    def __init__(self, fail_with: Exception | None = None, raw_override: str | None = None):
        self.fail_with = fail_with
        self.raw_override = raw_override
        self.calls: list[str] = []

    def generate_structured_json(self, prompt: str) -> str:
        self.calls.append(prompt)
        if self.fail_with:
            raise self.fail_with
        if self.raw_override is not None:
            return self.raw_override
        return json.dumps(
            {
                "answer": "You can request a refund within 14 days of initial purchase.",
                "issue_category": "Billing",
                "priority": "MEDIUM",
                "sentiment": "NEUTRAL",
                "confidence_score": 0.92,
                "recommended_next_step": "Check your invoice date in Account Settings > Billing.",
                "escalation_recommended": False,
                "can_resolve_automatically": True,
            }
        )


@pytest.fixture()
def db_session(tmp_path: Path):
    """Create a fresh isolated test database per test."""
    db_file = tmp_path / "test_ai_support.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def seeded_users(db_session):
    """Create one CUSTOMER, one AGENT, and one ADMIN user."""
    customer = user_repo.create_user(
        db_session, "Alice Customer", "alice@example.com", hash_password("Secret123!"), "CUSTOMER"
    )
    agent = user_repo.create_user(
        db_session, "Bob Agent", "bob@example.com", hash_password("Secret123!"), "AGENT"
    )
    admin = user_repo.create_user(
        db_session, "Carol Admin", "carol@example.com", hash_password("Secret123!"), "ADMIN"
    )
    return {"customer": customer, "agent": agent, "admin": admin}
