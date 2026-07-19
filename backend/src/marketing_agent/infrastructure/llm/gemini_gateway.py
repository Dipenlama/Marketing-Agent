import base64
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from marketing_agent.domain.entities import ContentRequest, EvidenceChunk, GeneratedContent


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
class GeminiBrandDnaResult:
    business_name: str
    tone: str
    audience: str
    source_summary: str
    colors: list[str]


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

    def generate_brand_dna(self, website_url: str) -> GeminiBrandDnaResult:
        prompt = (
            "Create a plausible Brand DNA profile for a business website URL. "
            "You cannot browse the website, so infer carefully from the domain name and keep the profile generic "
            "unless the URL clearly suggests the business type. Return strict JSON with keys: "
            "business_name, tone, audience, source_summary, colors. colors must be 4 hex colors.\n\n"
            f"Website URL: {website_url}"
        )
        response = self._request(
            {
                "model": self._text_model,
                "input": prompt,
                "generation_config": {"temperature": 0.6},
            }
        )
        text = self._extract_text(response)
        data = self._parse_json_object(text)
        return GeminiBrandDnaResult(
            business_name=str(data.get("business_name") or "Client Brand"),
            tone=str(data.get("tone") or "Clear, helpful, confident"),
            audience=str(data.get("audience") or "Busy customers"),
            source_summary=str(
                data.get("source_summary")
                or "The client needs campaign assets aligned with its brand and approved source material."
            ),
            colors=self._clean_colors(data.get("colors")),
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
    ) -> GeminiPosterResult:
        suggestion = self.generate_poster_suggestions(
            client_demand=client_demand,
            brand_context=brand_context,
            campaign_goal=campaign_goal,
            call_to_action=call_to_action,
            website_url=website_url,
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
        count: int = 3,
    ) -> list[GeminiPosterSuggestion]:
        image_urls = self._extract_website_images(website_url)
        specs = self._generate_poster_specs(
            client_demand=client_demand,
            brand_context=brand_context,
            campaign_goal=campaign_goal,
            call_to_action=call_to_action,
            count=count,
        )

        suggestions: list[GeminiPosterSuggestion] = []
        for index, spec in enumerate(specs[:count]):
            prompt = self._build_image_prompt(
                client_demand=client_demand,
                brand_context=brand_context,
                campaign_goal=campaign_goal,
                call_to_action=call_to_action,
                title=str(spec.get("title") or f"Poster concept {index + 1}"),
            )
            image_url = image_urls[index % len(image_urls)] if image_urls else ""
            svg = self._generate_svg_social_poster_from_spec(
                spec=spec,
                call_to_action=call_to_action,
                image_url=image_url,
                index=index,
            )
            image_data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
            suggestions.append(
                GeminiPosterSuggestion(
                    title=str(spec.get("title") or f"Poster concept {index + 1}"),
                    description=str(
                        spec.get("description")
                        or "A brand-aligned social media poster generated from Business DNA."
                    ),
                    prompt=prompt,
                    image_data_url=f"data:image/svg+xml;base64,{image_data}",
                    mime_type="image/svg+xml",
                )
            )

        return suggestions

    def _build_image_prompt(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
        title: str,
    ) -> str:
        prompt = (
            "Create a square social media marketing poster for Instagram, Facebook, and LinkedIn. "
            "The poster should be clean, modern, brand-safe, and suitable for a small business campaign. "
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
        if not self._api_key:
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is not set. Add it to backend/.env and restart the backend."
            )

        model = payload.get("model")
        if not isinstance(model, str) or not model:
            raise GeminiRequestError("Gemini request did not include a model.")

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
            parts = [
                {"text": item["text"]}
                for item in input_value
                if isinstance(item, dict) and item.get("type") == "text" and item.get("text")
            ]
        else:
            parts = [{"text": str(input_value)}]

        body: dict[str, Any] = {"contents": [{"parts": parts}]}
        if isinstance(generation_config, dict) and generation_config:
            body["generationConfig"] = {
                self._to_camel_case(key): value for key, value in generation_config.items()
            }
        return body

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
            campaign_goal="Social media marketing campaign",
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
            "Use short readable copy. Colors must be hex values.\n\n"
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

        headline = self._poster_text(data.get("headline"), "Launch your next campaign")
        subheadline = self._poster_text(
            data.get("subheadline"),
            "AI-generated, brand-aligned marketing assets for social media.",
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

    def _poster_text(self, value: Any, fallback: str) -> str:
        text = str(value or fallback).strip()
        return text[:120]

    def _poster_color(self, value: Any, fallback: str) -> str:
        color = str(value or "").strip()
        if len(color) in {4, 7} and color.startswith("#"):
            return html.escape(color)
        return fallback

    def _generate_poster_specs(
        self,
        client_demand: str,
        brand_context: str,
        campaign_goal: str,
        call_to_action: str,
        count: int,
    ) -> list[dict[str, Any]]:
        prompt = (
            f"Generate {count} different social media poster suggestions based on Business DNA. "
            "Return strict JSON array only. Each item must have: title, description, headline, "
            "subheadline, cta, background_color, accent_color, text_color, layout. "
            "Keep headline short and poster-ready. Use different campaign angles.\n\n"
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
                    "generation_config": {"temperature": 0.85},
                }
            )
            parsed = self._parse_json_array(self._extract_text(response))
            specs = [item for item in parsed if isinstance(item, dict)]
            if specs:
                return specs[:count]
        except GeminiRequestError:
            pass

        return [
            {
                "title": "Built for impact",
                "description": "A bold awareness poster focused on the client demand and brand promise.",
                "headline": "Built for real impact",
                "subheadline": campaign_goal,
                "cta": call_to_action,
                "background_color": "#303437",
                "accent_color": "#7dd3c7",
                "text_color": "#fff8ea",
                "layout": "photo-bottom",
            },
            {
                "title": "Crafting excellence",
                "description": "A product or service quality concept with a strong central visual.",
                "headline": "Crafting excellence",
                "subheadline": client_demand,
                "cta": call_to_action,
                "background_color": "#1d2228",
                "accent_color": "#f0c86a",
                "text_color": "#ffffff",
                "layout": "photo-top",
            },
            {
                "title": "Future-ready message",
                "description": "A confident social post designed for conversion and brand recall.",
                "headline": "Ready for what is next",
                "subheadline": campaign_goal,
                "cta": call_to_action,
                "background_color": "#23465b",
                "accent_color": "#f4f7f4",
                "text_color": "#ffffff",
                "layout": "split",
            },
        ][:count]

    def _generate_svg_social_poster_from_spec(
        self,
        spec: dict[str, Any],
        call_to_action: str,
        image_url: str,
        index: int,
    ) -> str:
        title = self._poster_text(spec.get("title"), f"Poster {index + 1}")
        headline = self._poster_text(spec.get("headline"), title)
        subheadline = self._poster_text(
            spec.get("subheadline"),
            spec.get("description") or "A social media campaign generated from Business DNA.",
        )
        cta = self._poster_text(spec.get("cta"), call_to_action or "Learn more")
        background = self._poster_color(spec.get("background_color"), "#303437")
        accent = self._poster_color(spec.get("accent_color"), "#7dd3c7")
        text_color = self._poster_color(spec.get("text_color"), "#fff8ea")
        safe_image = html.escape(image_url, quote=True)
        image_block = (
            f"""
  <clipPath id="photoClip{index}"><rect x="265" y="118" width="550" height="430" rx="30"/></clipPath>
  <image href="{safe_image}" x="265" y="118" width="550" height="430" preserveAspectRatio="xMidYMid slice" clip-path="url(#photoClip{index})"/>
  <rect x="265" y="118" width="550" height="430" rx="30" fill="#000000" opacity="0.18"/>
"""
            if image_url
            else f"""
  <rect x="265" y="118" width="550" height="430" rx="30" fill="{accent}" opacity="0.16"/>
  <path d="M342 430 C438 262 541 580 710 284" fill="none" stroke="{accent}" stroke-width="28" stroke-linecap="round" opacity="0.46"/>
"""
        )

        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080" viewBox="0 0 1080 1080">
  <rect width="1080" height="1080" fill="{background}"/>
  <rect x="58" y="58" width="964" height="964" rx="44" fill="none" stroke="{accent}" stroke-width="4" opacity="0.72"/>
  {image_block}
  <text x="96" y="654" fill="{accent}" font-family="Arial, Helvetica, sans-serif" font-size="30" font-weight="800">SOCIAL POST SUGGESTION</text>
  <foreignObject x="96" y="696" width="840" height="156">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family: Arial, Helvetica, sans-serif; color: {text_color}; font-size: 64px; line-height: 1.02; font-weight: 800;">
      {html.escape(headline)}
    </div>
  </foreignObject>
  <foreignObject x="96" y="850" width="760" height="86">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family: Arial, Helvetica, sans-serif; color: {text_color}; opacity: 0.82; font-size: 30px; line-height: 1.25; font-weight: 500;">
      {html.escape(subheadline)}
    </div>
  </foreignObject>
  <rect x="96" y="956" width="330" height="68" rx="14" fill="{accent}"/>
  <text x="126" y="1000" fill="#06131a" font-family="Arial, Helvetica, sans-serif" font-size="28" font-weight="800">{html.escape(cta[:24])}</text>
</svg>"""

    def _extract_website_images(self, website_url: str) -> list[str]:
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
                html_text = response.read(400_000).decode("utf-8", errors="ignore")
        except Exception:
            return []

        candidates = []
        patterns = [
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<img[^>]+src=["\']([^"\']+)["\']',
        ]
        for pattern in patterns:
            candidates.extend(re.findall(pattern, html_text, flags=re.IGNORECASE))

        image_urls: list[str] = []
        for candidate in candidates:
            if candidate.startswith("data:"):
                continue
            absolute = urllib.parse.urljoin(urllib.parse.urlunparse(parsed), candidate)
            if absolute not in image_urls:
                image_urls.append(absolute)
            if len(image_urls) >= 6:
                break
        return image_urls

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
