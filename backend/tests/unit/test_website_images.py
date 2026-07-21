import struct

from marketing_agent.infrastructure.llm.gemini_gateway import GeminiGateway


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
