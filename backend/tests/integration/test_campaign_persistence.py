import base64

import pytest
from sqlalchemy.orm import sessionmaker

from marketing_agent.application.use_cases.manage_campaigns import CampaignManagementService
from marketing_agent.domain.entities.campaign import CampaignStatus
from marketing_agent.infrastructure.persistence.database import Base, create_database_engine
from marketing_agent.infrastructure.persistence.sqlalchemy_campaign_repository import (
    SqlAlchemyCampaignRepository,
)
from marketing_agent.infrastructure.storage.local_asset_storage import LocalAssetStorage


def create_service(tmp_path):
    engine = create_database_engine(f"sqlite+pysqlite:///{tmp_path / 'campaigns.db'}")
    Base.metadata.create_all(engine)
    repository = SqlAlchemyCampaignRepository(
        sessionmaker(bind=engine, expire_on_commit=False)
    )
    return CampaignManagementService(
        repository=repository,
        storage=LocalAssetStorage(str(tmp_path / "assets")),
    )


def image_data_url(content: bytes = b"poster") -> str:
    encoded = base64.b64encode(content).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def test_campaign_assets_versions_and_approval_survive_new_sessions(tmp_path):
    service = create_service(tmp_path)
    business = service.ensure_business("Softwarica", "https://softwarica.edu.np/")
    campaign = service.create_campaign(
        business_id=business.id,
        name="Autumn admissions",
        objective="Generate qualified admission leads",
        audience="Prospective computing students in Nepal",
        channel="social_media",
        brief={"cta": "Apply now"},
    )

    asset = service.add_asset(
        campaign_id=campaign.id,
        asset_type="social_portrait",
        title="Build your future",
        description="Admissions campaign concept",
        prompt="Create an admissions poster",
        mime_type="image/png",
        image_data_url=image_data_url(),
    )
    service.update_asset(
        campaign_id=campaign.id,
        asset_id=asset.id,
        asset_type="social_portrait",
        title="Shape your future",
        description="Updated admissions campaign concept",
        prompt="Create a refined admissions poster",
        mime_type="image/png",
        image_data_url=image_data_url(b"updated poster"),
        change_note="Updated headline after review",
    )
    service.transition_campaign(campaign.id, CampaignStatus.NEEDS_REVIEW, "Ready for review")
    approved = service.transition_campaign(
        campaign.id, CampaignStatus.APPROVED, "Approved by campaign owner"
    )

    assert approved is not None
    assert approved.status is CampaignStatus.APPROVED
    reloaded = service.get_campaign(campaign.id)
    assert reloaded is not None
    assert reloaded.assets[0].title == "Shape your future"
    assert service.resolve_asset(reloaded.assets[0].storage_key) == (
        b"updated poster",
        "image/png",
    )
    versions = service.list_versions(campaign.id)
    assert [version.version_number for version in versions] == [5, 4, 3, 2, 1]
    assert versions[2].change_note == "Updated headline after review"


def test_campaign_rejects_skipping_human_review(tmp_path):
    service = create_service(tmp_path)
    business = service.ensure_business("Example", "https://example.com")
    campaign = service.create_campaign(
        business_id=business.id,
        name="Launch",
        objective="Awareness",
        audience="Customers",
        channel="social_media",
        brief={},
    )

    with pytest.raises(ValueError, match="Cannot move campaign"):
        service.transition_campaign(campaign.id, CampaignStatus.APPROVED, "Skip review")


def test_undo_asset_restores_previous_visual_and_format(tmp_path):
    service = create_service(tmp_path)
    business = service.ensure_business("Example", "https://example.com")
    campaign = service.create_campaign(
        business_id=business.id,
        name="Format conversion",
        objective="Awareness",
        audience="Customers",
        channel="social_media",
        brief={},
    )
    original = service.add_asset(
        campaign_id=campaign.id,
        asset_type="social_portrait",
        title="Original poster",
        description="Original portrait copy",
        prompt="Original prompt",
        mime_type="image/png",
        image_data_url=image_data_url(b"portrait poster"),
    )
    converted = service.update_asset(
        campaign_id=campaign.id,
        asset_id=original.id,
        asset_type="campaign_hero",
        title="Original poster",
        description="Original portrait copy",
        prompt="Landscape conversion",
        mime_type="image/png",
        image_data_url=image_data_url(b"landscape poster"),
        change_note="Converted to landscape",
    )

    assert converted.storage_key != original.storage_key
    restored = service.undo_asset(campaign.id, original.id)

    assert restored.asset_type == "social_portrait"
    assert restored.prompt == "Original prompt"
    assert service.resolve_asset(restored.storage_key) == (b"portrait poster", "image/png")
