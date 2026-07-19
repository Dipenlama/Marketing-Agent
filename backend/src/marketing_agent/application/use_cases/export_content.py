from marketing_agent.domain.entities import GeneratedContent


class ExportContentUseCase:
    def to_markdown(self, content: GeneratedContent) -> str:
        citations = "\n".join(f"- {chunk.citation}: {chunk.text}" for chunk in content.citations)
        validation = content.validation.summary if content.validation else "Not validated."
        return f"# {content.title}\n\n{content.body}\n\n## Citations\n{citations}\n\n## Validation\n{validation}\n"

