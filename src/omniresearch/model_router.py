"""Role-based model routing and cost tracking helper (F7.2)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal

from .budget import BudgetTracker

ModelRole = Literal["summarization", "extraction", "compression", "writing", "review"]

DEFAULT_ROLE_MODELS: dict[ModelRole, str] = {
    "summarization": "mistral-small-latest",
    "extraction": "mistral-small-latest",
    "compression": "mistral-small-latest",
    "writing": "mistral-large-latest",
    "review": "mistral-large-latest",
}


@dataclass(frozen=True)
class ModelRoute:
    role: ModelRole
    model: str
    prompt_price_usd_per_million: float = 0.0
    completion_price_usd_per_million: float = 0.0

    def estimate_cost_usd(self, prompt_tokens: int, completion_tokens: int) -> float:
        if prompt_tokens < 0 or completion_tokens < 0:
            raise ValueError("token counts must be non-negative")
        return (
            prompt_tokens * self.prompt_price_usd_per_million
            + completion_tokens * self.completion_price_usd_per_million
        ) / 1_000_000.0


@dataclass
class ModelRouter:
    """Routes pipeline roles to dedicated models and records usage to BudgetTracker."""

    overrides: dict[ModelRole, str] = field(default_factory=dict)
    pricing: dict[ModelRole, tuple[float, float]] = field(default_factory=dict)

    def resolve(self, role: ModelRole) -> ModelRoute:
        if role not in DEFAULT_ROLE_MODELS:
            raise ValueError(f"unsupported model role: {role}")
        env_key = f"OMNIRESEARCH_MODEL_{role.upper()}"
        model = self.overrides.get(role) or os.environ.get(env_key) or DEFAULT_ROLE_MODELS[role]
        prompt_price, completion_price = self.pricing.get(role, (0.0, 0.0))
        return ModelRoute(
            role=role,
            model=model,
            prompt_price_usd_per_million=prompt_price,
            completion_price_usd_per_million=completion_price,
        )

    def record_usage(
        self,
        budget: BudgetTracker,
        *,
        stage: str,
        role: ModelRole,
        prompt_tokens: int,
        completion_tokens: int,
        cost_usd: float | None = None,
        cost_basis: str = "provider_usage",
    ) -> dict[str, object]:
        route = self.resolve(role)
        total_tokens = prompt_tokens + completion_tokens
        computed_cost = (
            route.estimate_cost_usd(prompt_tokens, completion_tokens)
            if cost_usd is None
            else cost_usd
        )
        budget.record(
            computed_cost,
            total_tokens,
            stage=stage,
            operation=f"llm_{role}:{route.model}",
            cost_basis=cost_basis,
            allow_exceeded=True,
        )
        return {
            "role": role,
            "model": route.model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "cost_usd": computed_cost,
        }
