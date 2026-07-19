from dataclasses import dataclass, field


@dataclass(frozen=True)
class BrandProfile:
    client_id: str
    name: str
    voice_traits: list[str] = field(default_factory=list)
    prohibited_terms: list[str] = field(default_factory=list)
    approved_claims: list[str] = field(default_factory=list)
    required_disclaimers: list[str] = field(default_factory=list)

