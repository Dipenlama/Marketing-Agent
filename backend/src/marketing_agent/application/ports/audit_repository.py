from typing import Protocol

from marketing_agent.domain.entities import AuditLogEntry


class AuditRepository(Protocol):
    def save(self, entry: AuditLogEntry) -> AuditLogEntry:
        ...

