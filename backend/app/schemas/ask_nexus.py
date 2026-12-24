from pydantic import BaseModel, ConfigDict, Field, field_validator


class AskNexusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=2, max_length=500)

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        value = " ".join(value.split())

        if len(value) < 2:
            raise ValueError("Question must contain at least 2 characters.")

        return value


class AskNexusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    analysis_id: str
    question: str
    answered: bool
    answer: str
    evidence: list[str] = Field(default_factory=list)
