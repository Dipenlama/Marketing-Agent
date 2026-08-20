import base64
import html
import json
import re
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from io import BytesIO
from typing import Any

from PIL import Image, ImageOps

from marketing_agent.domain.entities import ContentRequest, EvidenceChunk, GeneratedContent


_gemini_quota_blocked_until: dict[str, float] = {}


class GeminiConfigurationError(RuntimeError):
    pass


class GeminiRequestError(RuntimeError):
    pass


@dataclass(frozen=True)
class GeminiPosterResult:
    prompt: str
    image_data_url: str
    mime_type: str


@dataclass(frozen=True)
class GeminiPosterSuggestion:
    title: str
    description: str
    prompt: str
    image_data_url: str
    mime_type: str


@dataclass(frozen=True)
class DnaAgentReply:
    reply: str
    intent: str
    campaign_brief: str
    updates: dict[str, str]


@dataclass(frozen=True)
class GeminiBrandDnaResult:
    business_name: str
    tone: str
    audience: str
    source_summary: str
    colors: list[str]
    fonts: list[str]
    logo_url: str
    visual_style: str
    brand_values: list[str]


class GeminiGateway:
    def __init__(
        self,
        api_key: str,
        text_model: str = "gemini-3.5-flash",
        image_model: str = "gemini-3.1-flash-image",
    ) -> None:
        self._api_key = api_key
        self._text_model = text_model
        self._image_model = image_model
        self._endpoint = "https://generativelanguage.googleapis.com/v1beta/models"

    def generate_feedback(self, client_demand: str, draft: str, brand_context: str) -> str:
        prompt = (
            "You are a senior marketing reviewer. Give practical feedback on whether the draft "
            "meets the client's demand. Focus on brand fit, clarity, unsupported claims, CTA, "
            "channel suitability, and concrete improvements.\n\n"
            f"Client demand:\n{client_demand}\n\n"
            f"Brand/context:\n{brand_context}\n\n"
            f"Draft:\n{draft}\n\n"
            "Return concise feedback with: Summary, What works, What to improve, Revised direction."
        )
        response = self._request(
            {
                "model": self._text_model,
                "input": prompt,
                "generation_config": {"temperature": 0.7},
            }
        )
        return self._extract_text(response)

    def chat_about_brand_dna(
        self, message: str, business_dna: dict[str, Any]
    ) -> "DnaAgentReply":
        editable_fields = ("business_name", "tone", "audience", "source_summary")
        dna_lines = "\n".join(
            f"- {field}: {business_dna.get(field) or 'not set'}" for field in editable_fields
        )
        prompt = (
            "You are the IMA marketing agent embedded in a Business DNA review screen. "
            "Classify the user's message into exactly one intent:\n"
            "- \"campaign\": ONLY when the user explicitly asks to create, generate, launch, or "
            "build a campaign, poster, ad, flyer, banner, or other concrete marketing asset. The "
            "message must name that kind of deliverable — do not classify as \"campaign\" just "
            "because a message contains a verb like 'create', 'generate', 'make', or 'build' on "
            "its own.\n"
            "- \"chat\": everything else, including questions, small talk, and commands to edit "
            "their Business DNA profile (e.g. 'make the tone more playful', 'our audience is small "
            "business owners', 'generate a better summary of us'). When in doubt, choose \"chat\".\n"
            "Only propose an update for a field the user's message clearly asks to change. "
            "Never invent facts that aren't implied by the message or the current profile.\n\n"
            f"Current Business DNA:\n{dna_lines}\n\n"
            f"User message:\n{message}\n\n"
            "Return strict JSON with keys: intent (\"campaign\" or \"chat\"), "
            "reply (a short conversational response, 1-3 sentences; if intent is \"campaign\", "
            "confirm you're taking them to campaign creation), "
            "campaign_brief (only when intent is \"campaign\": a clear one or two sentence campaign "
            "brief rewritten from the user's request, suitable to hand directly to a campaign "
            "generator; omit or leave empty otherwise), "
            "updates (an object containing ONLY the fields from business_name, tone, audience, "
            "source_summary that should change, each mapped to its new full value; omit fields "
            "that are not changing, and return an empty object if nothing should change)."
        )
        try:
            response = self._request(
                {
                    "model": self._text_model,
                    "input": prompt,
                    "generation_config": {"temperature": 0.6},
                }
            )
            data = self._parse_json_object(self._extract_text(response))
        except (GeminiConfigurationError, GeminiRequestError):
            return self._fallback_dna_agent_reply(message)
        reply = str(data.get("reply") or "").strip() or "Got it."
        intent = str(data.get("intent") or "").strip().lower()
        intent = "campaign" if intent == "campaign" else "chat"
        campaign_brief = str(data.get("campaign_brief") or "").strip()
        raw_updates = data.get("updates")
        updates: dict[str, str] = {}
        if isinstance(raw_updates, dict):
            for field in editable_fields:
                value = raw_updates.get(field)
                if isinstance(value, str) and value.strip():
                    updates[field] = value.strip()
        return DnaAgentReply(
            reply=reply,
            intent=intent,
            campaign_brief=campaign_brief if intent == "campaign" else "",
            updates=updates,
        )

    def _fallback_dna_agent_reply(self, message: str) -> "DnaAgentReply":
        # Only match concrete marketing-asset nouns, not generic verbs like
        # "create"/"generate"/"make" on their own — those also show up in
        # ordinary questions and DNA-edit requests, which must stay in chat.
        campaign_keywords = (
            "campaign", "poster", "advert", " ad ", "flyer", "banner", "promo",
        )
        lowered = f" {message.lower().strip()} "
        if any(keyword in lowered for keyword in campaign_keywords):
            return DnaAgentReply(
                reply="Got it — taking you to campaign creation with that brief.",
                intent="campaign",
                campaign_brief=message.strip(),
                updates={},
            )
        return DnaAgentReply(
            reply=(
                "I've noted that, but I can't reach the AI service right now "
                "(quota or connectivity issue). Please try again shortly for a fuller response."
            ),
            intent="chat",
            campaign_brief="",
            updates={},
        )

    def generate_brand_dna(self, website_url: str) -> GeminiBrandDnaResult:
        website_colors = self._extract_website_colors(website_url)
        identity = self._extract_website_identity(website_url)
        prompt = (
            "Create a Brand DNA profile using only the scraped website evidence below. Do not invent "
            "products, credentials, audiences, or brand values that are not supported by that evidence. "
            "Return strict JSON with keys: business_name, tone, audience, source_summary, visual_style, "
            "brand_values. brand_values must be an array of 3-5 short values.\n\n"
            f"Website URL: {website_url}\n"
            f"Scraped site name: {identity.get('name') or 'not found'}\n"
            f"Meta description: {identity.get('description') or 'not found'}\n"
            f"Page headings: {identity.get('headings') or 'not found'}\n"
            f"Detected fonts: {', '.join(identity.get('fonts') or []) or 'not found'}\n"
            f"Detected colors: {', '.join(website_colors) or 'not found'}"
        )
        try:
            response = self._request(
                {
                    "model": self._text_model,
                    "input": prompt,
                    "generation_config": {"temperature": 0.6},
                }
            )
            text = self._extract_text(response)
            data = self._parse_json_object(text)
        except GeminiRequestError:
            data = self._fallback_brand_dna_data(website_url, identity)
        return GeminiBrandDnaResult(
            business_name=str(data.get("business_name") or "Client Brand"),
            tone=str(data.get("tone") or "Clear, helpful, confident"),
            audience=str(data.get("audience") or "Busy customers"),
            source_summary=str(
                data.get("source_summary")
                or "The client needs campaign assets aligned with its brand and approved source material."
            ),
            colors=(website_colors or self._clean_colors(data.get("colors")))[:4],
            fonts=(identity.get("fonts") or ["Arial", "Georgia"])[:3],
            logo_url=str(identity.get("logo_url") or ""),
            visual_style=str(data.get("visual_style") or "Clean, structured, brand-led"),
            brand_values=self._clean_string_list(data.get("brand_values"), 5),
        )

    def draft(self, request: ContentRequest, evidence: list[EvidenceChunk]) -> GeneratedContent:
        evidence_text = self._format_evidence(evidence)
        prompt = (
            "You are an intelligent marketing agent. Generate a polished, ready-to-edit "
            "marketing draft using only the provided client context and campaign request. "
            "Do not invent prices, guarantees, or unsupported claims. Keep the output practical, "
            "on-brand, and suitable for the requested channel.\n\n"
            f"Channel: {request.channel.value}\n"
            f"Audience persona: {request.audience_persona}\n"
            f"Campaign goal and client demand: {request.campaign_goal}\n"
            f"Call to action: {request.call_to_action}\n"
            f"Maximum words: {request.max_words}\n"
            f"Required keywords: {', '.join(request.required_keywords) or 'none'}\n\n"
            f"Client evidence:\n{evidence_text}\n\n"
            "Return only the marketing copy. Do not include markdown headings unless the channel "
            "naturally needs them."
        )
        response = self._request(
            {
                "model": self._text_model,
                "input": prompt,
                "generation_config": {"temperature": 0.8},
            }
        )
        body = self._extract_text(response).strip()
        return GeneratedContent(
            title=f"{request.channel.value.replace('_', ' ').title()} Draft",
            body=body,
            citations=evidence,
        )

    def revise(self, draft: GeneratedContent, instructions: list[str]) -> GeneratedContent:
        prompt = (
            "Revise this marketing draft according to the validation notes. Preserve factual "
            "accuracy and do not add unsupported claims.\n\n"
            f"Draft:\n{draft.body}\n\n"
            f"Validation notes:\n{chr(10).join(f'- {item}' for item in instructions)}\n\n"
            "Return only the revised marketing copy."
        )
        response = self._request(
            {
                "model": self._text_model,
                "input": prompt,
                "generation_config": {"temperature": 0.5},
            }
        )
        return GeneratedContent(
            title=draft.title,
            body=self._extract_text(response).strip(),
            citations=draft.citations,
        )

    def generate_poster(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
        website_url: str = "",
        aspect_ratio: str = "",
        reference_image_data_url: str = "",
    ) -> GeminiPosterResult:
        suggestion = self.generate_poster_suggestions(
            client_demand=client_demand,
            brand_context=brand_context,
            campaign_goal=campaign_goal,
            call_to_action=call_to_action,
            website_url=website_url,
            aspect_ratio=aspect_ratio,
            reference_image_data_url=reference_image_data_url,
            count=1,
        )[0]
        return GeminiPosterResult(
            prompt=suggestion.prompt,
            image_data_url=suggestion.image_data_url,
            mime_type=suggestion.mime_type,
        )

    def generate_poster_suggestions(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
        website_url: str = "",
        aspect_ratio: str = "",
        reference_image_data_url: str = "",
        count: int = 3,
    ) -> list[GeminiPosterSuggestion]:
        locked_reference = (
            reference_image_data_url
            if re.match(r"^data:image/(?!svg\+xml)[\w.+-]+;base64,", reference_image_data_url, re.I)
            else ""
        )
        website_images = (
            [locked_reference]
            if locked_reference
            else self._extract_website_images(website_url, client_demand)
        )
        website_colors = self._extract_website_colors(website_url)
        website_identity = self._extract_website_identity(website_url)
        brand_colors = (
            self._extract_hex_colors(brand_context)
            if locked_reference
            else website_colors or self._extract_hex_colors(brand_context)
        )
        canvas_width, canvas_height = self._poster_dimensions(client_demand, aspect_ratio)
        specs = self._generate_poster_specs(
            client_demand=client_demand,
            brand_context=brand_context,
            campaign_goal=campaign_goal,
            call_to_action=call_to_action,
            count=count,
        )

        suggestions: list[GeminiPosterSuggestion] = []
        for index, spec in enumerate(specs[:count]):
            # Apply the privacy/copy guard again at the final rendering
            # boundary. This protects against model responses or fallback
            # paths that reintroduce the raw user request after selection.
            spec = self._sanitize_poster_specs(
                [spec],
                client_demand,
                campaign_goal,
                call_to_action,
                brand_context,
            )[0]
            prompt = self._build_image_prompt(
                client_demand=client_demand,
                brand_context=brand_context,
                campaign_goal=campaign_goal,
                call_to_action=call_to_action,
                title=str(spec.get("title") or f"Poster concept {index + 1}"),
            )
            image_url = website_images[index % len(website_images)] if website_images else ""
            ai_photo = ""
            if not locked_reference:
                ai_photo = self._generate_ai_campaign_photo(
                    source_image=image_url,
                    brand_context=brand_context,
                    campaign_goal=campaign_goal,
                    spec=spec,
                    variation=index,
                    canvas_width=canvas_width,
                    canvas_height=canvas_height,
                )
            svg = self._generate_svg_social_poster_from_spec(
                spec=spec,
                call_to_action=call_to_action,
                image_url=ai_photo or image_url,
                index=index,
                brand_colors=brand_colors,
                canvas_width=canvas_width,
                canvas_height=canvas_height,
                font_family=str((website_identity.get("fonts") or ["Arial"])[0]),
                logo_url=str(
                    website_identity.get("logo_data_url")
                    or website_identity.get("logo_url")
                    or ""
                ),
                logo_tone=str(website_identity.get("logo_tone") or "unknown"),
            )
            image_data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
            suggestions.append(
                GeminiPosterSuggestion(
                    title=self._poster_copy(
                        spec.get("headline"),
                        spec.get("title") or f"Poster concept {index + 1}",
                        46,
                    ),
                    description=self._poster_copy(
                        spec.get("subheadline"),
                        spec.get("description")
                        or "A brand-aligned campaign generated from Business DNA.",
                        130,
                    ),
                    prompt=prompt,
                    image_data_url=f"data:image/svg+xml;base64,{image_data}",
                    mime_type="image/svg+xml",
                )
            )

        return suggestions

    def _generate_ai_campaign_photo(
        self,
        source_image: str,
        brand_context: str,
        campaign_goal: str,
        spec: dict[str, Any],
        variation: int,
        canvas_width: int,
        canvas_height: int,
    ) -> str:
        if not source_image.startswith("data:image/"):
            return ""
        header, separator, image_data = source_image.partition(",")
        mime_match = re.match(r"data:(image/[\w.+-]+);base64$", header, re.I)
        if not separator or not mime_match or not image_data:
            return ""

        photo_ratio = "1:1" if canvas_width > canvas_height else (
            "4:3" if canvas_height / canvas_width > 1.55 else "3:2"
        )
        directions = (
            "documentary editorial photography, candid human moment, calm negative space",
            "premium campaign photography, confident subject, architectural depth",
            "detail-led brand photography, authentic activity, refined natural light",
        )
        prompt = (
            "Art-direct the supplied website photograph into a polished campaign photograph. "
            "Preserve the real people, place, product, and factual visual identity from the source. "
            "Do not invent uniforms, buildings, products, certificates, or achievements. "
            f"Creative direction: {directions[variation % len(directions)]}. "
            f"Campaign goal: {campaign_goal}. Concept: {spec.get('headline') or spec.get('title')}. "
            f"Brand DNA: {brand_context}. "
            "Use the supplied brand colors subtly through lighting, wardrobe accents, or environment; "
            "keep skin tones natural. Create one clear focal point with intentional framing and enough "
            "visual breathing room. No text, letters, numbers, logos, badges, watermarks, UI, poster "
            "layouts, borders, buttons, collages, gradients, or decorative graphics. Output photography only."
        )
        try:
            response = self._request(
                {
                    "model": self._image_model,
                    "input": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image",
                            "mime_type": mime_match.group(1),
                            "data": image_data,
                        },
                    ],
                    "generation_config": {
                        "response_modalities": ["IMAGE"],
                        "response_format": {
                            "image": {"aspect_ratio": photo_ratio, "image_size": "1K"}
                        },
                    },
                }
            )
            generated_data, generated_mime = self._extract_image(response)
            if generated_mime == "image/svg+xml":
                return ""
            return f"data:{generated_mime};base64,{generated_data}"
        except (GeminiConfigurationError, GeminiRequestError):
            return ""

    def _build_image_prompt(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
        title: str,
    ) -> str:
        prompt = (
            "Create a marketing campaign image in the format, dimensions, and safe-area composition "
            "specified by the client demand. The image should be clean, modern, brand-safe, and suitable "
            "for the requested digital channel. "
            "Use strong visual hierarchy, generous spacing, a clear focal point, and a polished commercial "
            "design style. Keep text minimal and readable. Do not use fake logos, watermarks, tiny text, "
            "or unsupported claims.\n\n"
            f"Suggested concept title: {title}\n"
            f"Client demand: {client_demand}\n"
            f"Brand/context: {brand_context}\n"
            f"Campaign goal: {campaign_goal}\n"
            f"Call to action text to include if possible: {call_to_action}\n"
        )
        return prompt

    def _generate_image_poster(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
    ) -> GeminiPosterResult:
        prompt = self._build_image_prompt(
            client_demand=client_demand,
            brand_context=brand_context,
            campaign_goal=campaign_goal,
            call_to_action=call_to_action,
            title="Primary social media poster",
        )
        response = self._request(
            {"model": self._image_model, "input": [{"type": "text", "text": prompt}]}
        )
        try:
            image_data, mime_type = self._extract_image(response)
        except GeminiRequestError:
            svg = self._generate_svg_social_poster(
                client_demand=client_demand,
                brand_context=brand_context,
                campaign_goal=campaign_goal,
                call_to_action=call_to_action,
            )
            image_data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
            mime_type = "image/svg+xml"

        return GeminiPosterResult(
            prompt=prompt,
            image_data_url=f"data:{mime_type};base64,{image_data}",
            mime_type=mime_type,
        )

    def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        global _gemini_quota_blocked_until
        if not self._api_key:
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is not set. Add it to backend/.env and restart the backend."
            )

        model = payload.get("model")
        if not isinstance(model, str) or not model:
            raise GeminiRequestError("Gemini request did not include a model.")
        if time.monotonic() < _gemini_quota_blocked_until.get(model, 0.0):
            raise GeminiRequestError("Gemini quota cooldown is active; using local fallback.")

        body = json.dumps(self._to_generate_content_body(payload)).encode("utf-8")
        url = f"{self._endpoint}/{model}:generateContent?key={self._api_key}"
        request = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            if error.code == 429:
                retry_match = re.search(r'"retryDelay"\s*:\s*"(\d+)s"', details)
                retry_seconds = int(retry_match.group(1)) if retry_match else 60
                _gemini_quota_blocked_until[model] = time.monotonic() + max(10, retry_seconds)
            if error.code == 429 and payload.get("model") == self._image_model:
                svg = self._generate_svg_social_poster_from_quota_fallback(payload)
                return {
                    "fallback_image": {
                        "data": base64.b64encode(svg.encode("utf-8")).decode("ascii"),
                        "mime_type": "image/svg+xml",
                    }
                }
            raise GeminiRequestError(f"Gemini API request failed: {error.code} {details}") from error
        except urllib.error.URLError as error:
            raise GeminiRequestError(f"Could not reach Gemini API: {error.reason}") from error

    def _to_generate_content_body(self, payload: dict[str, Any]) -> dict[str, Any]:
        input_value = payload.get("input", "")
        generation_config = payload.get("generation_config") or {}

        if isinstance(input_value, str):
            parts = [{"text": input_value}]
        elif isinstance(input_value, list):
            parts = []
            for item in input_value:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "text" and item.get("text"):
                    parts.append({"text": item["text"]})
                elif (
                    item.get("type") == "image"
                    and item.get("data")
                    and item.get("mime_type")
                ):
                    parts.append(
                        {
                            "inline_data": {
                                "mime_type": item["mime_type"],
                                "data": item["data"],
                            }
                        }
                    )
        else:
            parts = [{"text": str(input_value)}]

        body: dict[str, Any] = {"contents": [{"parts": parts}]}
        if isinstance(generation_config, dict) and generation_config:
            body["generationConfig"] = self._camelize_value(generation_config)
        return body

    def _camelize_value(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {
                self._to_camel_case(str(key)): self._camelize_value(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [self._camelize_value(item) for item in value]
        return value

    def _to_camel_case(self, value: str) -> str:
        parts = value.split("_")
        return parts[0] + "".join(part.capitalize() for part in parts[1:])

    def _format_evidence(self, evidence: list[EvidenceChunk]) -> str:
        if not evidence:
            return "No retrieved evidence was available. Keep claims general and avoid specifics."

        return "\n".join(
            f"- {chunk.citation}: {chunk.text}" for chunk in evidence
        )

    def _extract_text(self, response: dict[str, Any]) -> str:
        if isinstance(response.get("output_text"), str):
            return response["output_text"]

        text_parts = list(self._walk_values(response, "text"))
        if text_parts:
            return "\n".join(str(part) for part in text_parts if part)

        raise GeminiRequestError("Gemini response did not include text output.")

    def _extract_image(self, response: dict[str, Any]) -> tuple[str, str]:
        fallback_image = response.get("fallback_image")
        if isinstance(fallback_image, dict) and isinstance(fallback_image.get("data"), str):
            return fallback_image["data"], fallback_image.get("mime_type") or "image/svg+xml"

        output_image = response.get("output_image")
        if isinstance(output_image, dict) and isinstance(output_image.get("data"), str):
            return output_image["data"], output_image.get("mime_type") or "image/png"

        # Gemini image models may emit interim thinking images. Prefer the final
        # non-thinking part so campaign assets never use a draft composition.
        candidates = response.get("candidates")
        if isinstance(candidates, list):
            for candidate in reversed(candidates):
                if not isinstance(candidate, dict):
                    continue
                content = candidate.get("content")
                parts = content.get("parts") if isinstance(content, dict) else None
                if not isinstance(parts, list):
                    continue
                for part in reversed(parts):
                    if not isinstance(part, dict) or part.get("thought") is True:
                        continue
                    inline_data = part.get("inlineData") or part.get("inline_data")
                    if not isinstance(inline_data, dict):
                        continue
                    data = inline_data.get("data")
                    mime_type = inline_data.get("mimeType") or inline_data.get("mime_type")
                    if isinstance(data, str) and str(mime_type or "").startswith("image/"):
                        self._validate_base64(data)
                        return data, str(mime_type)

        for value in self._walk_objects(response):
            data = value.get("data")
            mime_type = value.get("mime_type") or value.get("mimeType") or "image/png"
            if isinstance(data, str) and str(mime_type).startswith("image/"):
                self._validate_base64(data)
                return data, str(mime_type)

        raise GeminiRequestError("Gemini response did not include image output.")

    def _generate_svg_social_poster_from_quota_fallback(self, payload: dict[str, Any]) -> str:
        input_value = payload.get("input", "")
        if isinstance(input_value, list):
            prompt = " ".join(
                str(item.get("text", "")) for item in input_value if isinstance(item, dict)
            )
        else:
            prompt = str(input_value)

        return self._generate_svg_social_poster(
            client_demand=prompt,
            brand_context="Generated as SVG because Gemini image quota is unavailable.",
            campaign_goal=prompt,
            call_to_action="Learn more",
        )

    def _generate_svg_social_poster(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
    ) -> str:
        prompt = (
            "Create strict JSON for a square social media poster. Do not include markdown. "
            "Keys: headline, subheadline, cta, background_color, accent_color, text_color. "
            "Use short readable copy related to the campaign subject. Treat the client demand as "
            "an internal brief: never copy or print the user's request wording verbatim. Rewrite it "
            "as polished promotional content. Colors must be hex values.\n\n"
            f"Client demand: {client_demand}\n"
            f"Brand context: {brand_context}\n"
            f"Campaign goal: {campaign_goal}\n"
            f"Call to action: {call_to_action}\n"
        )

        try:
            response = self._request(
                {
                    "model": self._text_model,
                    "input": prompt,
                    "generation_config": {"temperature": 0.7},
                }
            )
            data = self._parse_json_object(self._extract_text(response))
        except GeminiRequestError:
            data = {}

        source_goal = campaign_goal
        if campaign_goal.strip().lower() == "social media marketing campaign":
            source_goal = client_demand
        fallback_spec = self._fallback_poster_specs(
            client_demand, brand_context, source_goal, call_to_action
        )[0]
        headline = self._safe_single_poster_copy(
            data.get("headline"), fallback_spec["headline"], client_demand, source_goal
        )
        subheadline = self._safe_single_poster_copy(
            data.get("subheadline"), fallback_spec["subheadline"], client_demand, source_goal
        )
        cta = self._poster_text(data.get("cta"), call_to_action or "Learn more")
        background = self._poster_color(data.get("background_color"), "#10202b")
        accent = self._poster_color(data.get("accent_color"), "#7dd3c7")
        text_color = self._poster_color(data.get("text_color"), "#ffffff")

        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080" viewBox="0 0 1080 1080">
  <rect width="1080" height="1080" fill="{background}"/>
  <rect x="72" y="72" width="936" height="936" rx="36" fill="none" stroke="{accent}" stroke-width="6" opacity="0.95"/>
  <circle cx="850" cy="220" r="132" fill="{accent}" opacity="0.18"/>
  <circle cx="230" cy="870" r="170" fill="{accent}" opacity="0.12"/>
  <text x="96" y="168" fill="{accent}" font-family="Arial, Helvetica, sans-serif" font-size="34" font-weight="700">SOCIAL CAMPAIGN</text>
  <foreignObject x="96" y="250" width="820" height="330">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family: Arial, Helvetica, sans-serif; color: {text_color}; font-size: 86px; line-height: 0.98; font-weight: 800; letter-spacing: 0;">
      {html.escape(headline)}
    </div>
  </foreignObject>
  <foreignObject x="96" y="620" width="780" height="170">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family: Arial, Helvetica, sans-serif; color: {text_color}; opacity: 0.82; font-size: 38px; line-height: 1.24; font-weight: 500;">
      {html.escape(subheadline)}
    </div>
  </foreignObject>
  <rect x="96" y="838" width="420" height="96" rx="18" fill="{accent}"/>
  <text x="132" y="900" fill="#06131a" font-family="Arial, Helvetica, sans-serif" font-size="36" font-weight="800">{html.escape(cta[:28])}</text>
  <text x="96" y="982" fill="{text_color}" opacity="0.52" font-family="Arial, Helvetica, sans-serif" font-size="26">Generated with Intelligent Marketing Agent</text>
</svg>"""

    def _safe_single_poster_copy(
        self, value: Any, fallback: str, client_demand: str, campaign_goal: str
    ) -> str:
        text = self._poster_text(value, fallback)
        normalized = self._normalized_copy(text)
        request_text = self._normalized_copy(campaign_goal)
        demand_text = self._normalized_copy(client_demand)
        generic = {"built for real impact", "launch your next campaign", "social campaign"}
        if normalized in generic or self._looks_like_internal_request(normalized):
            return self._poster_text(fallback, fallback)
        if request_text and len(request_text) > 24 and request_text in normalized:
            return self._poster_text(fallback, fallback)
        if demand_text and len(demand_text) > 24 and demand_text in normalized:
            return self._poster_text(fallback, fallback)
        return text

    def _poster_text(self, value: Any, fallback: str) -> str:
        text = str(value or fallback).strip()
        return text[:120]

    def _poster_color(self, value: Any, fallback: str) -> str:
        color = str(value or "").strip()
        if len(color) in {4, 7} and color.startswith("#"):
            return html.escape(color)
        return fallback

    def _poster_copy(self, value: Any, fallback: str, limit: int) -> str:
        text = re.sub(r"\s+", " ", str(value or fallback)).strip()
        if len(text) <= limit:
            return text
        shortened = text[: limit + 1].rsplit(" ", 1)[0].rstrip(".,;:!?")
        return shortened or text[:limit]

    def _poster_dimensions(self, client_demand: str, aspect_ratio: str = "") -> tuple[int, int]:
        sizes = {
            (1, 1): (1080, 1080),
            (4, 5): (1080, 1350),
            (9, 16): (1080, 1920),
            (16, 9): (1600, 900),
        }
        explicit = re.fullmatch(r"\s*(\d+)\s*[:/]\s*(\d+)\s*", aspect_ratio)
        if explicit:
            ratio = (int(explicit.group(1)), int(explicit.group(2)))
            if ratio in sizes:
                return sizes[ratio]
        match = re.search(r"aspect\s*ratio\s*[:=]?\s*(\d+)\s*[:/]\s*(\d+)", client_demand, re.I)
        ratio = (int(match.group(1)), int(match.group(2))) if match else (4, 5)
        return sizes.get(ratio, (1080, 1350))

    def _extract_hex_colors(self, value: str) -> list[str]:
        colors: list[str] = []
        for match in re.findall(r"(?<![\w-])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![\w-])", value):
            normalized = self._normalize_color(match)
            if normalized and normalized not in colors:
                colors.append(normalized)
        return colors

    def _normalize_color(self, value: str) -> str | None:
        color = value.strip().lower()
        if re.fullmatch(r"#[0-9a-f]{3}", color):
            color = "#" + "".join(character * 2 for character in color[1:])
        if not re.fullmatch(r"#[0-9a-f]{6}", color):
            return None
        return color.upper()

    def _color_luminance(self, color: str) -> float:
        normalized = self._normalize_color(color) or "#000000"
        values = [int(normalized[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in values]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    def _contrast_ratio(self, first: str, second: str) -> float:
        light, dark = sorted(
            (self._color_luminance(first), self._color_luminance(second)), reverse=True
        )
        return (light + 0.05) / (dark + 0.05)

    def _color_saturation(self, color: str) -> float:
        normalized = self._normalize_color(color) or "#000000"
        channels = [int(normalized[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        highest, lowest = max(channels), min(channels)
        return 0.0 if highest == 0 else (highest - lowest) / highest

    def _color_chroma(self, color: str) -> float:
        normalized = self._normalize_color(color) or "#000000"
        channels = [int(normalized[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        return max(channels) - min(channels)

    def _mix_colors(self, first: str, second: str, second_weight: float) -> str:
        first_color = self._normalize_color(first) or "#000000"
        second_color = self._normalize_color(second) or "#000000"
        weight = min(1.0, max(0.0, second_weight))
        channels = []
        for index in (1, 3, 5):
            first_channel = int(first_color[index : index + 2], 16)
            second_channel = int(second_color[index : index + 2], 16)
            channels.append(round(first_channel * (1 - weight) + second_channel * weight))
        return "#" + "".join(f"{channel:02X}" for channel in channels)

    def _harmonize_poster_palette(
        self, brand_colors: list[str], spec: dict[str, Any], index: int
    ) -> tuple[str, str, str]:
        colors: list[str] = []
        for value in brand_colors:
            normalized = self._normalize_color(value)
            if normalized and normalized not in colors:
                colors.append(normalized)
        if not colors:
            for key in ("background_color", "accent_color", "text_color"):
                normalized = self._normalize_color(str(spec.get(key) or ""))
                if normalized and normalized not in colors:
                    colors.append(normalized)
        if not colors:
            colors = ["#14201E", "#58C9B2", "#F4F1EB"]

        ordered = sorted(colors, key=self._color_luminance)
        chromatic = sorted(
            (
                color
                for color in colors
                if self._color_saturation(color) >= 0.18 and self._color_chroma(color) >= 0.16
            ),
            key=self._color_luminance,
        )
        light_neutrals = [
            color
            for color in ordered
            if self._color_saturation(color) < 0.18 and self._color_luminance(color) >= 0.78
        ]
        if index % 3 == 1 and light_neutrals:
            neutral = light_neutrals[-1]
            background = self._mix_colors(neutral, chromatic[0], 0.055) if chromatic else neutral
        elif chromatic:
            background = chromatic[min(index % 3, len(chromatic) - 1)]
        else:
            background = ordered[0]
        text_color = max(("#111513", "#FFFFFF"), key=lambda color: self._contrast_ratio(background, color))
        accent_candidates = [color for color in colors if color != background]
        accent = max(
            accent_candidates or ["#58C9B2"],
            key=lambda color: (
                self._contrast_ratio(background, color) >= 2.0,
                self._color_saturation(color),
                self._contrast_ratio(background, color),
            ),
        )
        if self._contrast_ratio(background, accent) < 2.0:
            source = chromatic[-1] if chromatic else accent
            contrast_target = "#FFFFFF" if self._color_luminance(background) < 0.45 else "#000000"
            accent = self._mix_colors(source, contrast_target, 0.58)
        return background, accent, text_color

    def _render_legacy_poster_layout(
        self,
        index: int,
        width: int,
        height: int,
        headline: str,
        subheadline: str,
        cta: str,
        background: str,
        accent: str,
        text_color: str,
        image_url: str,
        image_alignment: str,
        font_family: str = "Arial",
        logo_url: str = "",
        logo_tone: str = "unknown",
        eyebrow: str = "FEATURED CAMPAIGN",
    ) -> str:
        margin = max(52, round(width * 0.065))
        radius = max(18, round(width * 0.022))
        headline_size = max(54, min(94, round(width * 0.067)))
        body_size = max(26, min(38, round(width * 0.027)))
        label_size = max(20, min(28, round(width * 0.02)))
        button_height = max(68, round(width * 0.066))
        button_width = min(round(width * 0.42), max(240, 120 + len(cta) * 18))
        button_text = max(("#111513", "#FFFFFF"), key=lambda color: self._contrast_ratio(accent, color))
        safe_headline = html.escape(headline)
        safe_subheadline = html.escape(subheadline)
        safe_cta = html.escape(cta)
        safe_eyebrow = html.escape(eyebrow)
        safe_font = re.sub(r"[^\w\s-]", "", font_family).strip() or "Arial"
        typeface = f"'{safe_font}', Arial, Helvetica, sans-serif"
        safe_logo = html.escape(logo_url, quote=True)
        logo_width = round(width * 0.18)
        logo_height = round(min(height * 0.065, width * 0.07))
        logo_x = width - margin - logo_width
        logo_y = margin
        logo_padding = max(14, round(width * 0.014))
        logo_panel = ""
        if logo_url:
            if logo_tone == "light":
                panel_color, panel_opacity = "#101820", "0.86"
            elif logo_tone == "dark":
                panel_color, panel_opacity = "#FFFFFF", "0.90"
            else:
                panel_color = "#101820" if self._color_luminance(background) > 0.55 else "#FFFFFF"
                panel_opacity = "0.78"
            logo_panel = (
                f'<rect x="{logo_x - logo_padding}" y="{logo_y - logo_padding}" '
                f'width="{logo_width + 2 * logo_padding}" height="{logo_height + 2 * logo_padding}" '
                f'rx="{round(radius * 0.55)}" fill="{panel_color}" opacity="{panel_opacity}"/>'
            )
        logo_markup = (
            f'{logo_panel}<image href="{safe_logo}" x="{logo_x}" y="{logo_y}" '
            f'width="{logo_width}" height="{logo_height}" preserveAspectRatio="xMaxYMid meet"/>'
            if logo_url
            else ""
        )
        image_or_art = (
            f'<image href="{image_url}" width="{width}" height="{height}" '
            f'preserveAspectRatio="{image_alignment} slice"/>'
            if image_url
            else (
                f'<rect width="{width}" height="{height}" fill="{background}"/>'
                f'<path d="M0 {round(height * 0.34)} L{width} {round(height * 0.12)} '
                f'L{width} {round(height * 0.5)} L0 {round(height * 0.68)} Z" fill="{accent}" opacity="0.18"/>'
            )
        )

        defs = f"""
  <defs>
    <linearGradient id="shade{index}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="18%" stop-color="{background}" stop-opacity="0.02"/>
      <stop offset="72%" stop-color="{background}" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="{background}" stop-opacity="1"/>
    </linearGradient>
    <clipPath id="photo{index}"><rect x="{margin}" y="{margin}" width="{width - 2 * margin}" height="{round(height * 0.6)}" rx="{radius}"/></clipPath>
  </defs>"""

        if index % 3 == 1:
            content_y = round(height * 0.56)
            return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  {defs}
  {image_or_art}
  <rect width="{width}" height="{height}" fill="url(#shade{index})"/>
  {logo_markup}
  <rect x="{margin}" y="{margin}" width="{round(width * 0.14)}" height="8" rx="4" fill="{accent}"/>
  <text x="{margin}" y="{content_y}" fill="{accent}" font-family="{typeface}" font-size="{label_size}" font-weight="700">{safe_eyebrow}</text>
  <foreignObject x="{margin}" y="{content_y + 34}" width="{width - 2 * margin}" height="{round(height * 0.18)}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{headline_size}px;line-height:1.02;font-weight:800;letter-spacing:0;max-height:2.08em;overflow:hidden;overflow-wrap:anywhere;">{safe_headline}</div>
  </foreignObject>
  <foreignObject x="{margin}" y="{round(height * 0.76)}" width="{round(width * 0.78)}" height="{round(height * 0.1)}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{body_size}px;line-height:1.32;font-weight:450;opacity:.9;max-height:2.7em;overflow:hidden;">{safe_subheadline}</div>
  </foreignObject>
  <rect x="{margin}" y="{height - margin - button_height}" width="{button_width}" height="{button_height}" rx="{round(button_height / 2)}" fill="{accent}"/>
  <text x="{margin + round(button_width / 2)}" y="{height - margin - round(button_height * 0.36)}" text-anchor="middle" fill="{button_text}" font-family="{typeface}" font-size="{round(body_size * 0.82)}" font-weight="800">{safe_cta}</text>
</svg>"""

        if width > height:
            photo_width = round(width * 0.52)
            content_x = round(width * 0.59)
            content_width = width - content_x - margin
            landscape_headline_size = max(54, min(76, round(content_width * 0.12)))
            landscape_photo = (
                f'<clipPath id="landscapePhoto{index}"><rect x="{margin}" y="{margin}" width="{photo_width - margin}" height="{height - 2 * margin}" rx="{radius}"/></clipPath>'
                f'<image href="{image_url}" x="{margin}" y="{margin}" width="{photo_width - margin}" height="{height - 2 * margin}" preserveAspectRatio="{image_alignment} slice" clip-path="url(#landscapePhoto{index})"/>'
                if image_url
                else (
                    f'<rect x="{margin}" y="{margin}" width="{photo_width - margin}" height="{height - 2 * margin}" rx="{radius}" fill="{accent}" opacity="0.18"/>'
                    f'<path d="M{margin} {height - margin} L{round(photo_width * 0.48)} {round(height * 0.24)} L{photo_width} {round(height * 0.62)} L{photo_width} {height - margin} Z" fill="{accent}" opacity="0.35"/>'
                )
            )
            return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="{width}" height="{height}" fill="{background}"/>
  {landscape_photo}
  {logo_markup}
  <rect x="{content_x}" y="{round(height * 0.16)}" width="{round(content_width * 0.32)}" height="8" rx="4" fill="{accent}"/>
  <text x="{content_x}" y="{round(height * 0.25)}" fill="{accent}" font-family="{typeface}" font-size="{label_size}" font-weight="700">{safe_eyebrow}</text>
  <foreignObject x="{content_x}" y="{round(height * 0.29)}" width="{content_width}" height="{round(height * 0.31)}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{landscape_headline_size}px;line-height:1.02;font-weight:800;letter-spacing:0;max-height:3.08em;overflow:hidden;overflow-wrap:anywhere;">{safe_headline}</div>
  </foreignObject>
  <foreignObject x="{content_x}" y="{round(height * 0.62)}" width="{content_width}" height="{round(height * 0.13)}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{body_size}px;line-height:1.32;font-weight:450;opacity:.84;max-height:2.7em;overflow:hidden;">{safe_subheadline}</div>
  </foreignObject>
  <rect x="{content_x}" y="{height - margin - button_height}" width="{button_width}" height="{button_height}" rx="{round(button_height / 2)}" fill="{accent}"/>
  <text x="{content_x + round(button_width / 2)}" y="{height - margin - round(button_height * 0.36)}" text-anchor="middle" fill="{button_text}" font-family="{typeface}" font-size="{round(body_size * 0.82)}" font-weight="800">{safe_cta}</text>
</svg>"""

        photo_height = round(height * (0.5 if width <= height else 0.58))
        photo_y = margin
        content_y = photo_y + photo_height + round(height * 0.055)
        photo = (
            f'<image href="{image_url}" x="{margin}" y="{photo_y}" width="{width - 2 * margin}" height="{photo_height}" preserveAspectRatio="{image_alignment} slice" clip-path="url(#photo{index})"/>'
            if image_url
            else (
                f'<rect x="{margin}" y="{photo_y}" width="{width - 2 * margin}" height="{photo_height}" rx="{radius}" fill="{accent}" opacity="0.16"/>'
                f'<path d="M{margin} {photo_y + photo_height} L{round(width * 0.48)} {photo_y + round(photo_height * 0.24)} L{width - margin} {photo_y + round(photo_height * 0.66)} L{width - margin} {photo_y + photo_height} Z" fill="{accent}" opacity="0.32"/>'
            )
        )
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  {defs}
  <rect width="{width}" height="{height}" fill="{background}"/>
  {photo}
  {logo_markup}
  <text x="{margin}" y="{content_y}" fill="{accent}" font-family="{typeface}" font-size="{label_size}" font-weight="700">{safe_eyebrow}</text>
  <foreignObject x="{margin}" y="{content_y + 30}" width="{width - 2 * margin}" height="{round(height * 0.15)}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{headline_size}px;line-height:1.02;font-weight:800;letter-spacing:0;max-height:2.08em;overflow:hidden;overflow-wrap:anywhere;">{safe_headline}</div>
  </foreignObject>
  <foreignObject x="{margin}" y="{round(height * 0.78)}" width="{round(width * 0.76)}" height="{round(height * 0.09)}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{body_size}px;line-height:1.32;font-weight:450;opacity:.84;max-height:2.7em;overflow:hidden;">{safe_subheadline}</div>
  </foreignObject>
  <rect x="{margin}" y="{height - margin - button_height}" width="{button_width}" height="{button_height}" rx="{round(button_height / 2)}" fill="{accent}"/>
  <text x="{margin + round(button_width / 2)}" y="{height - margin - round(button_height * 0.36)}" text-anchor="middle" fill="{button_text}" font-family="{typeface}" font-size="{round(body_size * 0.82)}" font-weight="800">{safe_cta}</text>
</svg>"""

    def _render_poster_layout(
        self,
        index: int,
        width: int,
        height: int,
        headline: str,
        subheadline: str,
        cta: str,
        background: str,
        accent: str,
        text_color: str,
        image_url: str,
        image_alignment: str,
        font_family: str = "Arial",
        logo_url: str = "",
        logo_tone: str = "unknown",
        eyebrow: str = "FEATURED CAMPAIGN",
    ) -> str:
        margin = max(48, round(width * 0.062))
        radius = max(14, round(width * 0.018))
        safe_font = re.sub(r"[^\w\s-]", "", font_family).strip() or "Arial"
        typeface = f"'{safe_font}', Arial, Helvetica, sans-serif"
        safe_headline = html.escape(headline)
        safe_subheadline = html.escape(subheadline)
        safe_cta = html.escape(cta)
        safe_eyebrow = html.escape(eyebrow)
        safe_image = image_url
        safe_logo = html.escape(logo_url, quote=True)
        headline_size = 68 if len(headline) <= 30 else 58
        if width > height:
            headline_size = 64 if len(headline) <= 30 else 54
        body_size = 27
        label_size = 19
        button_height = 62
        button_width = min(round(width * 0.34), max(210, 100 + len(cta) * 16))
        button_text = max(
            ("#111513", "#FFFFFF"), key=lambda color: self._contrast_ratio(accent, color)
        )

        logo_markup = ""
        if logo_url:
            logo_width = round(width * 0.18)
            logo_height = round(min(height * 0.052, width * 0.055))
            logo_x = width - margin - logo_width
            logo_y = margin
            panel_color = "#101820" if logo_tone == "light" else "#FFFFFF"
            panel_opacity = "0.88" if logo_tone in {"light", "dark"} else "0.82"
            logo_markup = (
                f'<rect x="{logo_x - 12}" y="{logo_y - 10}" width="{logo_width + 24}" '
                f'height="{logo_height + 20}" rx="10" fill="{panel_color}" opacity="{panel_opacity}"/>'
                f'<image href="{safe_logo}" x="{logo_x}" y="{logo_y}" width="{logo_width}" '
                f'height="{logo_height}" preserveAspectRatio="xMaxYMid meet"/>'
            )

        if width > height:
            photo_x = margin
            photo_y = margin
            photo_width = round(width * 0.49)
            photo_height = height - 2 * margin
            content_x = round(width * 0.57)
            content_width = width - content_x - margin
            photo = (
                f'<image href="{safe_image}" x="{photo_x}" y="{photo_y}" width="{photo_width}" '
                f'height="{photo_height}" preserveAspectRatio="{image_alignment} slice" '
                f'clip-path="url(#cleanPhoto{index})"/>'
                if safe_image
                else f'<rect x="{photo_x}" y="{photo_y}" width="{photo_width}" height="{photo_height}" rx="{radius}" fill="{accent}" opacity="0.18"/>'
            )
            return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs><clipPath id="cleanPhoto{index}"><rect x="{photo_x}" y="{photo_y}" width="{photo_width}" height="{photo_height}" rx="{radius}"/></clipPath></defs>
  <rect width="{width}" height="{height}" fill="{background}"/>
  {photo}
  {logo_markup}
  <rect x="{content_x}" y="{round(height * 0.2)}" width="54" height="5" rx="2.5" fill="{accent}"/>
  <text x="{content_x}" y="{round(height * 0.29)}" fill="{accent}" font-family="{typeface}" font-size="{label_size}" font-weight="750">{safe_eyebrow}</text>
  <foreignObject x="{content_x}" y="{round(height * 0.33)}" width="{content_width}" height="{round(height * 0.26)}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{headline_size}px;line-height:1.06;font-weight:800;letter-spacing:0;max-height:2.12em;overflow:hidden;overflow-wrap:anywhere;">{safe_headline}</div>
  </foreignObject>
  <foreignObject x="{content_x}" y="{round(height * 0.62)}" width="{content_width}" height="{round(height * 0.13)}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{body_size}px;line-height:1.38;font-weight:450;opacity:.84;max-height:2.8em;overflow:hidden;">{safe_subheadline}</div>
  </foreignObject>
  <rect x="{content_x}" y="{height - margin - button_height}" width="{button_width}" height="{button_height}" rx="8" fill="{accent}"/>
  <text x="{content_x + round(button_width / 2)}" y="{height - margin - 22}" text-anchor="middle" fill="{button_text}" font-family="{typeface}" font-size="22" font-weight="800">{safe_cta}</text>
</svg>"""

        # Portrait and square compositions use one full-width photograph and a compact
        # editorial copy panel. Keeping related elements together avoids dead space.
        photo_y = 0
        photo_height = round(height * (0.50 if height / width > 1.55 else 0.52))
        photo_x = 0
        photo_width = width
        photo_radius = 0
        panel_y = photo_height - round(height * 0.025)
        content_y = panel_y + round(height * 0.068)
        headline_y = content_y + 34
        headline_height = max(126, round(height * 0.115))
        body_y = headline_y + headline_height + 8
        body_height = max(76, round(height * 0.075))
        button_y = body_y + body_height + round(height * 0.022)
        photo = (
            f'<image href="{safe_image}" x="{photo_x}" y="{photo_y}" width="{photo_width}" '
            f'height="{photo_height}" preserveAspectRatio="{image_alignment} slice" '
            f'clip-path="url(#cleanPhoto{index})"/>'
            if safe_image
            else f'<rect x="{photo_x}" y="{photo_y}" width="{photo_width}" height="{photo_height}" rx="{photo_radius}" fill="{accent}" opacity="0.18"/>'
        )
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs><clipPath id="cleanPhoto{index}"><rect x="{photo_x}" y="{photo_y}" width="{photo_width}" height="{photo_height}" rx="{photo_radius}"/></clipPath></defs>
  <rect width="{width}" height="{height}" fill="{background}"/>
  {photo}
  <path d="M0 {panel_y + radius} Q0 {panel_y} {radius} {panel_y} H{width - radius} Q{width} {panel_y} {width} {panel_y + radius} V{height} H0 Z" fill="{background}"/>
  <rect x="{margin}" y="{content_y - 23}" width="42" height="5" rx="2.5" fill="{accent}"/>
  <text x="{margin}" y="{content_y + 8}" fill="{accent}" font-family="{typeface}" font-size="{label_size}" font-weight="800">{safe_eyebrow}</text>
  <foreignObject x="{margin}" y="{headline_y}" width="{width - 2 * margin}" height="{headline_height}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{headline_size}px;line-height:1.02;font-weight:800;letter-spacing:0;max-height:2.06em;overflow:hidden;overflow-wrap:anywhere;">{safe_headline}</div>
  </foreignObject>
  <foreignObject x="{margin}" y="{body_y}" width="{round((width - 2 * margin) * 0.86)}" height="{body_height}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{typeface};color:{text_color};font-size:{body_size}px;line-height:1.38;font-weight:450;opacity:.84;max-height:2.8em;overflow:hidden;">{safe_subheadline}</div>
  </foreignObject>
  <rect x="{margin}" y="{button_y}" width="{button_width}" height="{button_height}" rx="8" fill="{accent}"/>
  <text x="{margin + round(button_width / 2)}" y="{button_y + 40}" text-anchor="middle" fill="{button_text}" font-family="{typeface}" font-size="22" font-weight="800">{safe_cta}</text>
</svg>"""

    def _extract_website_colors(self, website_url: str) -> list[str]:
        if not website_url:
            return []
        parsed = urllib.parse.urlparse(
            website_url if "://" in website_url else f"https://{website_url}"
        )
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return []

        try:
            request = urllib.request.Request(
                urllib.parse.urlunparse(parsed),
                headers={"User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                if "text/html" not in response.headers.get("content-type", ""):
                    return []
                page_url = response.geturl()
                html_text = response.read(750_000).decode("utf-8", errors="ignore")
        except Exception:
            return []

        style_sources = [html_text]
        stylesheet_urls: list[str] = []
        for tag in re.findall(r"<link\b[^>]*>", html_text, re.IGNORECASE):
            if not re.search(r"rel\s*=\s*([\"'])?stylesheet", tag, re.IGNORECASE):
                continue
            href = re.search(r"href\s*=\s*([\"'])(.*?)\1", tag, re.IGNORECASE)
            if href:
                stylesheet_urls.append(urllib.parse.urljoin(page_url, html.unescape(href.group(2))))

        for stylesheet_url in stylesheet_urls[:4]:
            try:
                css_request = urllib.request.Request(
                    stylesheet_url,
                    headers={
                        "User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1",
                        "Referer": page_url,
                    },
                    method="GET",
                )
                with urllib.request.urlopen(css_request, timeout=7) as response:
                    if "css" in response.headers.get("content-type", ""):
                        style_sources.append(response.read(500_000).decode("utf-8", errors="ignore"))
            except Exception:
                continue

        return self._rank_website_colors("\n".join(style_sources))

    def _rank_website_colors(self, combined: str) -> list[str]:
        priority_values = re.findall(
            r"(?:theme-color[^>]*content|--(?:brand|primary|secondary|accent)[\w-]*\s*)[:=]\s*([\"']?)(#[0-9a-fA-F]{3,6})\1",
            combined,
            re.IGNORECASE,
        )
        ordered: list[str] = []
        for _, value in priority_values:
            normalized = self._normalize_color(value)
            if normalized and normalized not in ordered:
                ordered.append(normalized)

        counts: dict[str, int] = {}
        for value in re.findall(r"(?<![\w-])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![\w-])", combined):
            normalized = self._normalize_color(value)
            if normalized:
                counts[normalized] = counts.get(normalized, 0) + 1
        for red, green, blue in re.findall(
            r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})", combined, re.I
        ):
            channels = [min(255, int(red)), min(255, int(green)), min(255, int(blue))]
            normalized = "#" + "".join(f"{channel:02X}" for channel in channels)
            counts[normalized] = counts.get(normalized, 0) + 1

        def color_score(item: tuple[str, int]) -> tuple[float, float, float]:
            color, frequency = item
            luminance = self._color_luminance(color)
            saturation = self._color_saturation(color)
            chroma_weight = 0.3 + saturation * 2.2
            edge_penalty = 0.3 if luminance < 0.01 or luminance > 0.985 else 1.0
            return frequency * chroma_weight * edge_penalty, saturation, -abs(luminance - 0.42)

        ranked = [color for color, _ in sorted(counts.items(), key=color_score, reverse=True)]
        chromatic = [
            color
            for color in ranked
            if self._color_saturation(color) >= 0.16 and self._color_chroma(color) >= 0.16
        ]
        neutrals = [color for color in ranked if color not in chromatic]

        for color in chromatic:
            if color not in ordered:
                ordered.append(color)
            if len(ordered) >= 4:
                break

        useful_neutrals: list[str] = []
        dark_neutrals = [color for color in neutrals if self._color_luminance(color) <= 0.20]
        light_neutrals = [color for color in neutrals if self._color_luminance(color) >= 0.80]
        if dark_neutrals:
            useful_neutrals.append(dark_neutrals[0])
        if light_neutrals:
            useful_neutrals.append(light_neutrals[0])
        for color in useful_neutrals + neutrals:
            if color not in ordered:
                ordered.append(color)
            if len(ordered) >= 6:
                break
        return ordered[:6]

    def _extract_website_identity(self, website_url: str) -> dict[str, Any]:
        if not website_url:
            return {}
        parsed = urllib.parse.urlparse(
            website_url if "://" in website_url else f"https://{website_url}"
        )
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return {}
        try:
            request = urllib.request.Request(
                urllib.parse.urlunparse(parsed),
                headers={"User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                if "text/html" not in response.headers.get("content-type", ""):
                    return {}
                page_url = response.geturl()
                html_text = response.read(750_000).decode("utf-8", errors="ignore")
        except Exception:
            return {}

        metadata: dict[str, Any] = {}
        logo_candidates: list[tuple[int, str]] = []
        for tag in re.findall(r"<(?:meta|img|link)\b[^>]*>", html_text, re.IGNORECASE):
            attributes = {
                key.lower(): html.unescape(value).strip()
                for key, _, value in re.findall(
                    r"([:\w-]+)\s*=\s*([\"'])(.*?)\2",
                    tag,
                    flags=re.IGNORECASE | re.DOTALL,
                )
            }
            marker = (attributes.get("property") or attributes.get("name") or "").lower()
            if marker in {"og:site_name", "application-name"} and attributes.get("content"):
                metadata.setdefault("name", attributes["content"])
            if marker in {"description", "og:description", "twitter:description"} and attributes.get(
                "content"
            ):
                metadata.setdefault("description", attributes["content"])
            logo_marker = " ".join(
                attributes.get(key, "") for key in ("src", "alt", "class", "id", "rel")
            )
            logo_source = attributes.get("src") or attributes.get("href")
            if logo_source and re.search(r"(?:logo|brandmark|site-brand)", logo_marker, re.I):
                score = self._logo_candidate_score(attributes, logo_source)
                if score > 0:
                    logo_candidates.append((score, urllib.parse.urljoin(page_url, logo_source)))

        title_match = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
        if title_match and "name" not in metadata:
            title = re.sub(r"\s+", " ", html.unescape(title_match.group(1))).strip()
            metadata["name"] = re.split(r"\s*(?:\||:|–|—)\s*", title, maxsplit=1)[0]

        headings = []
        for heading in re.findall(r"<h[1-3]\b[^>]*>(.*?)</h[1-3]>", html_text, re.I | re.S):
            text = re.sub(r"<[^>]+>", " ", heading)
            text = re.sub(r"\s+", " ", html.unescape(text)).strip()
            if 3 <= len(text) <= 160 and text not in headings:
                headings.append(text)
            if len(headings) >= 8:
                break
        metadata["headings"] = " | ".join(headings)

        style_text = html_text
        stylesheet_urls = []
        for tag in re.findall(r"<link\b[^>]*>", html_text, re.I):
            if not re.search(r"rel\s*=\s*([\"'])?stylesheet", tag, re.I):
                continue
            href = re.search(r"href\s*=\s*([\"'])(.*?)\1", tag, re.I)
            if href:
                stylesheet_urls.append(urllib.parse.urljoin(page_url, html.unescape(href.group(2))))
        for stylesheet_url in stylesheet_urls[:4]:
            try:
                css_request = urllib.request.Request(
                    stylesheet_url,
                    headers={"User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1"},
                    method="GET",
                )
                with urllib.request.urlopen(css_request, timeout=7) as response:
                    if "css" in response.headers.get("content-type", ""):
                        style_text += "\n" + response.read(500_000).decode(
                            "utf-8", errors="ignore"
                        )
            except Exception:
                continue

        fonts: list[str] = []
        for declaration in re.findall(r"font-family\s*:\s*([^;}]+)", style_text, re.I):
            for candidate in declaration.split(","):
                font = candidate.strip().strip("\"'")
                if (
                    font
                    and font.lower() not in {"inherit", "initial", "sans-serif", "serif", "monospace"}
                    and not font.startswith(("var(", "system-ui"))
                    and "fallback" not in font.lower()
                    and font not in fonts
                ):
                    fonts.append(font)
                if len(fonts) >= 3:
                    break
            if len(fonts) >= 3:
                break
        metadata["fonts"] = fonts

        if logo_candidates:
            for _, logo_url in sorted(dict.fromkeys(logo_candidates), reverse=True):
                downloaded_logo = self._download_brand_logo(logo_url, page_url)
                if downloaded_logo:
                    logo_data_url, logo_tone = downloaded_logo
                    metadata["logo_url"] = logo_url
                    metadata["logo_data_url"] = logo_data_url
                    metadata["logo_tone"] = logo_tone
                    break
        return metadata

    def _logo_candidate_score(self, attributes: dict[str, str], logo_source: str) -> int:
        marker = " ".join(attributes.get(key, "") for key in ("alt", "class", "id", "rel"))
        lowered_source = logo_source.lower()
        score = 10
        if re.search(r"\b(?:brand|logo)\b", attributes.get("alt", ""), re.I):
            score += 30
        if attributes.get("as", "").lower() == "image":
            score += 14
        if attributes.get("src"):
            score += 12
        if re.search(r"(?:shortcut|apple-touch|\bicon\b|favicon)", marker, re.I):
            score -= 40
        if re.search(r"(?:icon|favicon|apple-touch)", lowered_source):
            score -= 25
        try:
            width = int(attributes.get("width", "0"))
            height = int(attributes.get("height", "0"))
            if width >= 160 and height and width / height >= 2:
                score += 24
            elif width and width <= 96 and height <= 96:
                score -= 20
        except ValueError:
            pass
        return score

    def _download_brand_logo(self, logo_url: str, page_url: str) -> tuple[str, str] | None:
        try:
            request = urllib.request.Request(
                logo_url,
                headers={
                    "User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1",
                    "Accept": "image/webp,image/jpeg,image/png,*/*;q=0.7",
                    "Referer": page_url,
                },
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=7) as response:
                content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                if content_type not in {
                    "image/jpeg",
                    "image/png",
                    "image/webp",
                    "image/svg+xml",
                }:
                    return None
                content = response.read(2_000_001)
        except Exception:
            return None
        if not 500 <= len(content) <= 2_000_000:
            return None
        logo_tone = "unknown"
        if content_type == "image/svg+xml":
            svg = content.decode("utf-8", errors="ignore")
            svg = re.sub(r"<script\b[^>]*>.*?</script>", "", svg, flags=re.I | re.S)
            svg = re.sub(r"\s+on\w+\s*=\s*([\"']).*?\1", "", svg, flags=re.I | re.S)
            svg = re.sub(r"javascript\s*:", "", svg, flags=re.I)
            content = svg.encode("utf-8")
            logo_tone = self._svg_logo_tone(svg)
        return (
            f"data:{content_type};base64,{base64.b64encode(content).decode('ascii')}",
            logo_tone,
        )

    def _svg_logo_tone(self, svg: str) -> str:
        visible_colors: list[str] = []
        declarations = re.findall(
            r"(?:fill|stroke)\s*(?:=|:)\s*([\"']?)(#[0-9a-fA-F]{3,8}|white|black)\1",
            svg,
            re.I,
        )
        for _, value in declarations:
            lowered = value.lower()
            if lowered == "white":
                visible_colors.append("#FFFFFF")
            elif lowered == "black":
                visible_colors.append("#000000")
            else:
                normalized = self._normalize_color(value[:7])
                if normalized:
                    visible_colors.append(normalized)
        if not visible_colors:
            return "unknown"
        average_luminance = sum(
            self._color_luminance(color) for color in visible_colors
        ) / len(visible_colors)
        return "light" if average_luminance >= 0.62 else "dark"

    def _generate_poster_specs(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
        count: int,
    ) -> list[dict[str, Any]]:
        if "customize only this selected campaign poster" in client_demand.lower():
            fallback = self._fallback_poster_specs(
                client_demand, brand_context, campaign_goal, call_to_action
            )[:1]
            return self._apply_explicit_poster_copy(fallback, client_demand)

        prompt = (
            f"Generate {count} different social media poster suggestions based on Business DNA. "
            "The client's campaign demand is mandatory and has priority over generic brand themes. "
            "Every concept must visibly name at least one important subject, offer, audience, event, "
            "product, or outcome from that demand. Do not replace a specific request with a general "
            "brand-awareness or education campaign. "
            "Return strict JSON array only. Each item must have: title, description, headline, "
            "subheadline, cta, eyebrow, background_color, accent_color, text_color, layout. "
            "Every item must use a different strategic angle in this order: audience outcome, "
            "real experience or process, and evidence or trust. Do not repeat headline nouns, "
            "sentence openings, claims, or descriptions between items. Headline must be 2-7 words "
            "and no more than 48 "
            "characters. Subheadline must be one sentence and no more than 110 characters. CTA "
            "must be 1-4 words. Select colors only from the supplied website/brand palette, maintain "
            "WCAG-readable contrast, and avoid introducing unrelated colors. Keep the visual "
            "direction minimal: one focal photo, one headline, one supporting sentence, one CTA, "
            "and the real brand logo. Never invent years, rankings, awards, customer counts, "
            "performance metrics, or factual claims unless they appear explicitly in the supplied "
            "brand context. Avoid slogans that repeat the business name without adding meaning. "
            "Ban vague filler such as 'future outcomes', 'a better result starts here', 'unlock your "
            "potential', and 'confidence you can build on'. Name the actual subject, offer, product, "
            "course, skill, or audience benefit in every headline. Treat the client demand and "
            "campaign goal as private instructions: never quote or echo the user's request wording "
            "verbatim in visible poster text. Rewrite it into concise, polished promotional copy.\n\n"
            f"Client demand: {client_demand}\n"
            f"Brand context: {brand_context}\n"
            f"Campaign goal: {campaign_goal}\n"
            f"Call to action: {call_to_action}\n"
        )

        try:
            response = self._request(
                {
                    "model": self._text_model,
                    "input": prompt,
                    "generation_config": {"temperature": 0.65},
                }
            )
            parsed = self._parse_json_array(self._extract_text(response))
            specs = [item for item in parsed if isinstance(item, dict)]
            if specs:
                selected = self._select_diverse_specs(
                    specs, client_demand, brand_context, campaign_goal, call_to_action, count
                )
                return self._sanitize_poster_specs(
                    self._apply_explicit_poster_copy(selected, client_demand),
                    client_demand,
                    campaign_goal,
                    call_to_action,
                    brand_context,
                )
        except GeminiRequestError:
            pass

        fallback = self._fallback_poster_specs(
            client_demand, brand_context, campaign_goal, call_to_action
        )[:count]
        return self._sanitize_poster_specs(
            self._apply_explicit_poster_copy(fallback, client_demand),
            client_demand,
            campaign_goal,
            call_to_action,
            brand_context,
        )

    def _apply_explicit_poster_copy(
        self, specs: list[dict[str, Any]], client_demand: str
    ) -> list[dict[str, Any]]:
        if "customize only this selected campaign poster" not in client_demand.lower():
            return specs
        patterns = {
            "headline": r'Use this exact headline if possible:\s*"([^"]+)"',
            "subheadline": r"Campaign message:\s*(.+?)(?:\r?\n|$)",
            "cta": r'CTA:\s*"([^"]+)"',
        }
        explicit = {
            key: match.group(1).strip().rstrip(".")
            for key, pattern in patterns.items()
            if (match := re.search(pattern, client_demand, re.I))
        }
        if not explicit or not specs:
            return specs
        updated = [dict(spec) for spec in specs]
        updated[0].update(explicit)
        return updated

    def _select_diverse_specs(
        self,
        specs: list[dict[str, Any]],
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
        count: int,
    ) -> list[dict[str, Any]]:
        selected: list[dict[str, Any]] = []
        seen_headlines: list[set[str]] = []
        brief_keywords = set(self._brief_keywords(campaign_goal))
        for spec in specs:
            tokens = {
                token
                for token in re.findall(r"[a-z0-9]+", str(spec.get("headline") or "").lower())
                if len(token) >= 3
            }
            if not tokens:
                continue
            spec_text = " ".join(
                str(spec.get(key) or "")
                for key in ("headline", "subheadline", "description", "eyebrow")
            ).lower()
            if brief_keywords and not brief_keywords.intersection(re.findall(r"[a-z0-9]+", spec_text)):
                continue
            is_duplicate = any(
                len(tokens & previous) / max(1, len(tokens | previous)) >= 0.6
                for previous in seen_headlines
            )
            if not is_duplicate:
                selected.append(spec)
                seen_headlines.append(tokens)
            if len(selected) >= count:
                return selected

        for fallback in self._fallback_poster_specs(
            client_demand, brand_context, campaign_goal, call_to_action
        ):
            tokens = set(re.findall(r"[a-z0-9]+", fallback["headline"].lower()))
            if any(tokens == previous for previous in seen_headlines):
                continue
            selected.append(fallback)
            seen_headlines.append(tokens)
            if len(selected) >= count:
                break
        return selected

    def _fallback_poster_specs(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
    ) -> list[dict[str, Any]]:
        # The campaign topic comes from what was actually requested. The brand's
        # own industry words must not decide it, or a retail sale for a college
        # would be written as an admissions campaign.
        context = f"{campaign_goal} {client_demand}".lower()
        brief_messages = self._fallback_supporting_messages(context, campaign_goal)
        brief_headlines = self._brief_headlines(campaign_goal)
        is_education = bool(
            re.search(
                r"\b(?:admission|admissions|college|university|course|student|degree|education|learn|career|batch|intake|semester|enrol|enroll)\b",
                context,
            )
        )
        if is_education:
            if re.search(r"\b(?:artificial intelligence|\bai\b)", context):
                outcome_headline = "Build AI Skills That Ship"
            elif "cyber" in context or "ethical hacking" in context:
                outcome_headline = "Train for Real Cyber Threats"
            elif "software" in context or "comput" in context:
                outcome_headline = "Turn Code Into Working Products"
            elif re.search(r"\b(?:admission|admissions|batch|intake)\b", context):
                outcome_headline = "Start Your Next Chapter"
            else:
                outcome_headline = brief_headlines[0]
            concepts = [
                (
                    "Career-ready learning",
                    "PRACTICAL LEARNING",
                    outcome_headline,
                    brief_messages[0],
                    "A direct concept focused on practical learning and useful skills.",
                ),
                (
                    "Learning experience",
                    "LEARN BY DOING",
                    brief_headlines[1],
                    brief_messages[1],
                    "A hands-on concept showing what the learning experience feels like.",
                ),
                (
                    "Portfolio and progression",
                    "SHOW WHAT YOU CAN DO",
                    brief_headlines[2],
                    brief_messages[2],
                    "A portfolio-led concept focused on visible work and professional progression.",
                ),
            ]
        else:
            concepts = [
                (
                    "Customer outcome",
                    "MADE FOR YOUR GOAL",
                    brief_headlines[0],
                    brief_messages[0],
                    "A benefit-led concept centered on the customer's desired outcome.",
                ),
                (
                    "Brand experience",
                    "SEE THE DIFFERENCE",
                    brief_headlines[1],
                    brief_messages[1],
                    "An experience-led concept that makes the brand feel tangible and human.",
                ),
                (
                    "Trust and proof",
                    "WHY IT WORKS",
                    brief_headlines[2],
                    brief_messages[2],
                    "A trust-led concept organized around evidence and confident action.",
                ),
            ]

        palette_fallbacks = (
            ("#172126", "#56CBB3", "#FFFFFF", "photo-bottom"),
            ("#F5F7F4", "#1B6A9C", "#111827", "photo-top"),
            ("#102A3A", "#F0C86A", "#FFFFFF", "split"),
        )
        return [
            {
                "title": title,
                "eyebrow": eyebrow,
                "description": description,
                "headline": headline,
                "subheadline": subheadline,
                "cta": call_to_action,
                "background_color": colors[0],
                "accent_color": colors[1],
                "text_color": colors[2],
                "layout": colors[3],
            }
            for (title, eyebrow, headline, subheadline, description), colors in zip(
                concepts, palette_fallbacks, strict=True
            )
        ]

    def _fallback_supporting_message(self, context: str, campaign_goal: str) -> str:
        return self._fallback_supporting_messages(context, campaign_goal)[0]

    def _fallback_supporting_messages(self, context: str, campaign_goal: str) -> list[str]:
        """Three distinct supporting sentences written around the brief's subject.

        Used when the model is unavailable. Each concept needs its own sentence,
        so a single shared line would make the three posters look identical.
        """
        subject = self._brief_subject(campaign_goal) or self._brief_subject(context)
        if re.search(r"\b(?:admission|admissions|batch|intake|enrol|enroll)\b", context):
            topic = subject or "our next intake"
            return [
                f"Applications are now open for {topic}. Secure your place before the intake closes.",
                f"Join {topic} and learn through hands-on projects guided by experienced teaching staff.",
                f"Start {topic} with the practical skills and support employers look for.",
            ]
        if re.search(r"\b(?:course|college|university|student|degree|education|learn|career)\b", context):
            topic = subject or "a focused learning experience"
            return [
                f"Build real, practical skills through {topic} designed around your next step.",
                f"Learn by doing: {topic} pairs guided teaching with projects you can show employers.",
                f"Turn study into a portfolio of finished work with {topic}.",
            ]
        topic = subject or "what we offer"
        return [
            f"Discover {topic} and a clear, practical path from interest to action.",
            f"See how {topic} works in practice, with support at every step.",
            f"Get started with {topic} and move forward with confidence.",
        ]

    def _brief_subject(self, brief: str) -> str:
        """Readable noun phrase describing the brief, without command wording."""
        keywords = self._brief_keywords(brief)
        if not keywords:
            return ""
        filler = {"open", "new", "now", "please", "need", "want", "also", "get"}
        meaningful = [word for word in keywords if word not in filler]
        if not meaningful:
            meaningful = keywords
        return " ".join(meaningful[:4])

    def _sanitize_poster_specs(
        self,
        specs: list[dict[str, Any]],
        client_demand: str,
        campaign_goal: str,
        call_to_action: str,
        brand_context: str,
    ) -> list[dict[str, Any]]:
        """Keep internal request wording out of visible poster copy."""
        # Customization is the one flow where the user deliberately supplies
        # exact visible copy (headline/message/CTA). Preserve that copy.
        if "customize only this selected campaign poster" in client_demand.lower():
            return specs

        fallbacks = self._fallback_poster_specs(
            client_demand, brand_context, campaign_goal, call_to_action
        )
        request_text = self._normalized_copy(campaign_goal)
        demand_text = self._normalized_copy(client_demand)
        updated: list[dict[str, Any]] = []
        for index, spec in enumerate(specs):
            clean = dict(spec)
            fallback = fallbacks[index % len(fallbacks)]
            for field in ("headline", "subheadline", "description"):
                value = str(clean.get(field) or "")
                normalized = self._normalized_copy(value)
                leaks_request = bool(request_text) and (
                    normalized == request_text
                    or (len(request_text) > 24 and request_text in normalized)
                )
                leaks_demand = bool(demand_text) and (
                    normalized == demand_text
                    or (len(demand_text) > 24 and demand_text in normalized)
                )
                looks_like_request = self._looks_like_internal_request(normalized)
                if leaks_request or leaks_demand or looks_like_request:
                    clean[field] = fallback.get(field) or self._fallback_supporting_message(
                        brand_context.lower(), campaign_goal
                    )
            updated.append(clean)
        return updated

    @staticmethod
    def _normalized_copy(value: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.lower())).strip()

    @staticmethod
    def _looks_like_internal_request(normalized: str) -> bool:
        """Detect command-like text that must never become visible poster copy."""
        if not normalized:
            return False
        if "you have to make a poster" in normalized:
            return True
        return bool(re.match(
            r"^(?:please\s+)?(?:create|make|generate|design|write|prepare)\b.*\b(?:poster|campaign|batch|admission|advertisement)\b",
            normalized,
        ))

    def _brief_keywords(self, brief: str) -> list[str]:
        stop_words = {
            "about", "and", "campaign", "create", "for", "from", "make", "marketing",
            "poster", "social", "that", "the", "this", "to", "want", "with", "your",
            "our", "ours", "we", "us", "my", "mine", "their", "its", "generate",
            "design", "build", "please", "need", "some", "any", "advert", "advertisement",
            "flyer", "banner", "promo", "image", "picture", "post",
        }
        return [
            word
            for word in re.findall(r"[a-z0-9]+", brief.lower())
            if len(word) >= 3 and word not in stop_words
        ][:12]

    def _brief_headlines(self, brief: str) -> list[str]:
        subject = self._brief_subject(brief)
        if not subject:
            return ["Your Campaign, Clearly Told", "See The Offer Clearly", "Take The Next Step"]
        display = " ".join(
            word.upper() if len(word) <= 3 else word.title() for word in subject.split()
        )
        return [
            self._poster_copy(f"Your Place In {display}", "Campaign Focus", 46),
            self._poster_copy(f"Start With {display}", "Campaign Focus", 46),
            self._poster_copy(f"Build Your Future In {display}", "Campaign Focus", 46),
        ]

    def _generate_svg_social_poster_from_spec(
        self,
        spec: dict[str, Any],
        call_to_action: str,
        image_url: str,
        index: int,
        brand_colors: list[str] | None = None,
        canvas_width: int = 1080,
        canvas_height: int = 1350,
        font_family: str = "Arial",
        logo_url: str = "",
        logo_tone: str = "unknown",
    ) -> str:
        title = self._poster_text(spec.get("title"), f"Poster {index + 1}")
        eyebrow = self._poster_copy(spec.get("eyebrow"), title, 28).upper()
        headline = self._poster_copy(spec.get("headline"), title, 46)
        subheadline = self._poster_copy(
            spec.get("subheadline"),
            spec.get("description") or "A social media campaign generated from Business DNA.",
            130,
        )
        cta = self._poster_copy(spec.get("cta"), call_to_action or "Learn more", 28)
        palette = self._harmonize_poster_palette(brand_colors or [], spec, index)
        background, accent, text_color = palette
        safe_image = html.escape(image_url, quote=True)
        image_alignment = ("xMinYMid", "xMidYMid", "xMaxYMid")[index % 3]
        return self._render_poster_layout(
            index=index,
            width=canvas_width,
            height=canvas_height,
            headline=headline,
            subheadline=subheadline,
            cta=cta,
            background=background,
            accent=accent,
            text_color=text_color,
            image_url=safe_image,
            image_alignment=image_alignment,
            font_family=font_family,
            logo_url=logo_url,
            logo_tone=logo_tone,
            eyebrow=eyebrow,
        )

    def _extract_website_images(
        self, website_url: str, campaign_context: str = ""
    ) -> list[str]:
        if not website_url:
            return []

        parsed = urllib.parse.urlparse(website_url if "://" in website_url else f"https://{website_url}")
        if not parsed.netloc:
            return []

        try:
            request = urllib.request.Request(
                urllib.parse.urlunparse(parsed),
                headers={"User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                content_type = response.headers.get("content-type", "")
                if "text/html" not in content_type:
                    return []
                page_url = response.geturl()
                html_text = response.read(750_000).decode("utf-8", errors="ignore")
        except Exception:
            return []

        candidate_scores = {
            candidate: 3 for candidate in self._collect_image_candidates(html_text, page_url)
        }
        page_queue = self._collect_sitemap_links(page_url, campaign_context)
        page_queue.extend(
            link
            for link in self._collect_internal_page_links(html_text, page_url)
            if link not in page_queue
        )
        gallery_page = next((link for link in page_queue if "gallery" in link.lower()), "")
        if gallery_page:
            for candidate in self._discover_public_gallery_images(gallery_page):
                candidate_scores[candidate] = 30
        visited_pages = {page_url.rstrip("/")}
        crawled_pages = 0
        while page_queue and crawled_pages < 8:
            internal_url = page_queue.pop(0)
            normalized_url = internal_url.rstrip("/")
            if normalized_url in visited_pages:
                continue
            visited_pages.add(normalized_url)
            try:
                internal_request = urllib.request.Request(
                    internal_url,
                    headers={"User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1"},
                    method="GET",
                )
                with urllib.request.urlopen(internal_request, timeout=7) as response:
                    if "text/html" not in response.headers.get("content-type", ""):
                        continue
                    internal_html = response.read(600_000).decode("utf-8", errors="ignore")
                    page_score = self._campaign_page_score(internal_url, campaign_context)
                    for candidate in self._collect_image_candidates(
                        internal_html, response.geturl()
                    ):
                        candidate_scores[candidate] = max(
                            candidate_scores.get(candidate, 0), page_score
                        )
                    page_queue.extend(
                        link
                        for link in self._collect_internal_page_links(
                            internal_html, response.geturl()
                        )
                        if link.rstrip("/") not in visited_pages
                    )
                    crawled_pages += 1
            except Exception:
                continue

        downloaded: list[tuple[int, int, str]] = []
        ranked_candidates = sorted(
            candidate_scores.items(), key=lambda item: item[1], reverse=True
        )
        for candidate, relevance_score in ranked_candidates[:48]:
            image = self._download_website_image(candidate, page_url)
            if image is not None:
                quality_score, data_uri = image
                downloaded.append((relevance_score, quality_score, data_uri))
            if len(downloaded) >= 12:
                break

        downloaded.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [data_uri for _, _, data_uri in downloaded[:6]]

    def _discover_public_gallery_images(self, gallery_page_url: str) -> list[str]:
        try:
            request = urllib.request.Request(
                gallery_page_url,
                headers={"User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=8) as response:
                page_url = response.geturl()
                html_text = response.read(750_000).decode("utf-8", errors="ignore")
        except Exception:
            return []

        script_urls = []
        for source in re.findall(
            r"<script\b[^>]*src\s*=\s*([\"'])(.*?)\1", html_text, re.I | re.S
        ):
            script_url = urllib.parse.urljoin(page_url, html.unescape(source[1]))
            if "gallery" in script_url.lower():
                script_urls.append(script_url)

        api_bases: list[str] = []
        media_bases: list[str] = []
        gallery_api_detected = False
        for script_url in script_urls[:3]:
            try:
                script_request = urllib.request.Request(
                    script_url,
                    headers={"User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1"},
                    method="GET",
                )
                with urllib.request.urlopen(script_request, timeout=8) as response:
                    script = response.read(500_000).decode("utf-8", errors="ignore")
            except Exception:
                continue
            gallery_api_detected = gallery_api_detected or bool(
                re.search(r"[\"']/gallery(?:\?|/featured|[\"'])", script)
            )
            for value in re.findall(r"https://[^\"']+", script):
                clean_value = value.rstrip("/\\")
                if clean_value.endswith("/api") and clean_value not in api_bases:
                    api_bases.append(clean_value)
                elif re.fullmatch(r"https://[\w.-]+", clean_value) and clean_value not in media_bases:
                    media_bases.append(clean_value)

        if not gallery_api_detected:
            return []

        discovered: list[str] = []
        for api_base in api_bases[:2]:
            try:
                api_request = urllib.request.Request(
                    f"{api_base}/gallery?limit=8",
                    headers={
                        "User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1",
                        "Accept": "application/json",
                    },
                    method="GET",
                )
                with urllib.request.urlopen(api_request, timeout=8) as response:
                    if "json" not in response.headers.get("content-type", ""):
                        continue
                    payload = json.loads(response.read(1_500_000).decode("utf-8"))
            except Exception:
                continue
            default_media_base = api_base.removesuffix("/api")
            media_base = media_bases[0] if media_bases else default_media_base
            for value in self._walk_gallery_image_values(payload):
                absolute = value if value.startswith("http") else urllib.parse.urljoin(
                    f"{media_base}/", value.lstrip("/")
                )
                if absolute not in discovered:
                    discovered.append(absolute)
                if len(discovered) >= 24:
                    return discovered
        return discovered

    def _walk_gallery_image_values(self, value: Any):
        if isinstance(value, dict):
            for key, item in value.items():
                if (
                    key in {"url", "mainImage", "image", "imageUrl"}
                    and isinstance(item, str)
                    and re.search(r"\.(?:jpe?g|png|webp)(?:\?|$)", item, re.I)
                ):
                    yield item
                else:
                    yield from self._walk_gallery_image_values(item)
        elif isinstance(value, list):
            for item in value:
                yield from self._walk_gallery_image_values(item)

    def _collect_sitemap_links(self, page_url: str, campaign_context: str) -> list[str]:
        parsed_page = urllib.parse.urlparse(page_url)
        sitemap_url = urllib.parse.urlunparse(
            parsed_page._replace(path="/sitemap.xml", query="", fragment="")
        )
        try:
            request = urllib.request.Request(
                sitemap_url,
                headers={"User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=8) as response:
                xml = response.read(1_000_000).decode("utf-8", errors="ignore")
        except Exception:
            return []

        links: list[str] = []
        excluded = re.compile(
            r"(?:contact|apply|notice|download|privacy|terms|login|portal|faq)", re.I
        )
        for value in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml, re.I | re.S):
            link = html.unescape(value).strip()
            parsed_link = urllib.parse.urlparse(link)
            if (
                parsed_link.scheme in {"http", "https"}
                and parsed_link.netloc == parsed_page.netloc
                and parsed_link.path not in {"", "/"}
                and not excluded.search(parsed_link.path)
            ):
                links.append(link)
        return sorted(
            dict.fromkeys(links),
            key=lambda link: self._campaign_page_score(link, campaign_context),
            reverse=True,
        )[:12]

    def _campaign_page_score(self, page_url: str, campaign_context: str) -> int:
        lowered_url = urllib.parse.unquote(page_url).lower()
        lowered_context = campaign_context.lower()
        if "/clubs/" in lowered_url and not re.search(r"\b(?:club|event|sports)\b", lowered_context):
            return -20
        score = 1
        category_weights = {
            "gallery": 12,
            "course": 9,
            "program": 9,
            "student": 7,
            "campus": 7,
            "club": 2,
            "blog": 5,
            "news": 4,
            "about": 3,
        }
        score += sum(weight for marker, weight in category_weights.items() if marker in lowered_url)
        context_tokens = {
            token
            for token in re.findall(r"[a-z0-9]+", lowered_context)
            if len(token) >= 3 or token in {"ai", "it"}
        }
        url_tokens = set(re.findall(r"[a-z0-9]+", lowered_url))
        score += min(18, len(context_tokens & url_tokens) * 6)
        return score

    def _collect_image_candidates(self, html_text: str, page_url: str) -> list[str]:
        preferred: list[str] = []
        regular: list[str] = []

        for tag in re.findall(r"<(?:meta|img|source)\b[^>]*>", html_text, re.IGNORECASE):
            attributes = {
                key.lower(): value.strip()
                for key, _, value in re.findall(
                    r"([:\w-]+)\s*=\s*([\"'])(.*?)\2",
                    tag,
                    flags=re.IGNORECASE | re.DOTALL,
                )
            }
            meta_name = (attributes.get("property") or attributes.get("name") or "").lower()
            if meta_name in {"og:image", "og:image:url", "twitter:image", "twitter:image:src"}:
                if attributes.get("content"):
                    preferred.append(attributes["content"])
                continue

            for key in ("data-src", "data-lazy-src", "data-original", "src"):
                if attributes.get(key):
                    regular.append(attributes[key])

            for key in ("data-srcset", "srcset"):
                if attributes.get(key):
                    srcset_urls = [part.strip().split()[0] for part in attributes[key].split(",")]
                    regular.extend(reversed([url for url in srcset_urls if url]))

        regular.extend(
            re.findall(
                r"(?:background-image\s*:\s*)?url\(\s*[\"']?([^\"')]+)",
                html_text,
                flags=re.IGNORECASE,
            )
        )

        results: list[str] = []
        seen_sources: set[str] = set()
        for candidate in [*preferred, *regular]:
            candidate = html.unescape(candidate).strip()
            if not candidate or candidate.startswith(("data:", "blob:", "#")):
                continue
            absolute = urllib.parse.urljoin(page_url, candidate)
            parsed_candidate = urllib.parse.urlparse(absolute)
            lowered = parsed_candidate.path.lower()
            if parsed_candidate.netloc.lower().endswith("facebook.com") and lowered == "/tr":
                continue
            if re.search(r"(?:logo|favicon|icon|placeholder|loader|spinner|pixel|avatar)", lowered):
                continue
            if lowered.endswith((".svg", ".gif")):
                continue
            query = urllib.parse.parse_qs(parsed_candidate.query)
            source_key = query.get("url", [absolute])[0] if lowered.endswith("/_next/image") else absolute
            source_key = urllib.parse.unquote(source_key)
            if re.search(
                r"(?:logo|favicon|icon|placeholder|loader|spinner|pixel|avatar)",
                urllib.parse.urlparse(source_key).path.lower(),
            ):
                continue
            if source_key not in seen_sources:
                results.append(absolute)
                seen_sources.add(source_key)
        return results

    def _collect_internal_page_links(self, html_text: str, page_url: str) -> list[str]:
        page = urllib.parse.urlparse(page_url)
        preferred: list[str] = []
        other: list[str] = []
        excluded = re.compile(r"(?:contact|apply|notice|login|portal|privacy|terms)", re.IGNORECASE)
        priority = re.compile(r"(?:gallery|course|about|student|campus|program)", re.IGNORECASE)

        for tag in re.findall(r"<a\b[^>]*>", html_text, re.IGNORECASE):
            match = re.search(r"href\s*=\s*([\"'])(.*?)\1", tag, re.IGNORECASE | re.DOTALL)
            if not match:
                continue
            absolute = urllib.parse.urljoin(page_url, html.unescape(match.group(2)).strip())
            parsed_link = urllib.parse.urlparse(absolute)
            if parsed_link.scheme not in {"http", "https"} or parsed_link.netloc != page.netloc:
                continue
            if parsed_link.path in {"", "/"} or excluded.search(parsed_link.path):
                continue
            clean_url = urllib.parse.urlunparse(parsed_link._replace(query="", fragment=""))
            target = preferred if priority.search(parsed_link.path) else other
            if clean_url not in preferred and clean_url not in other:
                target.append(clean_url)
        return [*preferred, *other]

    def _download_website_image(self, image_url: str, page_url: str) -> tuple[int, str] | None:
        request_urls = [image_url]
        parsed_image = urllib.parse.urlparse(image_url)
        if parsed_image.path.endswith("/_next/image"):
            original = urllib.parse.parse_qs(parsed_image.query).get("url", [""])[0]
            original_url = urllib.parse.urljoin(page_url, urllib.parse.unquote(original))
            if urllib.parse.urlparse(original_url).scheme in {"http", "https"}:
                request_urls.append(original_url)

        downloaded: tuple[str, bytes] | None = None
        for request_url in request_urls:
            try:
                request = urllib.request.Request(
                    request_url,
                    headers={
                        "User-Agent": "Mozilla/5.0 IntelligentMarketingAgent/0.1",
                        "Accept": "image/webp,image/jpeg,image/png,*/*;q=0.7",
                        "Referer": page_url,
                    },
                    method="GET",
                )
                with urllib.request.urlopen(request, timeout=8) as response:
                    content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                    if content_type not in {"image/jpeg", "image/png", "image/webp"}:
                        continue
                    downloaded = (content_type, response.read(15_000_001))
                    break
            except Exception:
                continue

        if downloaded is None:
            return None

        content_type, image_data = downloaded

        if len(image_data) < 15_000 or len(image_data) > 15_000_000:
            return None

        optimized = self._optimize_campaign_image(image_data, content_type)
        if optimized is not None:
            image_data, content_type = optimized
        elif len(image_data) > 1_500_000:
            return None

        dimensions = self._image_dimensions(image_data, content_type)
        if dimensions is not None:
            width, height = dimensions
            if width < 420 or height < 240 or width * height < 180_000:
                return None
            # Campaign focal images should be photography, not an existing poster or story.
            # Website social graphics are commonly square/portrait and already contain copy.
            if height > width * 1.08:
                return None
            aspect_ratio = width / height
            aspect_bonus = 3 if 1.25 <= aspect_ratio <= 2.2 else 1
            score = width * height * aspect_bonus
        else:
            score = len(image_data) * 4

        encoded = base64.b64encode(image_data).decode("ascii")
        return score, f"data:{content_type};base64,{encoded}"

    def _optimize_campaign_image(
        self, image_data: bytes, content_type: str
    ) -> tuple[bytes, str] | None:
        try:
            with Image.open(BytesIO(image_data)) as source:
                if source.width * source.height > 80_000_000:
                    return None
                image = ImageOps.exif_transpose(source)
                image.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
                if len(image_data) <= 1_500_000 and image.size == source.size:
                    return image_data, content_type
                output = BytesIO()
                if image.mode not in {"RGB", "L"}:
                    background = Image.new("RGB", image.size, "white")
                    if "A" in image.getbands():
                        background.paste(image, mask=image.getchannel("A"))
                    else:
                        background.paste(image.convert("RGB"))
                    image = background
                elif image.mode != "RGB":
                    image = image.convert("RGB")
                image.save(output, format="JPEG", quality=84, optimize=True, progressive=True)
                return output.getvalue(), "image/jpeg"
        except (OSError, ValueError):
            return None

    def _image_dimensions(self, image_data: bytes, content_type: str) -> tuple[int, int] | None:
        if content_type == "image/png" and image_data.startswith(b"\x89PNG\r\n\x1a\n"):
            return struct.unpack(">II", image_data[16:24])

        if content_type == "image/jpeg" and image_data.startswith(b"\xff\xd8"):
            offset = 2
            sof_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
            while offset + 9 < len(image_data):
                if image_data[offset] != 0xFF:
                    offset += 1
                    continue
                marker = image_data[offset + 1]
                if marker in sof_markers:
                    height = int.from_bytes(image_data[offset + 5 : offset + 7], "big")
                    width = int.from_bytes(image_data[offset + 7 : offset + 9], "big")
                    return width, height
                if marker in {0xD8, 0xD9}:
                    offset += 2
                    continue
                segment_length = int.from_bytes(image_data[offset + 2 : offset + 4], "big")
                if segment_length < 2:
                    break
                offset += 2 + segment_length

        if content_type == "image/webp" and image_data.startswith(b"RIFF") and image_data[8:12] == b"WEBP":
            if image_data[12:16] == b"VP8X" and len(image_data) >= 30:
                width = 1 + int.from_bytes(image_data[24:27], "little")
                height = 1 + int.from_bytes(image_data[27:30], "little")
                return width, height
        return None

    def _parse_json_array(self, text: str) -> list[Any]:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            cleaned = cleaned.removeprefix("json").strip()

        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start >= 0 and end >= start:
            cleaned = cleaned[start : end + 1]

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as error:
            raise GeminiRequestError("Gemini poster suggestions response was not valid JSON.") from error

        if not isinstance(parsed, list):
            raise GeminiRequestError("Gemini poster suggestions response was not a JSON array.")
        return parsed

    def _parse_json_object(self, text: str) -> dict[str, Any]:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            cleaned = cleaned.removeprefix("json").strip()

        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end >= start:
            cleaned = cleaned[start : end + 1]

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as error:
            raise GeminiRequestError("Gemini Brand DNA response was not valid JSON.") from error

        if not isinstance(parsed, dict):
            raise GeminiRequestError("Gemini Brand DNA response was not a JSON object.")
        return parsed

    def _clean_colors(self, colors: Any) -> list[str]:
        fallback = ["#10202b", "#0f8f82", "#7dd3c7", "#f4f7f4"]
        if not isinstance(colors, list):
            return fallback

        cleaned = [str(color) for color in colors if isinstance(color, str) and color.startswith("#")]
        return (cleaned + fallback)[:4]

    def _clean_string_list(self, values: Any, limit: int) -> list[str]:
        if not isinstance(values, list):
            return []
        cleaned = [str(value).strip() for value in values if str(value).strip()]
        return list(dict.fromkeys(cleaned))[:limit]

    def _fallback_brand_dna_data(
        self, website_url: str, identity: dict[str, Any]
    ) -> dict[str, Any]:
        description = str(identity.get("description") or "").strip()
        headings = str(identity.get("headings") or "").strip()
        evidence = " ".join((description, headings)).lower()
        if any(word in evidence for word in ("college", "university", "course", "education")):
            audience = "Prospective students, learners, and their families"
        elif any(word in evidence for word in ("shop", "store", "product", "delivery")):
            audience = "Customers researching the website's products and services"
        else:
            audience = "People interested in the website's products, services, and information"

        parsed = urllib.parse.urlparse(
            website_url if "://" in website_url else f"https://{website_url}"
        )
        domain_name = parsed.netloc.removeprefix("www.").split(".")[0].replace("-", " ")
        business_name = str(identity.get("name") or domain_name.title() or "Client Brand")
        fonts = identity.get("fonts") or []
        return {
            "business_name": business_name,
            "tone": "Professional, clear, and informative",
            "audience": audience,
            "source_summary": description or headings or f"Brand profile scraped from {website_url}.",
            "visual_style": (
                f"Website-led, structured, using {fonts[0]} typography"
                if fonts
                else "Website-led, structured, and professional"
            ),
            "brand_values": [],
        }

    def _validate_base64(self, value: str) -> None:
        try:
            base64.b64decode(value, validate=True)
        except Exception as error:
            raise GeminiRequestError("Gemini returned invalid image data.") from error

    def _walk_values(self, obj: Any, key: str):
        if isinstance(obj, dict):
            for current_key, value in obj.items():
                if current_key == key:
                    yield value
                yield from self._walk_values(value, key)
        elif isinstance(obj, list):
            for item in obj:
                yield from self._walk_values(item, key)

    def _walk_objects(self, obj: Any):
        if isinstance(obj, dict):
            yield obj
            for value in obj.values():
                yield from self._walk_objects(value)
        elif isinstance(obj, list):
            for item in obj:
                yield from self._walk_objects(item)
