from marketing_agent.domain.entities import ContentRequest, EvidenceChunk, GeneratedContent


class RuleBasedLlmGateway:
    def draft(self, request: ContentRequest, evidence: list[EvidenceChunk]) -> GeneratedContent:
        proof = evidence[0].text if evidence else "client-provided information"
        body = (
            f"For {request.audience_persona}, {request.campaign_goal}. "
            f"Based on {proof} "
            f"{request.call_to_action}"
        )
        return GeneratedContent(
            title=f"{request.channel.value.replace('_', ' ').title()} Draft",
            body=body,
            citations=evidence,
        )

    def revise(self, draft: GeneratedContent, instructions: list[str]) -> GeneratedContent:
        revision_note = " ".join(instructions)
        body = f"{draft.body}\n\nReviewer note addressed: {revision_note}"
        return GeneratedContent(title=draft.title, body=body, citations=draft.citations)

