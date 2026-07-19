from dataclasses import dataclass, field


@dataclass(frozen=True)
class IngestDocumentCommand:
    client_id: str
    title: str
    source_type: str
    text: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class GenerateContentCommand:
    client_id: str
    campaign_goal: str
    channel: str
    audience_persona: str
    call_to_action: str
    max_words: int = 120
    required_keywords: list[str] = field(default_factory=list)

