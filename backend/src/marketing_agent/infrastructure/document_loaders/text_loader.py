from pathlib import Path

from marketing_agent.application.dtos import IngestDocumentCommand


class TextDocumentLoader:
    def load(self, path: Path, client_id: str, source_type: str) -> IngestDocumentCommand:
        return IngestDocumentCommand(
            client_id=client_id,
            title=path.stem,
            source_type=source_type,
            text=path.read_text(encoding="utf-8"),
            metadata={"filename": path.name},
        )

