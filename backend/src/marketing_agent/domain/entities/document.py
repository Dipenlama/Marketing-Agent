from dataclasses import dataclass, field
from uuid import uuid4


@dataclass(frozen=True)
class DomainDocument:
    client_id: str
    title: str
    source_type: str
    text: str
    metadata: dict[str, str] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))


@dataclass(frozen=True)
class EvidenceChunk:
    client_id: str
    document_id: str
    source_title: str
    text: str
    citation: str
    score: float = 0.0
    metadata: dict[str, str] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))

