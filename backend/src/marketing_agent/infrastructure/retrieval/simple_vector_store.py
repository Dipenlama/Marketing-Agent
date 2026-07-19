from marketing_agent.domain.entities import EvidenceChunk


class SimpleVectorStore:
    def __init__(self) -> None:
        self._chunks: list[EvidenceChunk] = []

    def add_chunks(self, chunks: list[EvidenceChunk]) -> None:
        self._chunks.extend(chunks)

    def search(self, client_id: str, query: str, limit: int = 5) -> list[EvidenceChunk]:
        query_terms = {term.lower() for term in query.split() if len(term) > 2}
        scored: list[EvidenceChunk] = []

        for chunk in self._chunks:
            if chunk.client_id != client_id:
                continue

            text_terms = set(chunk.text.lower().split())
            score = len(query_terms.intersection(text_terms))
            if score > 0 or not query_terms:
                scored.append(
                    EvidenceChunk(
                        client_id=chunk.client_id,
                        document_id=chunk.document_id,
                        source_title=chunk.source_title,
                        text=chunk.text,
                        citation=chunk.citation,
                        score=float(score),
                        metadata=chunk.metadata,
                        id=chunk.id,
                    )
                )

        return sorted(scored, key=lambda item: item.score, reverse=True)[:limit]

