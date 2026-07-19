from marketing_agent.domain.entities import ContentRequest, GeneratedContent, ValidationFinding


def validate_channel_constraints(
    request: ContentRequest, content: GeneratedContent
) -> list[ValidationFinding]:
    findings: list[ValidationFinding] = []
    word_count = len(content.body.split())

    if word_count > request.max_words:
        findings.append(
            ValidationFinding(
                rule="channel.max_words",
                message=f"Content has {word_count} words, above the limit of {request.max_words}.",
            )
        )

    if request.call_to_action.lower() not in content.body.lower():
        findings.append(
            ValidationFinding(
                rule="channel.call_to_action",
                message="Requested call to action is missing from the draft.",
            )
        )

    return findings

