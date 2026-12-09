import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import httpx2
import pytest
from openai import AsyncOpenAI

from nexus.llm.contracts import PROMPTS, GatewayError, Generation, Model, Usage
from nexus.llm.providers import GeminiProvider, MockProvider, configured


@pytest.mark.parametrize(
    "objective,intent",
    [
        ("Compare revenue", "analysis"),
        ("Find the refund policy", "knowledge"),
        ("Hello", "other"),
    ],
)
def test_prompt_regression(objective: str, intent: str) -> None:
    async def replay() -> None:
        req = Generation(prompt="classify", objective=objective)
        chunks = [c async for c in MockProvider().stream(req, PROMPTS["classify", 1])]
        assert json.loads("".join(c for c in chunks if isinstance(c, str))) == {
            "intent": intent
        }
        assert isinstance(chunks[-1], Usage)

    asyncio.run(replay())


def test_gemini_wire_replay() -> None:
    def serve(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        assert (
            str(request.url)
            == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        )
        assert request.headers["authorization"] == "Bearer fixture"
        assert body["max_tokens"] == 256
        assert body["messages"][1] == {"role": "user", "content": "Compare sales"}
        assert body["response_format"]["json_schema"]["strict"]
        assert body["stream_options"] == {"include_usage": True}
        base = {
            "id": "replay",
            "model": "fixture",
            "created": 1,
            "object": "chat.completion.chunk",
        }
        frames = [
            {
                **base,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": '{"intent":"analysis"}'},
                        "finish_reason": "stop",
                    }
                ],
            },
            {
                **base,
                "choices": [],
                "usage": {
                    "prompt_tokens": 27,
                    "completion_tokens": 6,
                    "total_tokens": 33,
                },
            },
        ]
        data = (
            "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in frames)
            + "data: [DONE]\n\n"
        )
        return httpx2.Response(
            200, headers={"Content-Type": "text/event-stream"}, content=data
        )

    async def replay() -> None:
        def test_client(
            *, api_key: str, base_url: str, max_retries: int, timeout: int
        ) -> AsyncOpenAI:
            return AsyncOpenAI(
                api_key=api_key,
                base_url=base_url,
                max_retries=max_retries,
                timeout=timeout,
                http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(serve)),
            )

        req = Generation(prompt="classify", objective="Compare sales")
        with patch("nexus.llm.providers.AsyncOpenAI", side_effect=test_client):
            items = [
                c
                async for c in GeminiProvider(
                    Model("gemini", "fixture"), "fixture"
                ).stream(req, PROMPTS["classify", 1])
            ]
        assert items == ['{"intent":"analysis"}', Usage(27, 6, "provider")]

    asyncio.run(replay())


def test_root_env_switch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    env = tmp_path / ".env"
    monkeypatch.setattr("nexus.llm.providers.ROOT_ENV", env)
    for name in ("NEXUS_LLM_PROVIDER", "GEMINI_API_KEY", "NEXUS_LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    assert isinstance(configured(), MockProvider)
    env.write_text("GEMINI_API_KEY=fixture\nNEXUS_LLM_MODEL=custom\n")
    assert configured().model == Model("gemini", "custom")
    monkeypatch.setenv("NEXUS_LLM_PROVIDER", "mock")
    assert isinstance(configured(), MockProvider)
    monkeypatch.setenv("NEXUS_LLM_PROVIDER", "gemini")
    env.write_text("GEMINI_API_KEY=\n")
    with pytest.raises(GatewayError, match="provider_unconfigured"):
        configured()
