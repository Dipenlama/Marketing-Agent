from marketing_agent.domain.entities import BrandProfile, GeneratedContent, ValidationFinding


def validate_brand_rules(
    brand_profile: BrandProfile, content: GeneratedContent
) -> list[ValidationFinding]:
    body_lower = content.body.lower()
    findings: list[ValidationFinding] = []

    for term in brand_profile.prohibited_terms:
        if term.lower() in body_lower:
            findings.append(
                ValidationFinding(
                    rule="brand.prohibited_terms",
                    message=f"Draft contains prohibited term: {term}.",
                    severity="error",
                )
            )

    for disclaimer in brand_profile.required_disclaimers:
        if disclaimer.lower() not in body_lower:
            findings.append(
                ValidationFinding(
                    rule="brand.required_disclaimers",
                    message=f"Required disclaimer is missing: {disclaimer}.",
                )
            )

    return findings

