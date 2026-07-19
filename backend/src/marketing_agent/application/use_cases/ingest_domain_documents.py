from marketing_agent.application.dtos import IngestDocumentCommand
from marketing_agent.application.ports.document_repository import DocumentRepository
from marketing_agent.application.ports.vector_store import VectorStore
from marketing_agent.domain.entities import DomainDocument, EvidenceChunk


class IngestDomainDocumentsUseCase:
    def __init__(self, documents: DocumentRepository, vector_store: VectorStore) -> None:
        self._documents = documents
        self._vector_store = vector_store

    def execute(self, command: IngestDocumentCommand) -> DomainDocument:
        document = self._documents.save(
            DomainDocument(
                client_id=command.client_id,
                title=command.title,
                source_type=command.source_type,
                text=command.text,
                metadata=command.metadata,
            )
        )
        chunks = self._chunk_document(document)
        self._vector_store.add_chunks(chunks)
        return document

    def _chunk_document(self, document: DomainDocument) -> list[EvidenceChunk]:
        paragraphs = [p.strip() for p in document.text.split("\n") if p.strip()]
        if not paragraphs:
            paragraphs = [document.text.strip()]

        return [
            EvidenceChunk(
                client_id=document.client_id,
                document_id=document.id,
                source_title=document.title,
                text=paragraph,
                citation=f"{document.title}#{index + 1}",
                metadata=document.metadata,
            )
            for index, paragraph in enumerate(paragraphs)
            if paragraph
        ]

