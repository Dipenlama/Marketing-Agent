from typing import Any

from marketing_agent.application.ports.campaign_repository import AssetStorage, CampaignRepository
from marketing_agent.domain.entities.campaign import Campaign, CampaignAsset, CampaignStatus


class CampaignManagementService:
    def __init__(self, repository: CampaignRepository, storage: AssetStorage) -> None:
        self._repository = repository
        self._storage = storage

    def ensure_business(self, name: str, website_url: str, owner_id: str | None = None):
        return self._repository.ensure_business(name=name, website_url=website_url, owner_id=owner_id)

    def create_campaign(
        self,
        business_id: str,
        name: str,
        objective: str,
        audience: str,
        channel: str,
        brief: dict[str, Any],
    ) -> Campaign:
        return self._repository.create_campaign(
            Campaign(
                business_id=business_id,
                name=name,
                objective=objective,
                audience=audience,
                channel=channel,
                brief=brief,
            )
        )

    def list_campaigns(
        self, business_id: str | None = None, owner_id: str | None = None
    ) -> list[Campaign]:
        return self._repository.list_campaigns(business_id, owner_id)

    def get_campaign(self, campaign_id: str) -> Campaign | None:
        return self._repository.get_campaign(campaign_id)

    def delete_campaign(self, campaign_id: str) -> bool:
        return self._repository.delete_campaign(campaign_id)

    def add_asset(
        self,
        campaign_id: str,
        asset_type: str,
        title: str,
        description: str,
        prompt: str,
        mime_type: str,
        image_data_url: str,
    ) -> CampaignAsset:
        if self._repository.get_campaign(campaign_id) is None:
            raise ValueError("Campaign not found.")
        asset = CampaignAsset(
            campaign_id=campaign_id,
            asset_type=asset_type,
            title=title,
            description=description,
            prompt=prompt,
            mime_type=mime_type,
            storage_key="",
        )
        asset.storage_key = self._storage.save_data_url(asset.id, image_data_url, mime_type)
        return self._repository.add_asset(
            asset,
            snapshot=self._asset_snapshot(asset),
            change_note=f"Created asset: {title}",
        )

    def update_asset(
        self,
        campaign_id: str,
        asset_id: str,
        asset_type: str,
        title: str,
        description: str,
        prompt: str,
        mime_type: str,
        image_data_url: str,
        change_note: str,
    ) -> CampaignAsset:
        campaign = self._repository.get_campaign(campaign_id)
        current = next((asset for asset in campaign.assets if asset.id == asset_id), None) if campaign else None
        if current is None:
            raise ValueError("Campaign asset not found.")
        current.asset_type = asset_type
        current.title = title
        current.description = description
        current.prompt = prompt
        current.mime_type = mime_type
        current.storage_key = self._storage.save_data_url(asset_id, image_data_url, mime_type)
        return self._repository.update_asset(
            current,
            snapshot=self._asset_snapshot(current),
            change_note=change_note or f"Customized asset: {title}",
        )

    def undo_asset(self, campaign_id: str, asset_id: str) -> CampaignAsset:
        campaign = self._repository.get_campaign(campaign_id)
        current = next((asset for asset in campaign.assets if asset.id == asset_id), None) if campaign else None
        if current is None:
            raise ValueError("Campaign asset not found.")
        asset_versions = [
            version
            for version in self._repository.list_versions(campaign_id)
            if version.asset_id == asset_id
        ]
        if len(asset_versions) < 2:
            raise ValueError("There is no previous poster version to undo.")
        previous = asset_versions[1]
        snapshot = previous.snapshot
        storage_key = str(snapshot.get("storage_key") or "")
        if not storage_key or self._storage.resolve(storage_key) is None:
            raise ValueError("The previous poster image is no longer available.")
        current.asset_type = str(snapshot.get("asset_type") or current.asset_type)
        current.title = str(snapshot.get("title") or current.title)
        current.description = str(snapshot.get("description") or current.description)
        current.prompt = str(snapshot.get("prompt") or current.prompt)
        current.mime_type = str(snapshot.get("mime_type") or current.mime_type)
        current.storage_key = storage_key
        return self._repository.update_asset(
            current,
            snapshot=self._asset_snapshot(current),
            change_note=f"Undo: restored version {previous.version_number}",
        )

    def transition_campaign(
        self, campaign_id: str, status: CampaignStatus, change_note: str
    ) -> Campaign | None:
        return self._repository.transition_campaign(campaign_id, status, change_note)

    def list_versions(self, campaign_id: str):
        return self._repository.list_versions(campaign_id)

    def resolve_asset(self, storage_key: str):
        return self._storage.resolve(storage_key)

    def export_markdown(self, campaign_id: str) -> str | None:
        campaign = self._repository.get_campaign(campaign_id)
        if campaign is None:
            return None
        assets = "\n\n".join(
            [
                f"## {asset.title}\n\n{asset.description}\n\n"
                f"- Type: {asset.asset_type}\n- File: /api/assets/{asset.id}/content"
                for asset in campaign.assets
            ]
        ) or "No assets saved."
        return (
            f"# {campaign.name}\n\n"
            f"- Status: {campaign.status.value}\n"
            f"- Objective: {campaign.objective}\n"
            f"- Audience: {campaign.audience}\n"
            f"- Channel: {campaign.channel}\n\n"
            f"{assets}\n"
        )

    def _asset_snapshot(self, asset: CampaignAsset) -> dict[str, Any]:
        return {
            "id": asset.id,
            "campaign_id": asset.campaign_id,
            "asset_type": asset.asset_type,
            "title": asset.title,
            "description": asset.description,
            "prompt": asset.prompt,
            "mime_type": asset.mime_type,
            "storage_key": asset.storage_key,
        }
