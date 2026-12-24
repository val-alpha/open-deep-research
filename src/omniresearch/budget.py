"""Budget tracking with hard limits."""

from dataclasses import dataclass


class BudgetExceeded(RuntimeError):
    """Raised when a run exceeds its token or cost budget."""


@dataclass
class BudgetTracker:
    usd_max: float
    tokens_max: int
    spent_usd: float = 0.0
    spent_tokens: int = 0

    def __post_init__(self) -> None:
        if self.usd_max <= 0 or self.tokens_max <= 0:
            raise ValueError("budget limits must be positive")

    def record(self, cost_usd: float, tokens: int) -> None:
        if cost_usd < 0 or tokens < 0:
            raise ValueError("cost and tokens must not be negative")
        next_usd = self.spent_usd + cost_usd
        next_tokens = self.spent_tokens + tokens
        if next_usd > self.usd_max or next_tokens > self.tokens_max:
            raise BudgetExceeded(
                f"budget exceeded: usd={next_usd:.2f}/{self.usd_max:.2f}, "
                f"tokens={next_tokens}/{self.tokens_max}"
            )
        self.spent_usd = next_usd
        self.spent_tokens = next_tokens

    @property
    def remaining_usd(self) -> float:
        return max(0.0, self.usd_max - self.spent_usd)

    @property
    def remaining_tokens(self) -> int:
        return max(0, self.tokens_max - self.spent_tokens)

    def snapshot(self) -> dict[str, float | int]:
        return {
            "usd_max": self.usd_max,
            "tokens_max": self.tokens_max,
            "spent_usd": self.spent_usd,
            "spent_tokens": self.spent_tokens,
            "remaining_usd": self.remaining_usd,
            "remaining_tokens": self.remaining_tokens,
        }
