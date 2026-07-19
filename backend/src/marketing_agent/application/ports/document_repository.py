from typing import Protocol

from marketing_agent.domain.entities import DomainDocument


class DocumentRepository(Protocol):
    def save(self, document: DomainDocument) -> DomainDocument:
        ...

    def list_by_client_id(self, client_id: str) -> list[DomainDocument]:
        ...

