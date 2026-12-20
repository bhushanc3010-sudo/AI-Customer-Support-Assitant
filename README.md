# AI-Powered Customer Support Assistant

A production-oriented Customer Support Assistant built with **FastAPI**, **Streamlit**, **Neon PostgreSQL (`pgvector`)**, **SQLAlchemy + Alembic**, **Argon2 + JWT RBAC**, and **Google Gemini API** (Free Tier).

## Key Features
- **Role-Based Access Control (RBAC)**: Separate portals and backend-enforced permissions for `CUSTOMER`, `AGENT`, and `ADMIN`.
- **RAG Knowledge Base**: Upload PDF (PyMuPDF), TXT, and Markdown documents; chunk, embed (`gemini-embedding-001`), and search via `pgvector` cosine similarity with source citations.
- **Structured Gemini AI**: Multi-turn context-aware answers with Pydantic-validated issue classification (`category`, `priority`, `sentiment`, `confidence_score`, `escalation_recommended`).
- **Ticket Lifecycle & Human Handoff**: Customer-confirmed ticket creation, duplicate prevention, `OPEN → ASSIGNED → IN_PROGRESS → PENDING → RESOLVED → CLOSED` workflow, escalations, and in-app notifications.
- **Analytics Dashboard**: Live PostgreSQL KPIs and Plotly visualizations.

## Architecture

```mermaid
flowchart LR
    UI["Streamlit UI"] --> API["FastAPI Backend"]
    API --> Gemini["Google Gemini API"]
    API --> PG[("Neon PostgreSQL + pgvector")]
```

## Setup & Startup Instructions

1. **Install dependencies**:
   ```bash
   pip install -r backend/requirements.txt
   pip install -r frontend/requirements.txt
   ```

2. **Configure `.env`**:
   Copy `.env.example` to `.env` and set:
   - `GEMINI_API_KEY` (from Google AI Studio)
   - `GEMINI_MODEL=gemini-3.8-flash` (or `gemini-2.5-flash`)
   - `EMBEDDING_MODEL=gemini-embedding-001`
   - `DATABASE_URL` (your Neon PostgreSQL connection string with `sslmode=require`)
   - `JWT_SECRET_KEY` (a strong random secret)

3. **Run Database Migrations**:
   ```bash
   alembic upgrade head
   ```

4. **Start the FastAPI Backend** (from `backend/`):
   ```bash
   uvicorn app.main:app --reload
   ```

5. **Start the Streamlit Frontend** (from `frontend/`):
   ```bash
   streamlit run app.py
   ```

6. **Run Automated Tests**:
   ```bash
   python -m pytest backend/tests -v
   ```
