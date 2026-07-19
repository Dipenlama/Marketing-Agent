from typing import Protocol

from marketing_agent.domain.entities import ContentRequest, EvidenceChunk, GeneratedContent


class LlmGateway(Protocol):
    def draft(self, request: ContentRequest, evidence: list[EvidenceChunk]) -> GeneratedContent:
        ...

    def revise(self, draft: GeneratedContent, instructions: list[str]) -> GeneratedContent:
        ...

