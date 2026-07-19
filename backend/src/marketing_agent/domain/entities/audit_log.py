from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import uuid4


@dataclass(frozen=True)
class AuditLogEntry:
    action: str
    details: dict[str, Any]
    created_at: datetime
    id: str = field(default_factory=lambda: str(uuid4()))

