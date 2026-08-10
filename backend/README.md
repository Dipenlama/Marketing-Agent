# Backend

Clean Architecture backend for the intelligent marketing agent.

## Layers

- `domain`: entities and business rules that do not import frameworks.
- `application`: use cases and port interfaces.
- `infrastructure`: FastAPI, storage, retrieval, LLM, document loading, and export adapters.

## Main Use Cases

- `IngestDomainDocumentsUseCase`: stores trusted client knowledge with metadata.
- `GenerateMarketingContentUseCase`: plans, retrieves evidence, drafts, validates, revises, and audits.
- `ValidateContentUseCase`: checks brand voice, prohibited words, channel constraints, and citation support.
- `ExportContentUseCase`: prepares reviewer-friendly output.
- `CompareBaselineUseCase`: supports project evaluation against prompt-only generation.
- `CampaignManagementService`: persists campaigns and assets, records versions, enforces human approval transitions, and exports approved work.

## Persistence

Set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL for normal use. SQLite is supported for a simple local demonstration. Generated image data is decoded and stored under `ASSET_STORAGE_PATH`; only its storage key is kept in the database.
