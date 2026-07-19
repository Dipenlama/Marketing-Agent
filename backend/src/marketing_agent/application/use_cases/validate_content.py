from marketing_agent.domain.entities import BrandProfile, ContentRequest, GeneratedContent, ValidationReport
from marketing_agent.domain.services.brand_rules import validate_brand_rules
from marketing_agent.domain.services.channel_constraints import validate_channel_constraints


class ValidateContentUseCase:
    def execute(
        self,
        request: ContentRequest,
        brand_profile: BrandProfile,
        content: GeneratedContent,
    ) -> ValidationReport:
        findings = [
            *validate_brand_rules(brand_profile, content),
            *validate_channel_constraints(request, content),
        ]

        if not content.citations:
            from marketing_agent.domain.entities import ValidationFinding

            findings.append(
                ValidationFinding(
                    rule="grounding.citations",
                    message="Draft has no supporting evidence citations.",
                    severity="error",
                )
            )

        passed = not any(finding.severity == "error" for finding in findings)
        summary = "Passed validation." if passed else "Review required before publishing."
        return ValidationReport(passed=passed, findings=findings, summary=summary)

