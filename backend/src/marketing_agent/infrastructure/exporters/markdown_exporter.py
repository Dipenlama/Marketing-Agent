from marketing_agent.application.use_cases.export_content import ExportContentUseCase
from marketing_agent.domain.entities import GeneratedContent


class MarkdownExporter:
    def __init__(self) -> None:
        self._exporter = ExportContentUseCase()

    def export(self, content: GeneratedContent) -> str:
        return self._exporter.to_markdown(content)

