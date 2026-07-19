from datetime import datetime, timezone

from marketing_agent.application.dtos import GenerateContentCommand
from marketing_agent.application.ports.audit_repository import AuditRepository
from marketing_agent.application.ports.brand_repository import BrandRepository
from marketing_agent.application.ports.llm_gateway import LlmGateway
from marketing_agent.application.ports.vector_store import VectorStore
from marketing_agent.application.use_cases.validate_content import ValidateContentUseCase
from marketing_agent.domain.entities import AuditLogEntry, ContentRequest, GeneratedContent, OutputChannel


class GenerateMarketingContentUseCase:
    def __init__(
        self,
        vector_store: VectorStore,
        brand_repository: BrandRepository,
        llm_gateway: LlmGateway,
        audit_repository: AuditRepository,
        validator: ValidateContentUseCase,
    ) -> None:
        self._vector_store = vector_store
        self._brand_repository = brand_repository
        self._llm_gateway = llm_gateway
        self._audit_repository = audit_repository
        self._validator = validator

    def execute(self, command: GenerateContentCommand) -> GeneratedContent:
        request = ContentRequest(
            client_id=command.client_id,
            campaign_goal=command.campaign_goal,
            channel=OutputChannel(command.channel),
            audience_persona=command.audience_persona,
            call_to_action=command.call_to_action,
            max_words=command.max_words,
            required_keywords=command.required_keywords,
        )
        brand = self._brand_repository.get_by_client_id(request.client_id)
        evidence = self._vector_store.search(
            client_id=request.client_id,
            query=f"{request.campaign_goal} {request.audience_persona}",
            limit=5,
        )

        draft = self._llm_gateway.draft(request, evidence)
        validation = self._validator.execute(request, brand, draft)

        if not validation.passed:
            instructions = [finding.message for finding in validation.findings]
            draft = self._llm_gateway.revise(draft, instructions)
            validation = self._validator.execute(request, brand, draft)

        audit = self._audit_repository.save(
            AuditLogEntry(
                action="generate_marketing_content",
                details={
                    "client_id": request.client_id,
                    "channel": request.channel.value,
                    "evidence_count": len(evidence),
                    "validation_passed": validation.passed,
                },
                created_at=datetime.now(timezone.utc),
            )
        )

        return GeneratedContent(
            title=draft.title,
            body=draft.body,
            citations=draft.citations,
            validation=validation,
            audit_log_id=audit.id,
        )

