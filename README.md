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

## Backend Quick Start

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn marketing_agent.main:app --reload
```

## Frontend Quick Start

The frontend folder currently contains the clean architecture source layout and starter TypeScript files. Add your preferred build tool, such as Vite React, when you are ready to implement the UI.

