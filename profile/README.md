<div align="center">

<img src="https://raw.githubusercontent.com/gymhub-org/.github/main/profile/gymhub-logo.svg" alt="GymHub logo" width="96" />

# GymHub

**Personal fitness platform — workout tracking, performance analytics, health data sync, Google Calendar integration and an AI coach**

[![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-prod-4169E1?style=flat&logo=postgresql&logoColor=white)](https://www.postgresql.org/)

[**Live demo → gymhub.ivansevill.com**](https://gymhub.ivansevill.com)

</div>

---

## What is GymHub?

GymHub is a full-stack personal fitness app built to bridge the gap between raw workout logs and actionable training insight. It stores workouts and exercise sets, syncs activity and sleep data from the user's wearable (Fitbit, migrating to the Google Health API), mirrors sessions to Google Calendar, and surfaces everything through an analytics dashboard and an AI assistant.

---

## Repositories

| Repository | What it holds |
|---|---|
| [**gymhub-backend**](https://github.com/gymhub-org/gymhub-backend) | FastAPI REST API, SQLAlchemy models, Google Calendar and health-data integrations |
| [**gymhub-frontend**](https://github.com/gymhub-org/gymhub-frontend) | React + Vite + TypeScript single-page app |
| [**gymhub-ai**](https://github.com/gymhub-org/gymhub-ai) | AI chat server (Gemini) and the GymHub MCP server |

Roadmap, status and project-wide docs: [`docs/roadmap.md`](https://github.com/gymhub-org/.github/blob/main/docs/roadmap.md).

---

## Architecture

```
Browser (React SPA)
    │  REST + JSON                       SSE chat
    ▼                                        ▼
FastAPI backend (Python)  ◄──REST──  AI server (Gemini) ── stdio ──► MCP server
    │
    ├── SQLAlchemy ORM
    │       ├── SQLite (local dev)
    │       └── PostgreSQL (production, self-hosted via Dokploy)
    │
    ├── Google Calendar API  ← bidirectional workout ↔ calendar event sync
    └── Health provider      ← Fitbit today, Google Health API next
```

- The **backend** is the only component that touches the database.
- The **AI server** and the **MCP server** reach all data through the backend REST API, authenticated with the user's JWT.
- Auth is **Google OAuth 2.0** sign-in; the backend issues its own short-lived JWT.

---

## Features

- **Workouts** — log exercises and sets; every workout maps 1:1 to a Google Calendar event and round-trips through it.
- **Analytics dashboard** — KPI cards, volume trend, training frequency, muscle balance, weight progress per exercise, session-duration histogram, built on nine analytical chart patterns.
- **Health** — daily activity and sleep (stages, efficiency), heart rate and calories linked to each workout, GPS routes on a map.
- **Calendar** — custom month grid with day detail, planning of future workouts and cardio upload.
- **Exercise library** — muscle-group filters, YouTube videos and Pexels images, plus a request flow for new exercises.
- **Records** — personal records per exercise, derived on the fly.
- **AI coach** — Gemini chat with persistent memory that queries your own training data through MCP tools.
- **Admin settings** — exercise management and root-only data tools.

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend | FastAPI, SQLAlchemy 2.x, Pydantic, Python 3.14 |
| Database | SQLite (dev), PostgreSQL (prod) |
| Auth | Google OAuth 2.0 + JWT (HS256) |
| Frontend | React 19, Vite, TypeScript 5, Tailwind CSS v4 |
| Frontend libraries | TanStack Query, Recharts, Framer Motion, Lucide React |
| AI | Gemini, Model Context Protocol (MCP) |
| Tooling | Ruff (Python), Prettier (TypeScript), pytest, Vitest |
| Hosting | Self-hosted VPS with Dokploy |

---

## Getting started

Each repository has its own run and test instructions in its `README.md`:

```bash
# Backend
git clone https://github.com/gymhub-org/gymhub-backend && cd gymhub-backend
cp .env.example .env   # fill in credentials
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000   # → http://localhost:8000/docs

# Frontend (separate terminal)
git clone https://github.com/gymhub-org/gymhub-frontend && cd gymhub-frontend
cp .env.example .env
npm ci && npm run dev                        # → http://localhost:5173
```

---

## License

MIT
