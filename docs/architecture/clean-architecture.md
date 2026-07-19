# Clean Architecture Notes

The project follows dependency inversion:

- Domain entities and services know nothing about FastAPI, databases, vector stores, or LLM providers.
- Application use cases depend on port interfaces.
- Infrastructure adapters implement those ports.
- API routes translate HTTP requests into application commands.

This supports the proposal requirement for a modular prototype with ingestion, retrieval, generation, validation, auditability, and evaluation.

