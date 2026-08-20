import base64
import struct
from io import BytesIO

from PIL import Image

from marketing_agent.infrastructure.llm.gemini_gateway import GeminiGateway, GeminiRequestError


def test_collect_image_candidates_supports_meta_lazy_and_srcset() -> None:
    gateway = GeminiGateway(api_key="test")
    html = """
    <meta content="/images/social-cover.jpg" property="og:image">
    <img src="/images/placeholder.png" data-src="/images/campus.jpg">
    <source srcset="/images/students-small.webp 480w, /images/students-large.webp 1400w">
    <img src="/images/site-logo.png">
    """

    candidates = gateway._collect_image_candidates(html, "https://example.com/about/")

    assert candidates == [
        "https://example.com/images/social-cover.jpg",
        "https://example.com/images/campus.jpg",
        "https://example.com/images/students-large.webp",
        "https://example.com/images/students-small.webp",
    ]


def test_image_dimensions_reads_png_header() -> None:
    gateway = GeminiGateway(api_key="test")
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8 + struct.pack(">II", 1600, 900)

    assert gateway._image_dimensions(png, "image/png") == (1600, 900)


def test_collect_image_candidates_deduplicates_next_image_widths() -> None:
    gateway = GeminiGateway(api_key="test")
    html = """
    <img srcset="/_next/image?url=%2Fcampus.jpg&amp;w=640&amp;q=75 640w,
                  /_next/image?url=%2Fcampus.jpg&amp;w=1920&amp;q=75 1920w">
    """

    candidates = gateway._collect_image_candidates(html, "https://example.com/")

    assert candidates == [
        "https://example.com/_next/image?url=%2Fcampus.jpg&w=1920&q=75"
    ]


def test_collect_image_candidates_rejects_logo_wrapped_by_next_image() -> None:
    gateway = GeminiGateway(api_key="test")
    html = '<img src="/_next/image?url=%2Flogo.png&amp;w=1200&amp;q=75">'

    assert gateway._collect_image_candidates(html, "https://example.com/") == []


def test_collect_internal_page_links_prioritizes_relevant_same_domain_pages() -> None:
    gateway = GeminiGateway(api_key="test")
    html = """
    <a href="/contact">Contact</a>
    <a href="https://outside.example/courses">Outside</a>
    <a href="/news">News</a>
    <a href="/courses">Courses</a>
    <a href="/about-us/about-college?source=home">About</a>
    """

    links = gateway._collect_internal_page_links(html, "https://example.com/")

    assert links == [
        "https://example.com/courses",
        "https://example.com/about-us/about-college",
        "https://example.com/news",
    ]


def test_poster_dimensions_follow_requested_aspect_ratio() -> None:
    gateway = GeminiGateway(api_key="test")

    assert gateway._poster_dimensions("Create a story, aspect ratio 9:16") == (1080, 1920)
    assert gateway._poster_dimensions("Create a hero with aspect ratio 16:9") == (1600, 900)
    assert gateway._poster_dimensions("Old prompt says aspect ratio 4:5", "16:9") == (1600, 900)
    assert gateway._poster_dimensions("No format supplied") == (1080, 1350)


def test_social_poster_uses_requested_canvas_and_readable_brand_palette() -> None:
    gateway = GeminiGateway(api_key="test")
    svg = gateway._generate_svg_social_poster_from_spec(
        spec={
            "title": "Admissions",
            "headline": "Shape your future in technology with an unnecessarily long extra phrase",
            "subheadline": "Study industry-focused computing programs and build practical skills.",
            "cta": "Apply now",
        },
        call_to_action="Apply now",
        image_url="data:image/png;base64,cG9zdGVy",
        index=0,
        brand_colors=["#101820", "#C7D82E", "#FFFFFF"],
        canvas_width=1080,
        canvas_height=1920,
    )

    assert 'width="1080" height="1920" viewBox="0 0 1080 1920"' in svg
    assert "#101820" in svg
    assert "#C7D82E" in svg
    assert "unnecessarily long extra phrase" not in svg


def test_poster_palette_prefers_brand_hue_over_black_support_color() -> None:
    gateway = GeminiGateway(api_key="test")

    background, _, text = gateway._harmonize_poster_palette(
        ["#1B6A9C", "#145580", "#0F4C75", "#000000", "#FFFFFF"],
        {},
        0,
    )

    assert background == "#0F4C75"
    assert text == "#FFFFFF"


def test_landscape_poster_uses_split_layout() -> None:
    gateway = GeminiGateway(api_key="test")
    svg = gateway._generate_svg_social_poster_from_spec(
        spec={"headline": "Learn. Build. Lead.", "subheadline": "Practical technology education."},
        call_to_action="Explore courses",
        image_url="data:image/jpeg;base64,cGhvdG8=",
        index=2,
        brand_colors=["#14201E", "#58C9B2", "#F4F1EB"],
        canvas_width=1600,
        canvas_height=900,
    )

    assert 'width="1600" height="900" viewBox="0 0 1600 900"' in svg
    assert "cleanPhoto2" in svg
    assert "linearGradient" not in svg


def test_format_conversion_preserves_selected_source_photo(monkeypatch) -> None:
    gateway = GeminiGateway(api_key="test")
    reference = "data:image/jpeg;base64,cGhvdG8="
    monkeypatch.setattr(
        gateway,
        "_extract_website_images",
        lambda *_: (_ for _ in ()).throw(AssertionError("website image changed")),
    )
    monkeypatch.setattr(gateway, "_extract_website_colors", lambda *_: [])
    monkeypatch.setattr(
        gateway,
        "_extract_website_identity",
        lambda *_: {"fonts": ["Arial"], "logo_url": "", "logo_tone": "unknown"},
    )
    monkeypatch.setattr(
        gateway,
        "_generate_ai_campaign_photo",
        lambda **_: (_ for _ in ()).throw(AssertionError("reference photo restyled")),
    )

    suggestion = gateway.generate_poster_suggestions(
        client_demand=(
            'Customize only this selected campaign poster.\n'
            'Use this exact headline if possible: "Keep This Headline".\n'
            "Campaign message: Keep this supporting message.\n"
            'CTA: "Learn more".'
        ),
        brand_context="Required colors: #1C507A, #356388",
        campaign_goal="Keep this supporting message",
        call_to_action="Learn more",
        aspect_ratio="16:9",
        reference_image_data_url=reference,
        count=1,
    )[0]

    assert suggestion.title == "Keep This Headline"
    assert suggestion.description == "Keep this supporting message"
    svg = base64.b64decode(suggestion.image_data_url.split(",", 1)[1]).decode()
    assert 'width="1600" height="900"' in svg
    assert reference in svg


def test_brand_dna_uses_scraped_fallback_when_gemini_quota_is_exhausted(monkeypatch) -> None:
    gateway = GeminiGateway(api_key="test")
    monkeypatch.setattr(gateway, "_extract_website_colors", lambda _: ["#123456", "#F5F5F5"])
    monkeypatch.setattr(
        gateway,
        "_extract_website_identity",
        lambda _: {
            "name": "Example College",
            "description": "Technology education and industry-focused courses.",
            "headings": "Build your future",
            "fonts": ["Example Sans"],
            "logo_url": "https://example.com/logo.svg",
        },
    )

    def quota_error(_):
        raise GeminiRequestError("quota exceeded")

    monkeypatch.setattr(gateway, "_request", quota_error)
    result = gateway.generate_brand_dna("https://example.com")

    assert result.business_name == "Example College"
    assert result.audience == "Prospective students, learners, and their families"
    assert result.colors[:2] == ["#123456", "#F5F5F5"]
    assert result.fonts == ["Example Sans"]


def test_campaign_page_scoring_prioritizes_relevant_gallery_and_course_pages() -> None:
    gateway = GeminiGateway(api_key="test")

    gallery_score = gateway._campaign_page_score(
        "https://example.com/student-center/gallery/robot-showcase",
        "Create an artificial intelligence and robotics admissions campaign",
    )
    generic_score = gateway._campaign_page_score(
        "https://example.com/about-us/chairman-message",
        "Create an artificial intelligence and robotics admissions campaign",
    )
    unrelated_club_score = gateway._campaign_page_score(
        "https://example.com/student-center/clubs/events-and-sports",
        "Create an artificial intelligence and robotics admissions campaign",
    )

    assert gallery_score > generic_score
    assert unrelated_club_score < generic_score


def test_walk_gallery_image_values_extracts_only_supported_media_fields() -> None:
    gateway = GeminiGateway(api_key="test")
    payload = {
        "data": [
            {
                "mainImage": "/uploads/gallery/main.jpg",
                "images": [
                    {"url": "/uploads/gallery/campus.webp"},
                    {"url": "/uploads/gallery/video.mp4"},
                ],
                "website": "https://example.com/page.jpg",
            }
        ]
    }

    assert list(gateway._walk_gallery_image_values(payload)) == [
        "/uploads/gallery/main.jpg",
        "/uploads/gallery/campus.webp",
    ]


def test_optimize_campaign_image_resizes_large_website_photo() -> None:
    gateway = GeminiGateway(api_key="test")
    source = BytesIO()
    Image.new("RGB", (2400, 1600), "#24594f").save(source, format="PNG")

    optimized = gateway._optimize_campaign_image(source.getvalue(), "image/png")

    assert optimized is not None
    image_data, content_type = optimized
    assert content_type == "image/jpeg"
    with Image.open(BytesIO(image_data)) as image:
        assert image.size == (1800, 1200)


def test_rank_website_colors_prioritizes_brand_colors_over_utility_grays() -> None:
    gateway = GeminiGateway(api_key="test")
    css = """
    :root { --brand-primary: #1b6a9c; --brand-secondary: #145580; }
    .bg-primary { background: #1b6a9c; }
    .button { background: #1b6a9c; border-color: #145580; }
    .gray-100 { color: #e5e7eb; } .gray-200 { color: #e5e7eb; }
    .gray-300 { color: #d1d5db; } .gray-400 { color: #9ca3af; }
    .surface { background: #ffffff; color: #111827; }
    """

    colors = gateway._rank_website_colors(css)

    assert colors[:2] == ["#1B6A9C", "#145580"]
    assert "#E5E7EB" not in colors[:3]
    assert "#111827" in colors
    assert "#FFFFFF" in colors


def test_logo_candidate_scoring_prefers_wide_brand_logo_over_favicon() -> None:
    gateway = GeminiGateway(api_key="test")
    wide_logo = gateway._logo_candidate_score(
        {"src": "/brand.svg", "alt": "Example brand logo", "width": "280", "height": "48"},
        "/brand.svg",
    )
    favicon = gateway._logo_candidate_score(
        {"href": "/logo.png", "rel": "shortcut icon", "width": "32", "height": "32"},
        "/logo.png",
    )

    assert wide_logo > favicon
    assert favicon <= 0


def test_fallback_campaign_concepts_use_distinct_angles_and_copy() -> None:
    gateway = GeminiGateway(api_key="test")

    specs = gateway._fallback_poster_specs(
        "Create an AI admissions campaign",
        "Business: Example College",
        "Increase applications from future technology students",
        "Explore courses",
    )

    assert [spec["eyebrow"] for spec in specs] == [
        "PRACTICAL LEARNING",
        "LEARN BY DOING",
        "SHOW WHAT YOU CAN DO",
    ]
    assert len({spec["headline"] for spec in specs}) == 3
    assert specs[0]["headline"] == "Build AI Skills That Ship"


def test_fallback_campaign_concepts_follow_specific_client_brief() -> None:
    gateway = GeminiGateway(api_key="test")
    brief = "Promote a weekend Python bootcamp for working professionals"

    specs = gateway._fallback_poster_specs(
        brief,
        "Business: Example Training",
        brief,
        "Book a seat",
    )

    combined_headlines = " ".join(str(spec["headline"]) for spec in specs).lower()
    assert "python" in combined_headlines
    assert "weekend" in combined_headlines
    assert all("working professionals" in str(spec["subheadline"]).lower() for spec in specs)


def test_downloaded_campaign_photo_rejects_portrait_social_graphic(monkeypatch) -> None:
    gateway = GeminiGateway(api_key="test")
    source = BytesIO()
    Image.new("RGB", (1080, 1350), "#123456").save(source, format="JPEG")

    class Response:
        headers = {"content-type": "image/jpeg"}

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, _):
            return source.getvalue()

    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: Response())

    assert gateway._download_website_image(
        "https://example.com/social-poster.jpg", "https://example.com"
    ) is None


def test_light_logo_gets_contrasting_backplate() -> None:
    gateway = GeminiGateway(api_key="test")
    svg = gateway._generate_svg_social_poster_from_spec(
        spec={"headline": "Build Your Future", "eyebrow": "Admissions"},
        call_to_action="Apply now",
        image_url="data:image/jpeg;base64,cGhvdG8=",
        index=0,
        brand_colors=["#F5F7F4", "#1B6A9C", "#111827"],
        logo_url="data:image/svg+xml;base64,bG9nbw==",
        logo_tone="light",
    )

    assert 'fill="#101820" opacity="0.88"' in svg
    assert "ADMISSIONS" in svg


def test_fallback_poster_copy_does_not_print_request_text() -> None:
    gateway = GeminiGateway(api_key="test")
    request = "create a poster for new admission of batch 43"
    specs = gateway._fallback_poster_specs(
        request,
        "Business: Example College; education and practical learning",
        request,
        "Learn more",
    )

    visible_copy = " ".join(
        str(spec.get(field) or "")
        for spec in specs
        for field in ("headline", "subheadline", "description")
    ).lower()
    assert request not in visible_copy
    assert "explore practical learning opportunities" in visible_copy


def test_square_quota_fallback_uses_subject_copy() -> None:
    gateway = GeminiGateway(api_key="test")
    request = "create a poster for new admission of batch 43"
    svg = gateway._generate_svg_social_poster(
        client_demand=request,
        brand_context="Business: Example College; education and practical learning",
        campaign_goal=request,
        call_to_action="Learn more",
    ).lower()

    assert request not in svg
    assert "start your next chapter" in svg
    assert "explore practical learning opportunities" in svg


def test_model_request_text_is_removed_from_all_visible_suggestion_copy() -> None:
    gateway = GeminiGateway(api_key="test")
    request = "you have to make a poster for new admission of batch 65"
    specs = [
        {
            "title": "Build AI Skills That Ship",
            "headline": "Build AI Skills That Ship",
            "subheadline": request,
            "description": request,
        },
        {
            "title": "Explore Your New Admission",
            "headline": "Explore Your New Admission",
            "subheadline": request,
            "description": request,
        },
        {
            "title": "Have New Admission Batch In Focus",
            "headline": "Have New Admission Batch In Focus",
            "subheadline": request,
            "description": request,
        },
    ]

    sanitized = gateway._sanitize_poster_specs(
        specs,
        client_demand="Campaign focal content: " + request,
        campaign_goal=request,
        call_to_action="Learn more",
        brand_context="Business: Example College; practical education",
    )

    visible_copy = " ".join(
        str(spec.get(field) or "")
        for spec in sanitized
        for field in ("headline", "subheadline", "description")
    ).lower()
    assert request not in visible_copy
    assert visible_copy.count("explore practical learning opportunities") >= 3


def test_campaign_request_sentence_is_not_rendered_as_poster_copy() -> None:
    gateway = GeminiGateway(api_key="test")
    request = "create campaign for new admission for new batch 46"
    specs = gateway._sanitize_poster_specs(
        [{
            "headline": "New Admission New Batch",
            "subheadline": request,
            "description": request,
        }],
        client_demand="Campaign focal content: " + request,
        campaign_goal=request,
        call_to_action="Learn more",
        brand_context="Business: Example College; practical learning",
    )

    assert specs[0]["subheadline"] == (
        "Explore practical learning opportunities and take the next step toward your goals."
    )
    assert specs[0]["description"] != request
    assert request not in str(specs[0]).lower()


def test_customization_bakes_exact_user_copy_into_first_spec() -> None:
    gateway = GeminiGateway(api_key="test")
    specs = gateway._fallback_poster_specs(
        "AI admissions", "Business: Example College", "Admissions", "Learn more"
    )

    updated = gateway._apply_explicit_poster_copy(
        specs,
        'Customize only this selected campaign poster.\n'
        'Use this exact headline if possible: "Build Practical AI Skills".\n'
        'Campaign message: Create working AI projects with guided studio practice.\n'
        'CTA: "Explore AI".\n',
    )

    assert updated[0]["headline"] == "Build Practical AI Skills"
    assert updated[0]["subheadline"] == "Create working AI projects with guided studio practice"
    assert updated[0]["cta"] == "Explore AI"


def test_image_request_includes_reference_photo_and_output_configuration() -> None:
    gateway = GeminiGateway(api_key="test")
    body = gateway._to_generate_content_body(
        {
            "input": [
                {"type": "text", "text": "Create campaign photography"},
                {"type": "image", "mime_type": "image/jpeg", "data": "cGhvdG8="},
            ],
            "generation_config": {
                "response_modalities": ["IMAGE"],
                "response_format": {
                    "image": {"aspect_ratio": "3:2", "image_size": "1K"}
                },
            },
        }
    )

    assert body["contents"][0]["parts"][1] == {
        "inline_data": {"mime_type": "image/jpeg", "data": "cGhvdG8="}
    }
    assert body["generationConfig"] == {
        "responseModalities": ["IMAGE"],
        "responseFormat": {"image": {"aspectRatio": "3:2", "imageSize": "1K"}},
    }


def test_image_extraction_prefers_final_non_thinking_image() -> None:
    gateway = GeminiGateway(api_key="test")
    response = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "thought": True,
                            "inlineData": {"mimeType": "image/png", "data": "ZHJhZnQ="},
                        },
                        {
                            "inlineData": {"mimeType": "image/png", "data": "ZmluYWw="}
                        },
                    ]
                }
            }
        ]
    }

    assert gateway._extract_image(response) == ("ZmluYWw=", "image/png")


def test_svg_logo_tone_uses_visible_named_colors() -> None:
    gateway = GeminiGateway(api_key="test")
    svg = '<svg><path fill="white"/><path fill="white"/><path fill="#929397"/></svg>'

    assert gateway._svg_logo_tone(svg) == "light"
