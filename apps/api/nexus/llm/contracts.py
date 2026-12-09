from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class Generation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: Literal["classify", "brief"]
    version: Literal[1] = 1
    objective: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]
    max_output_tokens: int = Field(default=256, ge=32, le=1024, strict=True)


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Literal["analysis", "knowledge", "other"]


@dataclass(frozen=True)
class Prompt:
    system: str
    schema: type[Intent] | None
    limitation: str


PROMPTS = {
    ("classify", 1): Prompt(
        "Classify the user's objective as analysis for metrics or trends, knowledge for policies or documents, otherwise other. Return the intent field only.",
        Intent,
        "Classification only; does not perform the task.",
    ),
    ("brief", 1): Prompt(
        "Turn the user's objective into a short investigation brief. Identify evidence needed. Do not claim to have retrieved evidence or taken action.",
        None,
        "Planning text only; no organizational evidence is available.",
    ),
}


@dataclass(frozen=True)
class Usage:
    inputs: int
    outputs: int
    source: str


@dataclass(frozen=True)
class Model:
    provider: str
    name: str
    input_price: Decimal | None = None
    output_price: Decimal | None = None


class GatewayError(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status = status
        self.code = code
