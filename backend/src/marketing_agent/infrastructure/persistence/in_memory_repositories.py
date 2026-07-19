from marketing_agent.domain.entities import AuditLogEntry, BrandProfile, DomainDocument


class InMemoryDocumentRepository:
    def __init__(self) -> None:
        self._items: dict[str, DomainDocument] = {}

    def save(self, document: DomainDocument) -> DomainDocument:
        self._items[document.id] = document
        return document

    def list_by_client_id(self, client_id: str) -> list[DomainDocument]:
        return [document for document in self._items.values() if document.client_id == client_id]


class InMemoryBrandRepository:
    def __init__(self) -> None:
        self._items: dict[str, BrandProfile] = {
            "demo-retail": BrandProfile(
                client_id="demo-retail",
                name="Demo Retail",
                voice_traits=["clear", "friendly", "trustworthy"],
                prohibited_terms=["guaranteed cure", "free forever"],
            )
        }

    def get_by_client_id(self, client_id: str) -> BrandProfile:
        return self._items.get(client_id) or BrandProfile(client_id=client_id, name=client_id)


class InMemoryAuditRepository:
    def __init__(self) -> None:
        self._items: dict[str, AuditLogEntry] = {}

    def save(self, entry: AuditLogEntry) -> AuditLogEntry:
        self._items[entry.id] = entry
        return entry

