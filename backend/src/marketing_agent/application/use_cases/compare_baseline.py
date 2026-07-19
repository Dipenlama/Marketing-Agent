from dataclasses import dataclass


@dataclass(frozen=True)
class BaselineComparison:
    claim_support_score: float
    brand_fit_score: float
    channel_fit_score: float
    time_to_first_acceptable_draft_seconds: float


class CompareBaselineUseCase:
    def execute(self, agent_result: BaselineComparison, baseline_result: BaselineComparison) -> dict[str, float]:
        return {
            "claim_support_delta": agent_result.claim_support_score
            - baseline_result.claim_support_score,
            "brand_fit_delta": agent_result.brand_fit_score - baseline_result.brand_fit_score,
            "channel_fit_delta": agent_result.channel_fit_score - baseline_result.channel_fit_score,
            "time_saved_seconds": baseline_result.time_to_first_acceptable_draft_seconds
            - agent_result.time_to_first_acceptable_draft_seconds,
        }

