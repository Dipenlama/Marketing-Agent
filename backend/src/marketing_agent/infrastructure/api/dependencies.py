from marketing_agent.application.use_cases.generate_marketing_content import (
    GenerateMarketingContentUseCase,
)
from marketing_agent.application.use_cases.ingest_domain_documents import IngestDomainDocumentsUseCase
from marketing_agent.application.use_cases.manage_campaigns import CampaignManagementService
from marketing_agent.application.use_cases.validate_content import ValidateContentUseCase
from marketing_agent.infrastructure.config.settings import get_settings
from marketing_agent.infrastructure.llm.gemini_gateway import GeminiGateway
from marketing_agent.infrastructure.llm.rule_based_gateway import RuleBasedLlmGateway
from marketing_agent.infrastructure.persistence.in_memory_repositories import (
    InMemoryAuditRepository,
    InMemoryBrandRepository,
    InMemoryDocumentRepository,
)
from marketing_agent.infrastructure.persistence.sqlalchemy_campaign_repository import (
    SqlAlchemyCampaignRepository,
)
from marketing_agent.infrastructure.retrieval.simple_vector_store import SimpleVectorStore
from marketing_agent.infrastructure.storage.local_asset_storage import LocalAssetStorage


documents = InMemoryDocumentRepository()
brands = InMemoryBrandRepository()
audits = InMemoryAuditRepository()
vector_store = SimpleVectorStore()
validator = ValidateContentUseCase()
campaign_repository = SqlAlchemyCampaignRepository()


def get_llm_gateway():
    settings = get_settings()
    if settings.gemini_api_key:
        return GeminiGateway(
            api_key=settings.gemini_api_key,
            text_model=settings.gemini_text_model,
            image_model=settings.gemini_image_model,
        )
    return RuleBasedLlmGateway()


def get_ingest_use_case() -> IngestDomainDocumentsUseCase:
    return IngestDomainDocumentsUseCase(documents=documents, vector_store=vector_store)


def get_generate_use_case() -> GenerateMarketingContentUseCase:
    return GenerateMarketingContentUseCase(
        vector_store=vector_store,
        brand_repository=brands,
        llm_gateway=get_llm_gateway(),
        audit_repository=audits,
        validator=validator,
    )


def get_campaign_service() -> CampaignManagementService:
    settings = get_settings()
    return CampaignManagementService(
        repository=campaign_repository,
        storage=LocalAssetStorage(settings.asset_storage_path),
    )
