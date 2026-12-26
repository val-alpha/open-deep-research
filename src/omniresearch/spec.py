"""ResearchSpec schemas and validation."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SectionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    word_target: int = Field(default=800, gt=0)
    depends_on: list[str] = Field(default_factory=list)


class BudgetSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    usd_max: float = Field(default=5.0, gt=0, allow_inf_nan=False)
    tokens_max: int = Field(default=4_000_000, gt=0)


class AuthorSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    affiliation: str = ""
    orcid: str = ""
    corresponding: bool = False


class DeclarationsSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    funding: str = ""
    conflicts_of_interest: str = ""
    ethics_approval: str = ""
    consent: str = ""
    data_availability: str = ""
    code_availability: str = ""
    author_contributions: str = ""
    acknowledgements: str = ""


class ResearchSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    mode: Literal["report", "paper", "journal"]
    topic: str = Field(min_length=1)
    source_language: Literal["auto", "en", "id"] = "auto"
    language: Literal["en", "id"] = "en"
    venue: str = "none"
    reporting_guideline: Literal["auto", "prisma", "strobe", "consort", "none"] = "auto"
    quality_threshold: float = Field(default=0.6, ge=0, le=1)
    sections: list[SectionSpec] = Field(min_length=1)
    required_sources: dict[str, Any] = Field(
        default_factory=lambda: {
            "min_papers": 1,
            "databases": ["openalex", "s2", "arxiv"],
        }
    )
    rubric: list[str] = Field(default_factory=lambda: ["novelty", "evidence", "clarity"])
    budget: BudgetSpec = Field(default_factory=BudgetSpec)
    authors: list[AuthorSpec] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    declarations: DeclarationsSpec = Field(default_factory=DeclarationsSpec)
    gates: list[str] = Field(
        default_factory=lambda: ["citation", "numeric", "claim_evidence", "result_fitness"]
    )

    @model_validator(mode="after")
    def validate_research_spec(self) -> "ResearchSpec":
        if not self.topic.strip():
            raise ValueError("topic must not be blank")
        section_ids = [section.id for section in self.sections]
        if len(section_ids) != len(set(section_ids)):
            raise ValueError("section ids must be unique")
        known_ids = set(section_ids)
        for section in self.sections:
            missing = set(section.depends_on) - known_ids
            if missing:
                raise ValueError(f"section {section.id} has unknown dependencies: {sorted(missing)}")
        required_gates = {"citation", "numeric", "claim_evidence", "result_fitness"}
        missing_gates = required_gates - set(self.gates)
        if missing_gates:
            raise ValueError(f"missing required gates: {sorted(missing_gates)}")
        return self
