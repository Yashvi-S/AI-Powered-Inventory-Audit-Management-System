# AI-Powered Inventory Audit Management System

An enterprise-grade warehouse inventory audit platform for Indian logistics and e-commerce operations, powered by GenAI for natural-language querying, audit insights, and shrinkage forecasting.

## Features

- **Conversational AI Assistant** — Ask inventory/audit questions in plain English; the system converts to safe SQL, executes against SQLite, and returns AI-summarized answers with suggested follow-ups.
- **Real-Time Audit Workflow** — Start / pause / complete audits with progress tracking, evidence-URL discrepancy logging, and live WebSocket updates.
- **Dashboard** — 8 KPIs, discrepancy trends, warehouse variance, audit status, problematic SKUs, category mix, activity feed.
- **Analytics** — AI-generated daily summary, per-warehouse shrinkage risk scores (DeepSeek-R1 reasoning), recurring problematic SKUs, high-priority alerts.
- **Inventory** — Filterable / searchable table with physical-vs-system quantity edit; auto-creates discrepancy logs on variance.
- **Multi-Agent LLM Pipeline** — Summarizer (DeepSeek-V3) + Action Recommender (GPT-4o-mini) run in parallel via `asyncio.gather`.
- **Synthetic Data** — 6 Indian warehouses (Mumbai, Pune, Bengaluru, Delhi-NCR, Hyderabad, Chennai), 18 categories, ~300 products inspired by the Olist e-commerce structure, with realistic discrepancies seeded.

## Tech Stack

**Backend:** Python 3.12, FastAPI 0.115, SQLite, AsyncOpenAI via GenAILab TCS gateway, JWT auth, WebSockets.
**Frontend:** Next.js 14.2.29, React 18.3, TypeScript, Tailwind CSS, Recharts, Zustand, Axios.

## Run

### Backend

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.

## Demo Credentials

| Username  | Password       | Role     |
|-----------|----------------|----------|
| `dev`     | `developer123` | admin    |
| `auditor` | `auditor123`   | auditor  |
| `manager` | `manager123`   | manager  |

(Login also accepts `dev@example.ai` etc. as email format.)

## Sample Questions for the AI Assistant

- "Show all discrepancies in Mumbai warehouse"
- "Which SKUs have repeated audit failures?"
- "What is the current audit completion percentage?"
- "Generate today's audit summary"
- "Which warehouse has the highest stock variance?"
- "Show high-value missing inventory"

## Architecture Notes

- **LLM Gateway:** GenAILab TCS (`https://genailab.tcs.in/v1`) with SSL `verify=False`. Single shared `AsyncOpenAI` client via `@lru_cache`. Every call has a primary + fallback model chain.
- **SQL Safety:** Generated SQL is regex-validated to allow only `SELECT` / `WITH` statements; INSERT/UPDATE/DELETE/DROP/etc. are blocked.
- **Guardrails:** Out-of-context questions are politely redirected to the inventory-audit domain.
- **WebSocket Streaming:** Client opens WS at `/ws/{session_id}?token=...` *before* POSTing to `/api/chat`; backend streams progress events (`understanding_query` → `querying_database` → `generating_insights` → `complete`).
- **Database:** SQLite with indexes on `sku_id`, `warehouse_id`, `severity`, `audit_id`, and `discrepancy_logs.resolved`.

## Folder Structure

```
inventory-audit-system/
├── backend/
│   ├── main.py
│   ├── .env
│   ├── requirements.txt
│   ├── agents/        # sql_agent.py, insights_agent.py
│   ├── api/           # auth, inventory, audits, dashboard, chat, websocket
│   ├── models/        # Pydantic schemas
│   ├── services/      # llm_client, database, data_seeder, websocket_manager
│   └── utils/         # auth (JWT + hashing)
└── frontend/
    ├── package.json
    ├── tailwind.config.js
    └── src/
        ├── app/       # login, dashboard, inventory, audits, chat, analytics
        ├── components/ # AppShell
        └── lib/       # api, authStore, utils
```
