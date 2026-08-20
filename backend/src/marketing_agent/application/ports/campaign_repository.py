from typing import Protocol

from marketing_agent.domain.entities.campaign import (
    Business,
    Campaign,
    CampaignAsset,
    CampaignStatus,
    CampaignVersion,
)


class CampaignRepository(Protocol):
    def ensure_business(self, name: str, website_url: str, owner_id: str | None = None) -> Business: ...

    def create_campaign(self, campaign: Campaign) -> Campaign: ...

    def list_campaigns(
        self, business_id: str | None = None, owner_id: str | None = None
    ) -> list[Campaign]: ...

    def get_campaign(self, campaign_id: str) -> Campaign | None: ...

    def delete_campaign(self, campaign_id: str) -> bool: ...

    def add_asset(self, asset: CampaignAsset, snapshot: dict, change_note: str) -> CampaignAsset: ...

    def update_asset(
        self, asset: CampaignAsset, snapshot: dict, change_note: str
    ) -> CampaignAsset: ...

    def transition_campaign(
        self, campaign_id: str, status: CampaignStatus, change_note: str
    ) -> Campaign | None: ...

    def list_versions(self, campaign_id: str) -> list[CampaignVersion]: ...


class AssetStorage(Protocol):
    def save_data_url(self, asset_id: str, data_url: str, mime_type: str) -> str: ...

    def resolve(self, storage_key: str) -> tuple[bytes, str] | None: ...
