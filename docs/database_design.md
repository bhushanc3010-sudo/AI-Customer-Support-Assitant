# Database Design — Neon PostgreSQL & pgvector

All 10 core tables + `notifications` use UUID primary keys, UTC timestamps (`TIMESTAMPTZ`), foreign keys, and indexes. Full DDL is in `database/schema.sql` and managed via Alembic (`database/migrations/`).

```mermaid
erDiagram
    users ||--o{ conversations : starts
    users ||--o{ messages : sends
    users ||--o{ support_tickets : creates
    users ||--o{ knowledge_documents : uploads
    users ||--o{ feedback : submits
    users ||--o{ audit_logs : triggers
    conversations ||--o{ messages : contains
    conversations ||--o{ support_tickets : links
    conversations ||--o{ feedback : receives
    conversations ||--o{ escalations : triggers
    support_tickets ||--o{ ticket_assignments : tracks
    knowledge_documents ||--o{ knowledge_chunks : splits_into
```
