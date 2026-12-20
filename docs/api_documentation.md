# API Documentation (FastAPI)

Base URL: `http://127.0.0.1:8000/api/v1` (Interactive Swagger UI at `/docs`).

## Authentication
- `POST /auth/register` — Register a new `CUSTOMER` account.
- `POST /auth/login` — Authenticate and receive JWT access token.
- `POST /auth/logout` — Revoke active JWT token.
- `GET /auth/me` — Get current user profile.

## Chatbot & Feedback
- `POST /chat/message` (`CUSTOMER`) — Send a message, retrieve RAG context, and return `ChatTurnResponse`.
- `GET /chat/conversations` — List customer's conversations (or all for `AGENT`/`ADMIN`).
- `GET /chat/conversations/{id}/messages` — Retrieve conversation messages.
- `POST /chat/conversations/{id}/confirm-resolved` (`CUSTOMER`) — Confirm AI resolution.
- `POST /chat/feedback` (`CUSTOMER`) — Submit 1–5 rating and comment.

## Tickets & Escalations
- `POST /tickets` (`CUSTOMER`) — Create ticket (requires `confirmed_by_customer=true`).
- `GET /tickets` — Role-scoped ticket listing with `status`, `priority`, `category`, `search`.
- `POST /tickets/{id}/assign` (`ADMIN`) — Assign/reassign ticket to an agent.
- `PATCH /tickets/{id}/status` — Update status, resolution notes, or classification.
- `POST /tickets/{id}/reply` (`AGENT`, `ADMIN`) — Reply or add internal note.
- `POST /tickets/escalations` — Escalate conversation to human support.

## Knowledge Base, Admin & Analytics
- `POST /knowledge/upload` (`ADMIN`) — Upload and ingest PDF/TXT/MD.
- `GET /knowledge/documents` (`ADMIN`, `AGENT`) — List documents.
- `POST /knowledge/documents/{id}/reprocess` (`ADMIN`) — Reprocess document.
- `POST /knowledge/documents/{id}/deactivate` (`ADMIN`) — Deactivate document.
- `POST /admin/users` / `GET /admin/users` (`ADMIN`) — Manage users.
- `GET /admin/audit-logs` (`ADMIN`) — View audit trail.
- `GET /analytics/summary` (`ADMIN`, `AGENT`) — Live KPIs and chart data.
- `GET /notifications` — List in-app notifications.
