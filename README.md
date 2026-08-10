# Intelligent Marketing Agent

Prototype for the project proposal: **Design and Implementation of an Intelligent Marketing Agent for Automatic Content Creation Using Client-Provided Advertising Domains**.

The application is organized with Clean Architecture so the core marketing workflow can be tested without depending on web frameworks, databases, vector stores, or model providers.

## Proposed Workflow

1. Ingest client domain documents such as brand guidelines, product sheets, approved claims, FAQs, and policy documents.
2. Parse, clean, chunk, tag, and index source passages in a searchable knowledge base.
3. Run an agent workflow: plan, retrieve, draft, validate, revise, and export.
4. Generate at least two marketing formats: social captions and marketing emails.
5. Return citations, validation summaries, and audit logs for human review.
6. Evaluate outputs against a prompt-only baseline using grounding, brand fit, channel fit, and drafting time.

## Project Structure

```text
backend/
  src/marketing_agent/
    domain/          Enterprise entities and domain rules
    application/     Use cases and ports
    infrastructure/  FastAPI routes, storage, retrieval, model, and export adapters
frontend/
  src/
    domain/          UI-side types
    application/     UI workflows
    infrastructure/  API client
    presentation/    Pages, components, and styles
docs/
  architecture/      Clean architecture notes
  evaluation/        Metrics and rubric
  requirements/      Functional and non-functional requirements
data/
  sample_domains/    Example client knowledge bases for evaluation
```

## Run Everything With One Command

After completing the backend and frontend installation once, run this from the project root:

```powershell
cd "D:\Softwarica folder\Year_3\sem6\AI marketing agent"
npm start
```

This starts FastAPI on `http://127.0.0.1:8001` and Vite on `http://localhost:5173`. Press `Ctrl+C` to stop both services.

If this is the first run, install the frontend dependencies first:

```powershell
npm --prefix frontend install
```

## Backend Quick Start

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn marketing_agent.main:app --reload --port 8001
```

The backend is Python/FastAPI, so do not run `npm run dev` inside `backend`.
Open `http://127.0.0.1:8001/health` in a browser, or check it from PowerShell with:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
```

Campaigns, generated assets, approval states, and version history are persisted. For a zero-setup local run, set `DATABASE_URL=sqlite+pysqlite:///./ima.db` in `backend/.env`. To use PostgreSQL:

```powershell
cd "D:\Softwarica folder\Year_3\sem6\AI marketing agent"
docker compose up -d postgres
```

Then keep this value in `backend/.env`:

```dotenv
DATABASE_URL=postgresql+psycopg://ima:ima@localhost:5432/ima
ASSET_STORAGE_PATH=./storage/assets
```

## Frontend Quick Start

Run this in a second PowerShell terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173/campaigns`. A generated campaign is automatically saved as a draft. It can then be customized, submitted for review, approved, reopened later, and exported from the saved campaign library.
