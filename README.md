# SentinelOps

AI agent for autonomous DevOps incident response. Watches logs/metrics,
detects anomalies, investigates root cause using a tool-calling agent,
and proposes remediations through a human-in-the-loop approval gate.

> Status: Day 1 of a 14-day build. This is infra + skeleton only —
> no agent, no detector, no frontend dashboard yet. Those land Day 3+.

## Day 1 scope (this commit)

- Docker Compose: Postgres, Redis, FastAPI backend, React frontend
- Postgres schema v1: `users`, `incidents`, `agent_steps`, `actions_taken`, `deploys`
- FastAPI skeleton with structured logging (`structlog`) and a `/health` check
- Minimal React app that confirms it can reach the backend

## Quickstart

```bash
cp backend/.env.example backend/.env
docker-compose up --build
```

Then check:
- Backend health: http://localhost:8000/health
- Backend docs (OpenAPI): http://localhost:8000/docs
- Seeded incidents: http://localhost:8000/incidents
- Frontend smoke test: http://localhost:5173

Expected `/health` response:
```json
{
  "status": "ok",
  "database": "connected",
  "service": "sentinelops-backend"
}
```

## Architecture (target, full build)

```
React dashboard  <-- WebSocket -->  FastAPI backend  <-->  Postgres (+ pgvector)
                                          |
                                     Celery + Redis
                                          |
                                   Agent Orchestrator (LangGraph)
                                          |
                        tools: query_logs, get_recent_deploys,
                               get_metric_history, search_past_incidents,
                               propose_action
```

## Build plan

See `docs/14-day-plan.md` for the full day-by-day roadmap.

## Tech stack

- **Frontend:** React, TypeScript, TailwindCSS (added Day 10), shadcn/ui, Recharts
- **Backend:** FastAPI, SQLAlchemy, Alembic, Celery + Redis
- **Agent:** hand-rolled loop first (Day 5), then LangGraph (Day 6)
- **LLM:** Claude / GPT-4-class via API, function-calling
- **DB:** PostgreSQL + pgvector (Day 7)
- **Auth:** JWT + role-based access (Day 2)
- **CI/CD:** GitHub Actions (Day 13)

## Repo hygiene

Commits are made daily against real, incremental deliverables — no
squashed end-of-project dumps. See `docs/14-day-plan.md` for what each
day's commit should contain.
