from dataclasses import dataclass, field

from .document import EvidenceChunk
from .validation import ValidationReport


@dataclass(frozen=True)
class GeneratedContent:
    title: str
    body: str
    citations: list[EvidenceChunk] = field(default_factory=list)
    validation: ValidationReport | None = None
    audit_log_id: str | None = None

