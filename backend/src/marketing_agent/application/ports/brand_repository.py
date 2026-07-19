from typing import Protocol

from marketing_agent.domain.entities import BrandProfile


class BrandRepository(Protocol):
    def get_by_client_id(self, client_id: str) -> BrandProfile:
        ...

