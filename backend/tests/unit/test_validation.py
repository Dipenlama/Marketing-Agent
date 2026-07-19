from marketing_agent.application.use_cases.validate_content import ValidateContentUseCase
from marketing_agent.domain.entities import BrandProfile, ContentRequest, GeneratedContent, OutputChannel


def test_validation_flags_prohibited_terms() -> None:
    validator = ValidateContentUseCase()
    request = ContentRequest(
        client_id="demo",
        campaign_goal="Promote product",
        channel=OutputChannel.SOCIAL_CAPTION,
        audience_persona="students",
        call_to_action="Shop now",
    )
    brand = BrandProfile(client_id="demo", name="Demo", prohibited_terms=["free forever"])
    content = GeneratedContent(title="Draft", body="This is free forever. Shop now")

    report = validator.execute(request, brand, content)

    assert not report.passed
    assert any(finding.rule == "brand.prohibited_terms" for finding in report.findings)

