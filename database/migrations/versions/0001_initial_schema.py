"""Initial schema supporting both PostgreSQL (with pgvector) and MySQL 8.0+.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-09
"""

from pathlib import Path
from alembic import op
from sqlalchemy import text

from app.database import Base
import app.models  # noqa: F401

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        schema_path = Path(__file__).resolve().parents[1] / "schema.sql"
        sql = schema_path.read_text(encoding="utf-8")
        for statement in [s.strip() for s in sql.split(";") if s.strip()]:
            conn.execute(text(statement))
    else:
        Base.metadata.create_all(bind=conn)


def downgrade() -> None:
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        for table in [
            "notifications",
            "audit_logs",
            "escalations",
            "feedback",
            "knowledge_chunks",
            "knowledge_documents",
            "ticket_assignments",
            "support_tickets",
            "messages",
            "conversations",
            "users",
        ]:
            op.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
    else:
        Base.metadata.drop_all(bind=conn)
