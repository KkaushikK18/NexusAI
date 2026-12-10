import base64
import json
import os
from collections.abc import AsyncGenerator
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol

from dotenv import dotenv_values
from httpx2 import TransportError
from openai import APIConnectionError, APIStatusError, AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam
from openai.types.chat.completion_create_params import ResponseFormat

from nexus.llm.contracts import GatewayError, Generation, Model, Prompt, Usage


class Provider(Protocol):
    model: Model

    def stream(
        self, request: Generation, prompt: Prompt
    ) -> AsyncGenerator[str | Usage]: ...


class MockProvider:
    model = Model("mock", "deterministic-v1", Decimal(0), Decimal(0))

    async def stream(
        self, request: Generation, prompt: Prompt
    ) -> AsyncGenerator[str | Usage]:
        words = request.objective.lower()
        if request.prompt == "agent":
            context = json.loads(request.objective)
            seen = {o["tool"] for o in context["observations"]}
            successful = [o for o in context["observations"] if o["status"] == "ok"]
            names = context["tools"]
            needs_sales = any(
                word in context["objective"].lower()
                for word in ("sales", "revenue", "orders")
            )
            tool = (
                "monthly_sales"
                if needs_sales and "monthly_sales" not in seen
                else "search_documents"
            )
            decision = {
                "action": "finish",
                "tool": "",
                "query": "",
                "months": 0,
                "answer": "",
                "sources": [],
            }
            if tool in names and tool not in seen and not context["final_turn"]:
                decision.update(
                    action="call",
                    tool=tool,
                    months=2 if tool == "monthly_sales" else 0,
                    query="" if tool == "monthly_sales" else context["objective"][:300],
                )
            elif successful:
                decision.update(
                    answer="Read-only evidence is available below. This local mock lists observations without synthesizing them.",
                    sources=[o["id"] for o in successful],
                )
            value = json.dumps(decision)
        elif request.prompt == "grounded":
            passage = json.loads(request.objective)["passages"][0]
            value = json.dumps(
                {"answer": passage["excerpt"][:300], "sources": [passage["source"]]},
                ensure_ascii=False,
            )
        elif prompt.schema:
            label = "other"
            if any(w in words for w in ("sales", "trend", "revenue", "analy")):
                label = "analysis"
            elif any(w in words for w in ("policy", "policies", "document")):
                label = "knowledge"
            value = json.dumps({"intent": label})
        else:
            value = f"Objective: {request.objective}\nEvidence needed: identify the relevant period, source records, and comparison baseline."
        inputs = len((prompt.system + request.objective).encode())
        if len(value.encode()) > request.max_output_tokens:
            raise GatewayError(422, "output_limit")
        for start in range(0, len(value), 16):
            yield value[start : start + 16]
        yield Usage(inputs, len(value.encode()), "mock_bytes")


ROOT_ENV = Path(__file__).resolve().parents[4] / ".env"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/"


class GeminiProvider:
    def __init__(self, model: Model, key: str, *, image: bytes | None = None):
        self.model = model
        self.key = key
        self.image = image

    def with_image(self, image: bytes) -> "GeminiProvider":
        return GeminiProvider(self.model, self.key, image=image)

    async def stream(
        self, request: Generation, prompt: Prompt
    ) -> AsyncGenerator[str | Usage]:
        messages: list[ChatCompletionMessageParam] = [
            {"role": "system", "content": prompt.system},
            {"role": "user", "content": request.objective},
        ]
        if self.image is not None:
            uri = "data:image/jpeg;base64," + base64.b64encode(self.image).decode(
                "ascii"
            )
            messages[1] = {
                "role": "user",
                "content": [
                    {"type": "text", "text": request.objective},
                    {"type": "image_url", "image_url": {"url": uri}},
                ],
            }
        fmt: ResponseFormat = {"type": "text"}
        if prompt.schema:
            fmt = {
                "type": "json_schema",
                "json_schema": {
                    "name": prompt.schema.__name__,
                    "strict": True,
                    "schema": prompt.schema.model_json_schema(),
                },
            }
        try:
            async with AsyncOpenAI(
                api_key=self.key,
                base_url=GEMINI_ENDPOINT,
                max_retries=0,
                timeout=20,
            ) as client:
                chunks = await client.chat.completions.create(
                    model=self.model.name,
                    messages=messages,
                    response_format=fmt,
                    max_tokens=request.max_output_tokens,
                    stream=True,
                    stream_options={"include_usage": True},
                )
                finish = None
                async with chunks:
                    async for chunk in chunks:
                        for choice in chunk.choices:
                            if choice.delta.refusal:
                                raise GatewayError(422, "provider_refusal")
                            if choice.delta.content:
                                yield choice.delta.content
                            if choice.finish_reason:
                                finish = choice.finish_reason
                        if chunk.usage:
                            yield Usage(
                                chunk.usage.prompt_tokens,
                                chunk.usage.completion_tokens,
                                "provider",
                            )
                if finish != "stop":
                    raise GatewayError(
                        422 if finish == "length" else 502, "incomplete_output"
                    )
        except APIStatusError as exc:
            transient = exc.status_code == 429 or exc.status_code >= 500
            raise GatewayError(
                503 if transient else 502,
                "provider_busy" if transient else "provider_rejected",
            ) from exc
        except (APIConnectionError, TransportError) as exc:
            raise GatewayError(503, "provider_connection") from exc


def configured() -> Provider:
    file_settings = dotenv_values(ROOT_ENV, interpolate=False)

    def setting(name: str) -> str:
        return (os.environ.get(name, file_settings.get(name)) or "").strip()

    key = setting("GEMINI_API_KEY")
    provider = setting("NEXUS_LLM_PROVIDER") or ("gemini" if key else "mock")
    if provider == "mock":
        return MockProvider()
    name = setting("NEXUS_LLM_MODEL") or "gemini-3.1-flash-lite"
    if provider != "gemini" or not key:
        raise GatewayError(503, "provider_unconfigured")

    def price(field: str) -> Decimal | None:
        raw = setting(field)
        if not raw:
            return None
        try:
            value = Decimal(raw)
        except InvalidOperation as exc:
            raise GatewayError(503, "invalid_price") from exc
        if not value.is_finite() or value < 0:
            raise GatewayError(503, "invalid_price")
        return value

    input_rate = price("NEXUS_INPUT_USD_PER_MILLION")
    output_rate = price("NEXUS_OUTPUT_USD_PER_MILLION")
    if name == "gemini-3.1-flash-lite":
        input_rate = Decimal("0.25") if input_rate is None else input_rate
        output_rate = Decimal("1.50") if output_rate is None else output_rate
    return GeminiProvider(
        Model(
            "gemini",
            name,
            input_rate,
            output_rate,
        ),
        key,
    )
