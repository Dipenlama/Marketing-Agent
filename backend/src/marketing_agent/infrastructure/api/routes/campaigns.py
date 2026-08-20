from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from marketing_agent.application.use_cases.manage_campaigns import CampaignManagementService
from marketing_agent.domain.entities.campaign import Business, Campaign, CampaignAsset, CampaignStatus
from marketing_agent.infrastructure.api.dependencies import get_campaign_service
from marketing_agent.infrastructure.api.routes.auth import require_user
from marketing_agent.infrastructure.auth.service import AuthenticatedUser

router = APIRouter(tags=["campaigns"])


class EnsureBusinessRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    website_url: str = Field(min_length=4, max_length=1000)


class CreateCampaignRequest(BaseModel):
    business_id: str
    name: str = Field(min_length=1, max_length=240)
    objective: str = Field(min_length=1, max_length=120)
    audience: str
    channel: str = Field(min_length=1, max_length=80)
    brief: dict[str, Any] = Field(default_factory=dict)


class SaveAssetRequest(BaseModel):
    asset_type: str = "social_poster"
    title: str
    description: str
    prompt: str
    mime_type: str
    image_data_url: str
    change_note: str = ""


class TransitionCampaignRequest(BaseModel):
    status: CampaignStatus
    change_note: str = ""


@router.post("/businesses/ensure")
def ensure_business(
    request: EnsureBusinessRequest,
    user: AuthenticatedUser = Depends(require_user),
    service: CampaignManagementService = Depends(get_campaign_service),
) -> dict[str, Any]:
    business = service.ensure_business(request.name, request.website_url, owner_id=user.id)
    return serialize_business(business)


@router.post("/campaigns", status_code=201, dependencies=[Depends(require_user)])
def create_campaign(
    request: CreateCampaignRequest,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> dict[str, Any]:
    try:
        campaign = service.create_campaign(**request.model_dump())
    except Exception as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return serialize_campaign(campaign)


@router.get("/campaigns")
def list_campaigns(
    business_id: str | None = None,
    user: AuthenticatedUser = Depends(require_user),
    service: CampaignManagementService = Depends(get_campaign_service),
) -> list[dict[str, Any]]:
    owner_id = None if business_id else user.id
    return [
        serialize_campaign(campaign)
        for campaign in service.list_campaigns(business_id, owner_id)
    ]


@router.get("/campaigns/{campaign_id}", dependencies=[Depends(require_user)])
def get_campaign(
    campaign_id: str,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> dict[str, Any]:
    campaign = service.get_campaign(campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return serialize_campaign(campaign)


@router.delete(
    "/campaigns/{campaign_id}",
    status_code=204,
    dependencies=[Depends(require_user)],
)
def delete_campaign(
    campaign_id: str,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> None:
    if not service.delete_campaign(campaign_id):
        raise HTTPException(status_code=404, detail="Campaign not found.")


@router.post(
    "/campaigns/{campaign_id}/assets",
    status_code=201,
    dependencies=[Depends(require_user)],
)
def save_campaign_asset(
    campaign_id: str,
    request: SaveAssetRequest,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> dict[str, Any]:
    try:
        asset = service.add_asset(campaign_id=campaign_id, **request.model_dump(exclude={"change_note"}))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return serialize_asset(asset)


@router.put(
    "/campaigns/{campaign_id}/assets/{asset_id}",
    dependencies=[Depends(require_user)],
)
def update_campaign_asset(
    campaign_id: str,
    asset_id: str,
    request: SaveAssetRequest,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> dict[str, Any]:
    try:
        asset = service.update_asset(
            campaign_id=campaign_id,
            asset_id=asset_id,
            **request.model_dump(),
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return serialize_asset(asset)


@router.post(
    "/campaigns/{campaign_id}/assets/{asset_id}/undo",
    dependencies=[Depends(require_user)],
)
def undo_campaign_asset(
    campaign_id: str,
    asset_id: str,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> dict[str, Any]:
    try:
        asset = service.undo_asset(campaign_id, asset_id)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return serialize_asset(asset)


@router.patch(
    "/campaigns/{campaign_id}/status", dependencies=[Depends(require_user)]
)
def transition_campaign(
    campaign_id: str,
    request: TransitionCampaignRequest,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> dict[str, Any]:
    try:
        campaign = service.transition_campaign(
            campaign_id, request.status, request.change_note
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return serialize_campaign(campaign)


@router.get(
    "/campaigns/{campaign_id}/versions", dependencies=[Depends(require_user)]
)
def list_campaign_versions(
    campaign_id: str,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> list[dict[str, Any]]:
    return [
        {
            "id": version.id,
            "asset_id": version.asset_id,
            "version_number": version.version_number,
            "snapshot": version.snapshot,
            "change_note": version.change_note,
            "created_at": version.created_at,
        }
        for version in service.list_versions(campaign_id)
    ]


@router.get("/campaigns/{campaign_id}/export", dependencies=[Depends(require_user)])
def export_campaign(
    campaign_id: str,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> Response:
    content = service.export_markdown(campaign_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return Response(
        content=content,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="campaign-{campaign_id}.md"'},
    )


@router.get("/assets/{asset_id}/content")
def get_asset_content(
    asset_id: str,
    service: CampaignManagementService = Depends(get_campaign_service),
) -> Response:
    storage_key = next(
        (
            asset.storage_key
            for campaign in service.list_campaigns()
            for asset in campaign.assets
            if asset.id == asset_id
        ),
        None,
    )
    resolved = service.resolve_asset(storage_key) if storage_key else None
    if resolved is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    content, mime_type = resolved
    return Response(
        content=content,
        media_type=mime_type,
        headers={"Cache-Control": "no-store, max-age=0"},
    )


def serialize_business(business: Business) -> dict[str, Any]:
    return {
        "id": business.id,
        "name": business.name,
        "website_url": business.website_url,
        "created_at": business.created_at,
    }


def serialize_campaign(campaign: Campaign) -> dict[str, Any]:
    return {
        "id": campaign.id,
        "business_id": campaign.business_id,
        "name": campaign.name,
        "objective": campaign.objective,
        "audience": campaign.audience,
        "channel": campaign.channel,
        "status": campaign.status.value,
        "brief": campaign.brief,
        "created_at": campaign.created_at,
        "updated_at": campaign.updated_at,
        "assets": [serialize_asset(asset) for asset in campaign.assets],
    }


def serialize_asset(asset: CampaignAsset) -> dict[str, Any]:
    asset_version = int(asset.updated_at.timestamp() * 1000)
    return {
        "id": asset.id,
        "campaign_id": asset.campaign_id,
        "asset_type": asset.asset_type,
        "title": asset.title,
        "description": asset.description,
        "prompt": asset.prompt,
        "mime_type": asset.mime_type,
        "content_url": f"/api/assets/{asset.id}/content?v={asset_version}",
        "created_at": asset.created_at,
        "updated_at": asset.updated_at,
    }
