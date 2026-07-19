from dataclasses import dataclass, field


@dataclass(frozen=True)
class ValidationFinding:
    rule: str
    message: str
    severity: str = "warning"


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    findings: list[ValidationFinding] = field(default_factory=list)
    summary: str = ""

