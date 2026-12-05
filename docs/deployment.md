# Deployment runbook (for H6, public deployment)

Goal: the product reachable at a public link for the evaluation period. Everything runs from the repository with Docker; no step needs
a secret in the repository.

## 1. What runs
| Service | Image | Port | Notes |
|---|---|---|---|
| `frontend` | `frontend/Dockerfile` (Next.js) | 3000 | `PUBLIC_API_URL` is baked in at build time: the address the **browser** uses for the API |
| `backend` | `backend/Dockerfile` (FastAPI + Playwright) | 8000 | runs migrations and loads Dashboard B tasks/personas on start |
| `dashboard-a` | `dashboards/dashboard_a_clinic/Dockerfile` | 3001 | clinic portal (synthetic data) |
| `dashboard-b` | `dashboards/dashboard_b_course/Dockerfile` | 5002 | course portal (synthetic data), clean version |
| `db` | `pgvector/pgvector:pg16` | 5432 | or use a hosted PostgreSQL with pgvector (e.g. Supabase) and set `DATABASE_URL` |

## 2. One-command start (any machine with Docker)
```bash
git clone https://github.com/Taha-tech05/RoleLens && cd RoleLens
cp .env.example .env          # set LLM_PROVIDER, OPENAI_BASE_URL, OPENAI_API_KEY, LLM_MODEL (and POSTGRES_PASSWORD)
docker compose up --build -d
curl http://localhost:8000/health        # {"status":"ok","database":"ok",...}
```
UI http://localhost:3000, API docs http://localhost:8000/docs.

## 3. Public deployment on one VM (about 2 vCPU / 4 GB RAM; the backend container runs headless Chromium)
1. Create a Linux VM (any provider or a university machine), install Docker + the compose plugin, open ports 80/443 only.
2. Clone the repository, create `.env` on the server (never commit it). For the public URL set `PUBLIC_API_URL=https://api.<your-domain>` before building the frontend.
3. Put a reverse proxy with automatic HTTPS in front. Minimal Caddy file (`/etc/caddy/Caddyfile`):
   ```
   rolelens.<your-domain> {
       reverse_proxy localhost:3000
   }
   api.<your-domain> {
       reverse_proxy localhost:8000
   }
   ```
   Do **not** expose ports 5432, 3001 or 5002 publicly unless you want the dashboards open to everyone (they contain only synthetic data and demo logins, but A has no real authentication).
4. Basic login: add `basicauth` to the Caddy site block (or restrict by IP) so the demo is not open to the world. Set `CORS_ORIGINS=https://rolelens.<your-domain>` in `.env`.
5. `docker compose up --build -d`, then check `https://api.<your-domain>/health`.

## 4. Configuration (environment variables, see `.env.example`)
`DATABASE_URL`, `LLM_PROVIDER` (`openai` works for OpenRouter and Groq), `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `LLM_MODEL`, `LLM_MODEL_VERSION`,
`STEP_BUDGET` (35), `RUN_TOKEN_BUDGET`, `EXPERIMENT_COST_CAP_USD` (spend guard per experiment), `CORS_ORIGINS`, `PUBLIC_API_URL`.

## 5. Operations
* **Logs:** `docker compose logs -f backend`; model calls are in the `llm_calls` table and at `GET /evaluation/llm-calls`.
* **Cost control:** per-run step/token caps and the per-experiment spend cap stop runs cleanly; interrupted experiments resume (`POST /experiments/{id}/start`).
* **Backup:** `docker compose exec db pg_dump -U rolelens rolelens > backup.sql`.
* **Reset a dashboard:** A: `POST http://dashboard-a:3001/api/reset`; B: restart `dashboard-b` (it reseeds on start).
* **Updating:** `git pull && docker compose up --build -d`.

## 6. Pre-demo checklist
- [ ] `/health` is ok; UI loads; Results tab shows data
- [ ] both dashboards open in the Dashboards tab
- [ ] one run completes from the UI (Setup then Run) and its trace and screenshots are visible
- [ ] LLM key valid and credit remaining; spend cap set
- [ ] `python scripts/scan_secrets.py` reports 0 findings
