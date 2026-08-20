from collections.abc import Callable
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from marketing_agent.application.ports.campaign_repository import CampaignRepository
from marketing_agent.domain.entities.campaign import (
    Business,
    Campaign,
    CampaignAsset,
    CampaignStatus,
    CampaignVersion,
    utc_now,
)
from marketing_agent.infrastructure.persistence.database import get_session_factory
from marketing_agent.infrastructure.persistence.models import (
    BusinessModel,
    CampaignAssetModel,
    CampaignModel,
    CampaignVersionModel,
)


class SqlAlchemyCampaignRepository(CampaignRepository):
    def __init__(self, session_factory: Callable[[], Session] | None = None) -> None:
        self._session_factory = session_factory or get_session_factory()

    def ensure_business(self, name: str, website_url: str, owner_id: str | None = None) -> Business:
        normalized_url = website_url.strip().rstrip("/")
        with self._session_factory() as session:
            model = session.scalar(
                select(BusinessModel).where(BusinessModel.website_url == normalized_url)
            )
            if model is None:
                model = BusinessModel(name=name.strip(), website_url=normalized_url, owner_id=owner_id)
                session.add(model)
            else:
                if name.strip() and model.name != name.strip():
                    model.name = name.strip()
                if owner_id and not model.owner_id:
                    model.owner_id = owner_id
            session.commit()
            return self._to_business(model)

    def create_campaign(self, campaign: Campaign) -> Campaign:
        with self._session_factory() as session:
            model = CampaignModel(
                id=campaign.id,
                business_id=campaign.business_id,
                name=campaign.name,
                objective=campaign.objective,
                audience=campaign.audience,
                channel=campaign.channel,
                status=campaign.status.value,
                brief=campaign.brief,
                created_at=campaign.created_at,
                updated_at=campaign.updated_at,
            )
            session.add(model)
            session.flush()
            self._add_version(
                session,
                campaign.id,
                snapshot=self._campaign_snapshot(model),
                change_note="Campaign created",
            )
            session.commit()
        created = self.get_campaign(campaign.id)
        if created is None:
            raise RuntimeError("Campaign was not persisted.")
        return created

    def list_campaigns(
        self, business_id: str | None = None, owner_id: str | None = None
    ) -> list[Campaign]:
        statement = (
            select(CampaignModel)
            .options(selectinload(CampaignModel.assets))
            .order_by(CampaignModel.updated_at.desc())
        )
        if business_id:
            statement = statement.where(CampaignModel.business_id == business_id)
        elif owner_id:
            # Businesses created before per-account ownership existed have no
            # owner yet; keep surfacing them to any signed-in account instead
            # of hiding pre-existing drafts.
            statement = statement.join(BusinessModel).where(
                (BusinessModel.owner_id == owner_id) | (BusinessModel.owner_id.is_(None))
            )
        with self._session_factory() as session:
            return [self._to_campaign(model) for model in session.scalars(statement).all()]

    def get_campaign(self, campaign_id: str) -> Campaign | None:
        with self._session_factory() as session:
            model = session.scalar(
                select(CampaignModel)
                .where(CampaignModel.id == campaign_id)
                .options(selectinload(CampaignModel.assets))
            )
            return self._to_campaign(model) if model else None

    def delete_campaign(self, campaign_id: str) -> bool:
        with self._session_factory() as session:
            model = session.get(CampaignModel, campaign_id)
            if model is None:
                return False
            session.delete(model)
            session.commit()
            return True

    def add_asset(
        self, asset: CampaignAsset, snapshot: dict[str, Any], change_note: str
    ) -> CampaignAsset:
        with self._session_factory() as session:
            model = CampaignAssetModel(
                id=asset.id,
                campaign_id=asset.campaign_id,
                asset_type=asset.asset_type,
                title=asset.title,
                description=asset.description,
                prompt=asset.prompt,
                mime_type=asset.mime_type,
                storage_key=asset.storage_key,
                created_at=asset.created_at,
                updated_at=asset.updated_at,
            )
            session.add(model)
            campaign = session.get(CampaignModel, asset.campaign_id)
            if campaign is None:
                raise ValueError("Campaign not found.")
            campaign.updated_at = utc_now()
            self._add_version(
                session,
                asset.campaign_id,
                snapshot=snapshot,
                change_note=change_note,
                asset_id=asset.id,
            )
            session.commit()
            return self._to_asset(model)

    def update_asset(
        self, asset: CampaignAsset, snapshot: dict[str, Any], change_note: str
    ) -> CampaignAsset:
        with self._session_factory() as session:
            model = session.get(CampaignAssetModel, asset.id)
            if model is None or model.campaign_id != asset.campaign_id:
                raise ValueError("Campaign asset not found.")
            model.asset_type = asset.asset_type
            model.title = asset.title
            model.description = asset.description
            model.prompt = asset.prompt
            model.mime_type = asset.mime_type
            model.storage_key = asset.storage_key
            model.updated_at = utc_now()
            campaign = session.get(CampaignModel, asset.campaign_id)
            if campaign:
                campaign.updated_at = model.updated_at
            self._add_version(
                session,
                asset.campaign_id,
                snapshot=snapshot,
                change_note=change_note,
                asset_id=asset.id,
            )
            session.commit()
            return self._to_asset(model)

    def transition_campaign(
        self, campaign_id: str, status: CampaignStatus, change_note: str
    ) -> Campaign | None:
        with self._session_factory() as session:
            model = session.scalar(
                select(CampaignModel)
                .where(CampaignModel.id == campaign_id)
                .options(selectinload(CampaignModel.assets))
            )
            if model is None:
                return None
            campaign = self._to_campaign(model)
            campaign.transition_to(status)
            model.status = campaign.status.value
            model.updated_at = campaign.updated_at
            self._add_version(
                session,
                campaign_id,
                snapshot=self._campaign_snapshot(model),
                change_note=change_note or f"Status changed to {status.value}",
            )
            session.commit()
        return self.get_campaign(campaign_id)

    def list_versions(self, campaign_id: str) -> list[CampaignVersion]:
        with self._session_factory() as session:
            models = session.scalars(
                select(CampaignVersionModel)
                .where(CampaignVersionModel.campaign_id == campaign_id)
                .order_by(CampaignVersionModel.version_number.desc())
            ).all()
            return [
                CampaignVersion(
                    id=model.id,
                    campaign_id=model.campaign_id,
                    asset_id=model.asset_id,
                    version_number=model.version_number,
                    snapshot=model.snapshot,
                    change_note=model.change_note,
                    created_at=model.created_at,
                )
                for model in models
            ]

    def _add_version(
        self,
        session: Session,
        campaign_id: str,
        snapshot: dict[str, Any],
        change_note: str,
        asset_id: str | None = None,
    ) -> None:
        latest = session.scalar(
            select(func.max(CampaignVersionModel.version_number)).where(
                CampaignVersionModel.campaign_id == campaign_id
            )
        )
        session.add(
            CampaignVersionModel(
                campaign_id=campaign_id,
                asset_id=asset_id,
                version_number=(latest or 0) + 1,
                snapshot=snapshot,
                change_note=change_note,
            )
        )

    def _to_business(self, model: BusinessModel) -> Business:
        return Business(
            id=model.id,
            owner_id=model.owner_id,
            name=model.name,
            website_url=model.website_url,
            created_at=model.created_at,
        )

    def _to_campaign(self, model: CampaignModel) -> Campaign:
        return Campaign(
            id=model.id,
            business_id=model.business_id,
            name=model.name,
            objective=model.objective,
            audience=model.audience,
            channel=model.channel,
            status=CampaignStatus(model.status),
            brief=model.brief or {},
            created_at=model.created_at,
            updated_at=model.updated_at,
            assets=[self._to_asset(asset) for asset in model.assets],
        )

    def _to_asset(self, model: CampaignAssetModel) -> CampaignAsset:
        return CampaignAsset(
            id=model.id,
            campaign_id=model.campaign_id,
            asset_type=model.asset_type,
            title=model.title,
            description=model.description,
            prompt=model.prompt,
            mime_type=model.mime_type,
            storage_key=model.storage_key,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _campaign_snapshot(self, model: CampaignModel) -> dict[str, Any]:
        return {
            "id": model.id,
            "name": model.name,
            "objective": model.objective,
            "audience": model.audience,
            "channel": model.channel,
            "status": model.status,
            "brief": model.brief or {},
        }
