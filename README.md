# Intelligent Marketing Agent (IMA)

IMA is a full-stack university project for creating website-grounded marketing campaigns. A user supplies a public business website, reviews the extracted Business DNA, describes a campaign, and receives editable social poster concepts that can be saved, reviewed, approved, versioned, downloaded, and exported.

The project supports the proposal **Design and Implementation of an Intelligent Marketing Agent for Automatic Content Creation Using Client-Provided Advertising Domains**. It uses Clean Architecture to separate business rules, application use cases, external services, persistence, and presentation.

## Project Objectives

- Reduce the time required to understand a client's brand and prepare campaign assets.
- Ground campaign content in evidence obtained from the client's website.
- Extract reusable brand identity information such as colors, fonts, logo, tone, audience, values, and visual style.
- Generate multiple campaign concepts from one user brief.
- Keep a human in control through review, customization, approval, undo, version history, and export.
- Preserve generated campaigns and assets so work survives browser refreshes and backend restarts.

## Current User Flow

1. Sign up or log in.
2. Enter a public website URL on the onboarding page.
3. Wait while IMA crawls and analyzes the website.
4. Review and optionally edit the generated Business DNA.
5. Approve the Business DNA and open the campaign workspace.
6. Enter a focused campaign description, select an aspect ratio, and provide a call to action.
7. Generate three campaign poster suggestions.
8. Customize campaign copy or regenerate the selected visual in another format.
9. Undo copy and format changes when required.
10. Save the campaign, move it through review and approval states, download posters, or export campaign details.

## Implemented Features

### Authentication and profile

- Account registration, login, logout, and session restoration.
- Bearer-token authentication for protected API routes.
- Editable display name, organization, job title, biography, and avatar color.
- Passwords are hashed; raw passwords are not stored.

### Business DNA

- Website analysis using the configured Gemini text model.
- Extraction of business name, brand tone, target audience, summary, colors, fonts, logo, visual style, and brand values.
- Website image discovery for campaign reference photography.
- Review and editing before campaign creation.
- Generated Brand Book view containing identity, palette, typography, language, and values.

### Campaign generation

- User-controlled campaign description, CTA, and output format.
- Supported aspect ratios: `1:1`, `4:5`, `9:16`, and `16:9`.
- Three poster suggestions per generation request.
- Website photographs, extracted colors, fonts, logo, and Business DNA are supplied as generation context.
- Gemini image generation when the configured model and quota are available.
- Local SVG poster fallback when image generation is unavailable or quota-limited.
- Multi-step progress feedback for Business DNA, concept creation, and campaign persistence.

### Customization and lifecycle

- Edit headline, message, CTA, colors, creative direction, and format.
- Format regeneration recomposes the same selected poster rather than selecting another concept.
- Undo support for unsaved edits and saved asset versions.
- Persistent campaign library and asset storage.
- Version history with change notes and timestamps.
- Campaign states: `draft`, `needs_review`, `approved`, `scheduled`, `published`, and `archived`.
- Poster download and Markdown campaign export.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic |
| AI | Google Gemini text and image models |
| Database | SQLite by default; PostgreSQL supported |
| ORM | SQLAlchemy 2 |
| Asset processing | Pillow and local filesystem storage |
| Retrieval prototype | In-memory document repository and simple vector store |
| Testing | Pytest |

## Clean Architecture

The backend dependency direction is:

```text
Domain <- Application <- Infrastructure/API
```

- `domain`: entities, campaign state rules, brand rules, and channel constraints.
- `application`: use cases, DTOs, and ports that describe required repositories and gateways.
- `infrastructure`: FastAPI routes, Gemini and rule-based gateways, SQLAlchemy repositories, authentication, website extraction, local asset storage, retrieval, and exporters.
- `presentation`: React pages, components, interaction state, and the application design system.

```text
backend/
  src/marketing_agent/
    domain/                 Entities and domain services
    application/            Use cases, DTOs, and ports
    infrastructure/
      api/                  FastAPI routes and dependencies
      auth/                 Password and session services
      config/               Environment settings
      llm/                  Gemini and rule-based gateways
      persistence/          SQLAlchemy models and repositories
      retrieval/            Prototype vector retrieval
      storage/              Generated asset storage
      exporters/            Campaign export adapters
frontend/
  src/
    app/                    Routing and application shell
    domain/                 Frontend domain types and local state helpers
    application/            Frontend workflows
    infrastructure/api/     Backend API client
    presentation/           Pages, components, and CSS
docs/
  architecture/             Additional architecture notes
  evaluation/               Evaluation rubric
  requirements/             Functional and non-functional requirements
data/sample_domains/        Sample evaluation data
scripts/                    One-command startup scripts
```

## Persistence Model

SQLAlchemy currently defines these tables:

- `users`
- `user_sessions`
- `businesses`
- `brand_dna_versions`
- `campaigns`
- `campaign_assets`
- `campaign_versions`
- `performance_metrics`

Current persistence boundaries are important for documentation:

- Users, sessions, businesses, campaigns, generated assets, campaign status, and asset versions use SQLAlchemy and local asset storage.
- SQLite is the default development database (`backend/ima.db` when the backend runs from its folder).
- PostgreSQL can be enabled through `DATABASE_URL`.
- Reviewed Business DNA is currently cached by website URL in browser `localStorage`.
- Ingested domain documents, audit entries, and prototype vector retrieval are currently in memory and reset when the backend restarts.
- Performance metric models exist, but production analytics ingestion and optimization are not yet connected.

## Prerequisites

- Windows PowerShell
- Node.js 18+ and npm
- Python 3.11+
- A Gemini API key for AI-generated Brand DNA and images
- Optional: Docker Desktop for local PostgreSQL

## First-Time Installation

From the project root:

```powershell
cd "D:\Softwarica folder\Year_3\sem6\AI marketing agent"
npm --prefix frontend install

cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
```

Open `backend/.env` and add your own Gemini API key. Never place a real key in `.env.example`, screenshots, commits, or documentation.

## Environment Configuration

Example `backend/.env`:

```dotenv
APP_NAME=Intelligent Marketing Agent
APP_ENV=development
GEMINI_API_KEY=your_private_api_key
GEMINI_TEXT_MODEL=gemini-3.5-flash
GEMINI_IMAGE_MODEL=gemini-3.1-flash-image
VECTOR_STORE_PROVIDER=in_memory
LLM_PROVIDER=rule_based
DATABASE_URL=sqlite+pysqlite:///./ima.db
ASSET_STORAGE_PATH=./storage/assets
```

Notes:

- The backend loads `.env` relative to the backend working directory.
- A non-empty `GEMINI_API_KEY` selects the Gemini gateway; without it, supported text workflows use the rule-based gateway.
- Model availability depends on the Gemini account, API version, region, and quota.
- `ASSET_STORAGE_PATH` contains generated campaign files and should be writable.

## Run the Complete Project

The project root does not define `npm run dev`. Use:

```powershell
cd "D:\Softwarica folder\Year_3\sem6\AI marketing agent"
npm start
```

This starts or reuses:

- Frontend: `http://localhost:5173`
- Backend: `http://127.0.0.1:8001`
- FastAPI documentation: `http://127.0.0.1:8001/docs`
- Health endpoint: `http://127.0.0.1:8001/health`

Press `Ctrl+C` to stop services started by the command.

### Run services separately

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn marketing_agent.main:app --reload --port 8001
```

Frontend, in another terminal:

```powershell
cd frontend
npm run dev
```

Do not run `npm run dev` inside `backend`; it is a Python project and has no `package.json`.

## PostgreSQL Option

Start the included PostgreSQL service from the project root:

```powershell
docker compose up -d postgres
```

Then set:

```dotenv
DATABASE_URL=postgresql+psycopg://ima:ima@localhost:5432/ima
```

The credentials in `compose.yaml` are development defaults and must not be used for production.

## Frontend Routes

| Route | Purpose |
|---|---|
| `/login` | Existing-user authentication |
| `/signup` | Account registration |
| `/` | Website onboarding and brand analysis entry |
| `/business-dna` | Business DNA analysis, review, and editing |
| `/overview` | Workspace summary and shortcuts |
| `/campaigns` | Campaign generation, customization, lifecycle, and library |
| `/brand-book` | Generated brand identity reference |
| `/profile` | Account profile management |

The campaigns route is guarded until Business DNA has been reviewed for the selected website.

## Main API Endpoints

All routes below use the `/api` prefix unless stated otherwise. Protected routes expect `Authorization: Bearer <token>`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Backend health check (no `/api` prefix) |
| `POST` | `/auth/signup` | Create an account |
| `POST` | `/auth/login` | Create a session |
| `GET` | `/auth/me` | Restore the current user |
| `PATCH` | `/auth/profile` | Update profile details |
| `POST` | `/auth/logout` | End the current session |
| `POST` | `/gemini/brand-dna` | Analyze a website and return structured Brand DNA |
| `POST` | `/gemini/feedback` | Review a draft against client demand and brand context |
| `POST` | `/gemini/poster` | Generate one campaign poster |
| `POST` | `/gemini/poster-suggestions` | Generate three poster concepts |
| `POST` | `/domains/documents` | Ingest a domain document into prototype retrieval |
| `POST` | `/content/generate` | Generate grounded channel content |
| `POST` | `/businesses/ensure` | Find or create a business record |
| `POST` | `/campaigns` | Create a persistent campaign |
| `GET` | `/campaigns` | List campaigns, optionally by business |
| `GET` | `/campaigns/{id}` | Retrieve one campaign |
| `POST` | `/campaigns/{id}/assets` | Save a generated asset |
| `PUT` | `/campaigns/{id}/assets/{assetId}` | Update and version an asset |
| `POST` | `/campaigns/{id}/assets/{assetId}/undo` | Restore the previous asset version |
| `PATCH` | `/campaigns/{id}/status` | Apply a valid lifecycle transition |
| `GET` | `/campaigns/{id}/versions` | List campaign asset history |
| `GET` | `/campaigns/{id}/export` | Download campaign Markdown |
| `GET` | `/assets/{assetId}/content` | Read stored asset content |

## Campaign State Rules

```text
draft        -> needs_review, archived
needs_review -> draft, approved, archived
approved     -> draft, scheduled, published, archived
scheduled    -> approved, published, archived
published    -> archived
archived     -> draft
```

The backend validates transitions. Invalid transitions return HTTP `409`.

## Testing and Quality Checks

Run backend tests from the project root:

```powershell
npm test
```

Run the frontend production build:

```powershell
npm run build
```

The current test suite covers authentication, campaign persistence, content validation, and website image extraction. Future test coverage should include mocked Gemini failures, crawler security, browser user flows, responsive screenshots, API authorization boundaries, and retry behavior.

## Troubleshooting

### `npm error Missing script: "dev"` from the project root

Use `npm start`. The root package intentionally exposes `start`, not `dev`. Use `npm run dev` only inside `frontend`.

### Backend reports missing `package.json`

The backend is Python. Start it with Uvicorn, not npm:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn marketing_agent.main:app --reload --port 8001
```

### Port 5173 or 8001 is already in use

`npm start` reuses a compatible running IMA service. If another application owns the port, inspect it with:

```powershell
Get-NetTCPConnection -LocalPort 5173 -State Listen
Get-NetTCPConnection -LocalPort 8001 -State Listen
```

Stop only the process you identify as unnecessary, then run `npm start` again.

### A URL typed directly into PowerShell is not recognized

Open it in a browser, or use:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
```

### Gemini returns `429 RESOURCE_EXHAUSTED`

The API quota has been reached. Wait for the reported retry period, reduce repeated generation, select a model available to the account, or enable billing. The project includes cooldown handling and a local SVG poster fallback for some image-quota failures.

### Frontend says the backend is unreachable

1. Confirm `Invoke-RestMethod http://127.0.0.1:8001/health` returns an OK response.
2. Confirm the backend terminal has no startup exception.
3. Confirm the frontend is running on port `5173`, which is allowed by backend CORS.
4. Confirm `backend/.env` exists and the virtual environment dependencies are installed.

## Security and Ethical Considerations

- Keep API keys and database credentials out of version control.
- Require explicit human approval before publishing AI-created marketing claims.
- Verify generated facts, dates, prices, accreditation statements, and offers.
- Use only website images that the client owns or has permission to reuse.
- Add SSRF protection before allowing unrestricted production website crawling.
- Add MIME type, file-size, and image-dimension validation for production uploads.
- Add rate limiting, ownership checks, secure cookies or hardened token storage, secret rotation, and audit retention before deployment.
- Record source and licensing information for every externally sourced image.

## Current Limitations

- Gemini output quality and availability depend on model access and quota.
- Website crawling varies according to site structure, JavaScript rendering, robots rules, and anti-bot controls.
- Business DNA review state is browser-local rather than fully synchronized to the database.
- Document retrieval and audit repositories are in memory.
- Asset storage uses the local filesystem rather than object storage.
- Campaign ownership authorization requires additional production hardening.
- Publishing to advertising or social platforms is not implemented.
- Analytics tables exist, but live metrics and AI optimization are not connected.
- Automated database migrations are not yet configured.

## Recommended Future Work

1. Persist Business DNA versions and evidence citations through a dedicated API.
2. Add Alembic database migrations and production PostgreSQL configuration.
3. Move generated assets to S3-compatible object storage.
4. Add background jobs, retries, cancellation, and progress events for AI generation.
5. Add secure website crawling, sitemap discovery, internal-page selection, and citation tracking.
6. Generate a complete package: posters, captions, email copy, landing-page content, hashtags, and calendar.
7. Add team roles, campaign comments, reviewers, and approval notifications.
8. Add export or paused-draft publishing integration for one marketing platform.
9. Collect impressions, clicks, CTR, conversions, cost, and cost per lead.
10. Compare creative variants and recommend which campaign to stop, continue, or improve.

## Suggested Report and Documentation Structure

This README can be used as the factual base for the final report:

1. **Introduction** - marketing-content problem, project motivation, aim, and objectives.
2. **Literature Review** - generative AI, intelligent agents, RAG, brand consistency, and human approval.
3. **Requirements Analysis** - actors, functional requirements, non-functional requirements, constraints, and use cases.
4. **System Design** - Clean Architecture, component diagram, sequence diagrams, ER diagram, UI flow, and security design.
5. **Implementation** - React frontend, FastAPI backend, Gemini integration, website extraction, persistence, and asset generation.
6. **Testing and Evaluation** - unit/integration tests, usability testing, brand-fit rubric, prompt adherence, and performance.
7. **Results and Discussion** - screenshots, generated examples, strengths, failures, and comparison with the proposal.
8. **Ethics and Security** - copyright, privacy, false claims, prompt injection, credentials, and human oversight.
9. **Conclusion and Future Work** - achieved objectives, limitations, and development roadmap.

Useful diagrams to create later:

- Use-case diagram
- Clean Architecture or component diagram
- Website analysis and campaign-generation sequence diagrams
- Database ER diagram
- Campaign state diagram
- User navigation flow
- Deployment diagram

## Additional Project Documents

- `docs/architecture/clean-architecture.md`
- `docs/requirements/project-requirements.md`
- `docs/evaluation/rubric.md`

## Project Status

IMA is a functional academic MVP. It demonstrates authenticated website analysis, Business DNA review, brand-aware campaign generation, customization, persistence, lifecycle management, undo, download, and export. It is suitable for demonstration and evaluation, but the security, publishing, analytics, distributed storage, and reliability improvements listed above are required before production deployment.
