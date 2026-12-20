# System Architecture

## Overview
The **AI-Powered Customer Support Assistant** is a multi-tier SaaS application separating the Streamlit frontend, FastAPI backend, Google Gemini AI & RAG pipeline, and Neon PostgreSQL (`pgvector`) database.

## Architecture Diagram

```mermaid
flowchart TB
    User["Customer / Support Agent / Admin"] --> UI["Streamlit Frontend (frontend/app.py)"]
    UI -->|REST + JWT Bearer| API["FastAPI Backend (backend/app/main.py)"]
    API --> Auth["Argon2 + JWT + RBAC"]
    API --> Chat["Chatbot & Classification Service"]
    API --> RAG["RAG Pipeline (PyMuPDF + Chunking + Embeddings)"]
    API --> Tickets["Ticket Lifecycle & Escalation Service"]
    API --> Analytics["PostgreSQL Analytics Service"]

    Chat --> Gemini["Google Gemini API (Free Tier)"]
    RAG --> Embed["Gemini Embedding / Local Fallback"]
    RAG --> DB[("Neon PostgreSQL + pgvector")]
    Auth --> DB
    Tickets --> DB
    Analytics --> DB
```
