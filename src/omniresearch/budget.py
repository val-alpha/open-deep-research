"""Budget tracking with hard limits and an append-only cost ledger."""

from datetime import datetime, timezone
from decimal import Decimal
import math
from typing import Any


class BudgetExceeded(RuntimeError):
    """Raised when a run exceeds its token or cost budget."""


def _decimal(value: float | int) -> Decimal:
    return Decimal(str(value))


def _decimal_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


class BudgetTracker:
    """Track spending through read-only properties and an internal ledger."""

    __slots__ = ("_usd_max", "_tokens_max", "_spent_usd", "_spent_tokens", "_entries")

    def __init__(
        self,
        usd_max: float,
        tokens_max: int,
        spent_usd: float = 0.0,
        spent_tokens: int = 0,
    ) -> None:
        if (
            isinstance(usd_max, bool)
            or not isinstance(usd_max, (int, float))
            or not math.isfinite(float(usd_max))
            or usd_max <= 0
        ):
            raise ValueError("usd_max must be a positive finite number")
        if isinstance(tokens_max, bool) or not isinstance(tokens_max, int) or tokens_max <= 0:
            raise ValueError("tokens_max must be a positive integer")
        if (
            isinstance(spent_usd, bool)
            or not isinstance(spent_usd, (int, float))
            or not math.isfinite(float(spent_usd))
            or spent_usd < 0
        ):
            raise ValueError("spent_usd must be a non-negative finite number")
        if isinstance(spent_tokens, bool) or not isinstance(spent_tokens, int) or spent_tokens < 0:
            raise ValueError("spent_tokens must be a non-negative integer")
        if _decimal(spent_usd) > _decimal(usd_max) or spent_tokens > tokens_max:
            raise ValueError("initial spending must not exceed budget limits")

        self._usd_max = float(usd_max)
        self._tokens_max = tokens_max
        self._spent_usd = float(spent_usd)
        self._spent_tokens = spent_tokens
        self._entries: list[dict[str, Any]] = []
        if self._spent_usd or self._spent_tokens:
            self._entries.append(
                {
                    "entry": 1,
                    "recorded_at": datetime.now(timezone.utc).isoformat(),
                    "stage": None,
                    "operation": "opening_balance",
                    "cost_basis": "restored_state",
                    "cost_usd": self._spent_usd,
                    "tokens": self._spent_tokens,
                    "spent_usd_after": self._spent_usd,
                    "spent_tokens_after": self._spent_tokens,
                }
            )

    @property
    def usd_max(self) -> float:
        return self._usd_max

    @property
    def tokens_max(self) -> int:
        return self._tokens_max

    @property
    def spent_usd(self) -> float:
        return self._spent_usd

    @property
    def spent_tokens(self) -> int:
        return self._spent_tokens

    @property
    def entries(self) -> list[dict[str, Any]]:
        return [dict(entry) for entry in self._entries]

    def record(
        self,
        cost_usd: float,
        tokens: int,
        *,
        stage: str | None = None,
        operation: str | None = None,
        cost_basis: str = "unspecified",
        allow_exceeded: bool = False,
    ) -> None:
        if (
            isinstance(cost_usd, bool)
            or not isinstance(cost_usd, (int, float))
            or not math.isfinite(float(cost_usd))
            or cost_usd < 0
        ):
            raise ValueError("cost_usd must be a non-negative finite number")
        if isinstance(tokens, bool) or not isinstance(tokens, int):
            raise ValueError("tokens must be an integer")
        if tokens < 0:
            raise ValueError("tokens must not be negative")
        if stage is not None and (not isinstance(stage, str) or not stage.strip()):
            raise ValueError("stage must be a non-blank string")
        if operation is not None and (not isinstance(operation, str) or not operation.strip()):
            raise ValueError("operation must be a non-blank string")
        if not isinstance(cost_basis, str) or not cost_basis.strip():
            raise ValueError("cost_basis must be a non-blank string")

        cost = float(cost_usd)
        next_usd = _decimal(self._spent_usd) + _decimal(cost)
        next_tokens = self._spent_tokens + tokens
        exceeded = next_usd > _decimal(self._usd_max) or next_tokens > self._tokens_max
        error = BudgetExceeded(
            f"budget exceeded: usd={_decimal_text(next_usd)}/{_decimal_text(_decimal(self._usd_max))}, "
            f"tokens={next_tokens}/{self._tokens_max}"
        )
        if exceeded and not allow_exceeded:
            raise error

        self._spent_usd = float(next_usd)
        self._spent_tokens = next_tokens
        self._entries.append(
            {
                "entry": len(self._entries) + 1,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "stage": stage,
                "operation": operation or "unspecified",
                "cost_basis": cost_basis,
                "cost_usd": cost,
                "tokens": tokens,
                "spent_usd_after": self._spent_usd,
                "spent_tokens_after": self._spent_tokens,
            }
        )
        if exceeded:
            raise error

    @property
    def remaining_usd(self) -> float:
        remaining = _decimal(self._usd_max) - _decimal(self._spent_usd)
        return float(max(Decimal(0), remaining))

    @property
    def remaining_tokens(self) -> int:
        return max(0, self._tokens_max - self._spent_tokens)

    def snapshot(self) -> dict[str, Any]:
        return {
            "usd_max": self._usd_max,
            "tokens_max": self._tokens_max,
            "spent_usd": self._spent_usd,
            "spent_tokens": self._spent_tokens,
            "remaining_usd": self.remaining_usd,
            "remaining_tokens": self.remaining_tokens,
            "entry_count": len(self._entries),
            "entries": self.entries,
        }
