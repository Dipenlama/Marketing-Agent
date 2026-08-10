from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CampaignStatus(StrEnum):
    DRAFT = "draft"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    ARCHIVED = "archived"


ALLOWED_STATUS_TRANSITIONS: dict[CampaignStatus, set[CampaignStatus]] = {
    CampaignStatus.DRAFT: {CampaignStatus.NEEDS_REVIEW, CampaignStatus.ARCHIVED},
    CampaignStatus.NEEDS_REVIEW: {
        CampaignStatus.DRAFT,
        CampaignStatus.APPROVED,
        CampaignStatus.ARCHIVED,
    },
    CampaignStatus.APPROVED: {
        CampaignStatus.DRAFT,
        CampaignStatus.SCHEDULED,
        CampaignStatus.PUBLISHED,
        CampaignStatus.ARCHIVED,
    },
    CampaignStatus.SCHEDULED: {
        CampaignStatus.APPROVED,
        CampaignStatus.PUBLISHED,
        CampaignStatus.ARCHIVED,
    },
    CampaignStatus.PUBLISHED: {CampaignStatus.ARCHIVED},
    CampaignStatus.ARCHIVED: {CampaignStatus.DRAFT},
}


@dataclass(slots=True)
class Business:
    name: str
    website_url: str
    id: str = field(default_factory=lambda: str(uuid4()))
    owner_id: str | None = None
    created_at: datetime = field(default_factory=utc_now)


@dataclass(slots=True)
class CampaignAsset:
    campaign_id: str
    asset_type: str
    title: str
    description: str
    prompt: str
    mime_type: str
    storage_key: str
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)


@dataclass(slots=True)
class Campaign:
    business_id: str
    name: str
    objective: str
    audience: str
    channel: str
    brief: dict[str, Any]
    id: str = field(default_factory=lambda: str(uuid4()))
    status: CampaignStatus = CampaignStatus.DRAFT
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    assets: list[CampaignAsset] = field(default_factory=list)

    def transition_to(self, next_status: CampaignStatus) -> None:
        if next_status == self.status:
            return
        if next_status not in ALLOWED_STATUS_TRANSITIONS[self.status]:
            raise ValueError(f"Cannot move campaign from {self.status} to {next_status}.")
        self.status = next_status
        self.updated_at = utc_now()


@dataclass(slots=True)
class CampaignVersion:
    campaign_id: str
    version_number: int
    snapshot: dict[str, Any]
    change_note: str
    id: str = field(default_factory=lambda: str(uuid4()))
    asset_id: str | None = None
    created_at: datetime = field(default_factory=utc_now)
