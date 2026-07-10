# SentinelOps — 14-Day Build Plan

Goal: working demo with a real agent loop (not a wrapper), audit trail, human approval gate, and a dashboard — deployed and documented by Day 14.

---

## Day 1 — Project Skeleton & Infra
- Repo init (proper `.gitignore`, README stub, LICENSE)
- Docker Compose: Postgres, Redis, FastAPI service, React service, (Loki/Prometheus if time permits — else defer to Day 3)
- FastAPI skeleton: health check route, structured logging (`structlog`) wired in
- Postgres schema v1: `incidents`, `agent_steps`, `actions_taken`, `users`
- **Deliverable:** `docker-compose up` boots all services cleanly

## Day 2 — Auth & Data Layer
- JWT auth (login/signup), role field (`on_call` vs `viewer`)
- SQLAlchemy models + Alembic migrations for schema v1
- Seed script: fake users, one dummy incident row
- **Deliverable:** authenticated API call returns seeded incident

## Day 3 — Simulated Telemetry
- Faker-based log/metric generator (service down, error spike, latency spike patterns)
- Feed into lightweight Prometheus + Loki, OR flat-file/Postgres time-series if self-hosting is too slow this week (don't burn >1 day on infra fidelity)
- **Deliverable:** generator produces continuous, inspectable fake traffic + at least 3 anomaly patterns on demand

## Day 4 — Detector
- Rolling-window / z-score anomaly detector job (no ML model — explicitly out of scope per spec)
- On trigger: write `incidents` row, status `open`
- **Deliverable:** injecting a synthetic spike creates an incident row within seconds

## Day 5 — Agent Tools (raw, no framework yet)
- Implement as plain Python functions first: `query_logs`, `get_recent_deploys` (mock deploy history table), `get_metric_history`
- Wire into a hand-rolled agent loop (while-loop + tool-call parsing) calling Claude/GPT-4 function-calling
- Log every tool call + result to `agent_steps`
- **Deliverable:** manually triggering an incident produces a multi-step tool-call trace in the DB

## Day 6 — Custom Loop → Evaluate LangGraph
- Finish the hand-rolled loop end-to-end (reasoning → tool call → observation → next step → final hypothesis)
- Port the same logic into LangGraph as a state machine
- Write yourself a short note comparing the two (this becomes your answer to "why LangGraph?" in interviews)
- **Deliverable:** both versions produce equivalent output; LangGraph version is what you keep going forward

## Day 7 — Vector Retrieval
- pgvector setup, `incident_embeddings` table
- Embed root-cause hypotheses/evidence on incident close
- Add `search_past_incidents` tool to the agent
- **Deliverable:** a repeated synthetic incident retrieves its prior occurrence with a similarity score

## Day 8 — Remediation + Approval Gate
- `propose_action` tool (restart pod / rollback / scale — mocked actions against a fake "infra" service)
- Human-in-the-loop gate: action sits in `pending_approval` until an `on_call` user approves/rejects
- `actions_taken` table logs outcome
- **Deliverable:** full pipeline — anomaly → investigation → hypothesis → proposed action → approval → executed/rejected — works via API calls (Postman/curl is fine, no UI yet)

## Day 9 — Resilience & Error Handling
- Retry/backoff on LLM calls and tool calls
- Graceful degradation: agent must emit a partial hypothesis + explicit "tool X failed" note, not crash, if a tool errors
- Basic rate limiting on API routes
- **Deliverable:** killing a tool mid-run (simulate failure) doesn't crash the incident — it degrades and logs the failure

## Day 10 — Frontend: Incident Feed
- React + TS + Tailwind + shadcn/ui scaffold
- WebSocket connection: live incident feed list (status, severity, timestamp)
- Auth flow (login, JWT stored, role-gated UI elements)
- **Deliverable:** dashboard shows incidents appearing live as you trigger synthetic anomalies

## Day 11 — Frontend: Investigation Timeline + Approval UI
- Incident detail view: renders `agent_steps` as a timeline (tool call → input → output)
- Root-cause hypothesis + confidence + evidence citations displayed
- Approve/Reject buttons wired to the approval-gate endpoint
- Recharts: metric graph overlay on the incident detail view
- **Deliverable:** you can watch an agent "think" step by step in the UI and approve/reject its proposed fix

## Day 12 — Tests + Observability
- Pytest: agent loop logic (mock LLM responses), API routes, detector thresholding
- OpenTelemetry traces on the FastAPI app (meta-observability — mention this explicitly in interviews)
- OpenAPI docs cleanup (FastAPI auto-gen, add descriptions)
- **Deliverable:** `pytest` passes with meaningful coverage on agent + API; `/docs` is presentable

## Day 13 — CI/CD + Load Test
- GitHub Actions: lint → test → build image → (deploy on merge to main)
- Locust: basic load test script hitting incident-list and incident-detail endpoints
- Dockerfile hardening (multi-stage build)
- **Deliverable:** green CI badge on repo; locust report saved in repo (`/docs/loadtest.md` or similar)

## Day 14 — Deploy, Polish, Package
- Deploy to Render/Railway/Fly.io (single VM, docker-compose)
- README: architecture diagram, setup instructions, demo GIF/screenshots, the resume bullets baked in as a "highlights" section
- Record a 2–3 min demo video (recruiters watch these; huge signal for near-zero extra cost)
- Sanity-check all three resume bullets are actually true against what you built (LangGraph pipeline, human-in-the-loop audit trail, pgvector RAG)
- **Deliverable:** public repo + live deployed link + demo video, ready to link on resume/LinkedIn

---

## Git Discipline (non-negotiable, given your history)
- Commit daily, at minimum at the end of each day's deliverable
- Commit messages describe *what changed and why*, not "update" / "fix"
- If working solo on this one, don't let it read as another sole-contributor repo if this is a team project — same rule as Team 85: real, incremental, attributable commits

## Cut List (if you fall behind)
Cut in this order without gutting the resume-worthy core: Locust load test → OpenTelemetry tracing → Prometheus/Loki (use flat-file telemetry instead) → LangGraph comparison writeup (keep LangGraph itself, drop the comparison doc) → Recharts polish. Never cut: agent loop, audit trail, approval gate, pgvector retrieval — these three are what make this project different from a CRUD app with a chatbot bolted on.
