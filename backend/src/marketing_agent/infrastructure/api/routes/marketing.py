from fastapi import APIRouter, Depends, HTTPException
from typing import Literal

from pydantic import BaseModel, Field

from marketing_agent.application.dtos import GenerateContentCommand, IngestDocumentCommand
from marketing_agent.application.use_cases.generate_marketing_content import (
    GenerateMarketingContentUseCase,
)
from marketing_agent.application.use_cases.ingest_domain_documents import IngestDomainDocumentsUseCase
from marketing_agent.infrastructure.api.dependencies import get_generate_use_case, get_ingest_use_case
from marketing_agent.infrastructure.api.routes.auth import require_user
from marketing_agent.infrastructure.config.settings import get_settings
from marketing_agent.infrastructure.llm.gemini_gateway import (
    GeminiConfigurationError,
    GeminiGateway,
    GeminiRequestError,
)

router = APIRouter(tags=["marketing"], dependencies=[Depends(require_user)])


class IngestDocumentRequest(BaseModel):
    client_id: str
    title: str
    source_type: str = Field(examples=["brand_guideline", "product_sheet", "faq", "policy"])
    text: str
    metadata: dict[str, str] = Field(default_factory=dict)


class GenerateContentRequest(BaseModel):
    client_id: str
    campaign_goal: str
    channel: str = Field(examples=["social_caption", "marketing_email"])
    audience_persona: str
    call_to_action: str
    max_words: int = 120
    required_keywords: list[str] = Field(default_factory=list)


class GeminiFeedbackRequest(BaseModel):
    client_demand: str
    draft: str
    brand_context: str = ""


class GeminiPosterRequest(BaseModel):
    client_demand: str
    brand_context: str = ""
    campaign_goal: str
    call_to_action: str
    website_url: str = ""
    aspect_ratio: Literal["1:1", "4:5", "9:16", "16:9"] = "4:5"
    reference_image_data_url: str = ""


class GeminiBrandDnaRequest(BaseModel):
    website_url: str


class GeminiDnaAgentRequest(BaseModel):
    message: str
    business_name: str = ""
    tone: str = ""
    audience: str = ""
    source_summary: str = ""


@router.post("/domains/documents")
def ingest_document(
    request: IngestDocumentRequest,
    use_case: IngestDomainDocumentsUseCase = Depends(get_ingest_use_case),
) -> dict[str, str]:
    document = use_case.execute(IngestDocumentCommand(**request.model_dump()))
    return {"id": document.id, "title": document.title, "client_id": document.client_id}


@router.post("/content/generate")
def generate_content(
    request: GenerateContentRequest,
    use_case: GenerateMarketingContentUseCase = Depends(get_generate_use_case),
) -> dict[str, object]:
    content = use_case.execute(GenerateContentCommand(**request.model_dump()))
    return {
        "title": content.title,
        "body": content.body,
        "citations": [
            {"citation": chunk.citation, "text": chunk.text, "score": chunk.score}
            for chunk in content.citations
        ],
        "validation": content.validation,
        "audit_log_id": content.audit_log_id,
    }


@router.post("/gemini/feedback")
def generate_gemini_feedback(request: GeminiFeedbackRequest) -> dict[str, str]:
    gateway = _get_gemini_gateway()
    try:
        feedback = gateway.generate_feedback(
            client_demand=request.client_demand,
            draft=request.draft,
            brand_context=request.brand_context,
        )
    except GeminiConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GeminiRequestError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return {"feedback": feedback}


@router.post("/gemini/dna-agent")
def chat_with_dna_agent(request: GeminiDnaAgentRequest) -> dict[str, object]:
    gateway = _get_gemini_gateway()
    try:
        result = gateway.chat_about_brand_dna(
            message=request.message,
            business_dna={
                "business_name": request.business_name,
                "tone": request.tone,
                "audience": request.audience,
                "source_summary": request.source_summary,
            },
        )
    except GeminiConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GeminiRequestError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return {
        "reply": result.reply,
        "intent": result.intent,
        "campaign_brief": result.campaign_brief,
        "updates": result.updates,
    }


@router.post("/gemini/brand-dna")
def generate_gemini_brand_dna(request: GeminiBrandDnaRequest) -> dict[str, object]:
    gateway = _get_gemini_gateway()
    try:
        brand_dna = gateway.generate_brand_dna(request.website_url)
    except GeminiConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GeminiRequestError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return {
        "business_name": brand_dna.business_name,
        "tone": brand_dna.tone,
        "audience": brand_dna.audience,
        "source_summary": brand_dna.source_summary,
        "colors": brand_dna.colors,
        "fonts": brand_dna.fonts,
        "logo_url": brand_dna.logo_url,
        "visual_style": brand_dna.visual_style,
        "brand_values": brand_dna.brand_values,
    }


@router.post("/gemini/poster")
def generate_gemini_poster(request: GeminiPosterRequest) -> dict[str, str]:
    gateway = _get_gemini_gateway()
    try:
        poster = gateway.generate_poster(
            client_demand=request.client_demand,
            brand_context=request.brand_context,
            campaign_goal=request.campaign_goal,
            call_to_action=request.call_to_action,
            website_url=request.website_url,
            aspect_ratio=request.aspect_ratio,
            reference_image_data_url=request.reference_image_data_url,
        )
    except GeminiConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GeminiRequestError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return {
        "prompt": poster.prompt,
        "image_data_url": poster.image_data_url,
        "mime_type": poster.mime_type,
    }


@router.post("/gemini/poster-suggestions")
def generate_gemini_poster_suggestions(request: GeminiPosterRequest) -> dict[str, object]:
    gateway = _get_gemini_gateway()
    try:
        suggestions = gateway.generate_poster_suggestions(
            client_demand=request.client_demand,
            brand_context=request.brand_context,
            campaign_goal=request.campaign_goal,
            call_to_action=request.call_to_action,
            website_url=request.website_url,
            aspect_ratio=request.aspect_ratio,
            reference_image_data_url=request.reference_image_data_url,
            count=3,
        )
    except GeminiConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GeminiRequestError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return {
        "suggestions": [
            {
                "title": suggestion.title,
                "description": suggestion.description,
                "prompt": suggestion.prompt,
                "image_data_url": suggestion.image_data_url,
                "mime_type": suggestion.mime_type,
            }
            for suggestion in suggestions
        ]
    }


def _get_gemini_gateway() -> GeminiGateway:
    settings = get_settings()
    return GeminiGateway(
        api_key=settings.gemini_api_key,
        text_model=settings.gemini_text_model,
        image_model=settings.gemini_image_model,
    )
