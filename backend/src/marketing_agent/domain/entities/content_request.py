from dataclasses import dataclass, field
from enum import StrEnum


class OutputChannel(StrEnum):
    SOCIAL_CAPTION = "social_caption"
    MARKETING_EMAIL = "marketing_email"
    LANDING_PAGE = "landing_page"


@dataclass(frozen=True)
class ContentRequest:
    client_id: str
    campaign_goal: str
    channel: OutputChannel
    audience_persona: str
    call_to_action: str
    max_words: int = 120
    required_keywords: list[str] = field(default_factory=list)

