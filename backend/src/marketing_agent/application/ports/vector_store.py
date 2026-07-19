from typing import Protocol

from marketing_agent.domain.entities import EvidenceChunk


class VectorStore(Protocol):
    def add_chunks(self, chunks: list[EvidenceChunk]) -> None:
        ...

    def search(self, client_id: str, query: str, limit: int = 5) -> list[EvidenceChunk]:
        ...

