import asyncio
import random
from collections.abc import AsyncGenerator
from contextlib import aclosing
from dataclasses import asdict, dataclass
from uuid import UUID, uuid4

import anyio
from pydantic import ValidationError

from nexus.llm import ledger
from nexus.llm.contracts import PROMPTS, GatewayError, Generation, Prompt, Usage
from nexus.llm.providers import Provider


@dataclass
class Run:
    id: UUID
    attempt: UUID
    identity: tuple[str, str]
    workspace: UUID
    request: Generation
    prompt: Prompt
    provider: Provider
    max_attempts: int = 2
    input_overhead: int = 0

    @classmethod
    async def start(
        cls,
        identity: tuple[str, str],
        workspace: UUID,
        request: Generation,
        provider: Provider,
        *,
        max_attempts: int = 2,
        input_overhead: int = 0,
    ) -> "Run":
        run = uuid4()
        prompt = PROMPTS[request.prompt, request.version]
        attempt = await asyncio.to_thread(
            ledger.reserve,
            identity,
            workspace,
            run,
            request,
            prompt,
            provider.model,
            input_overhead,
        )
        return cls(
            run,
            attempt,
            identity,
            workspace,
            request,
            prompt,
            provider,
            max_attempts,
            input_overhead,
        )

    async def events(self) -> AsyncGenerator[dict[str, object]]:
        model = self.provider.model
        for index in range(self.max_attempts):
            usage = None
            state = "interrupted"
            pieces = []
            output_bytes = 0
            exposed = False
            try:
                async with asyncio.timeout(30):
                    async with aclosing(
                        self.provider.stream(self.request, self.prompt)
                    ) as chunks:
                        async for chunk in chunks:
                            if isinstance(chunk, Usage):
                                usage = chunk
                            else:
                                output_bytes += len(chunk.encode())
                                if (
                                    output_bytes
                                    > self.request.max_output_tokens * 12 + 1024
                                ):
                                    raise GatewayError(502, "output_limit")
                                pieces.append(chunk)
                                if not self.prompt.schema:
                                    exposed = True
                                    yield {"event": "delta", "text": chunk}
                    value = "".join(pieces)
                    if not value.strip():
                        raise GatewayError(502, "empty_output")
                    result: object = value
                    if self.prompt.schema:
                        result = self.prompt.schema.model_validate_json(
                            value
                        ).model_dump()
                    if usage is None:
                        raise GatewayError(502, "usage_missing")
                    state = "completed"
            except (TimeoutError, ValidationError, GatewayError) as exc:
                error = (
                    exc
                    if isinstance(exc, GatewayError)
                    else GatewayError(504, "timeout")
                    if isinstance(exc, TimeoutError)
                    else GatewayError(502, "invalid_output")
                )
                state = error.code
                if (
                    index + 1 >= self.max_attempts
                    or exposed
                    or state
                    not in {
                        "provider_busy",
                        "provider_connection",
                        "invalid_output",
                        "timeout",
                    }
                ):
                    raise error from None
            finally:
                with anyio.CancelScope(shield=True):
                    await asyncio.to_thread(
                        ledger.settle, self.identity, self.attempt, state, model, usage
                    )
            if state == "completed" and usage:
                yield {
                    "event": "done",
                    "run_id": str(self.id),
                    "prompt": self.request.prompt,
                    "version": self.request.version,
                    "provider": model.provider,
                    "model": model.name,
                    "result": result,
                    "usage": asdict(usage),
                    "attempts": index + 1,
                }
                return
            await asyncio.sleep(0.25 * (2**index) + random.uniform(0, 0.15))
            self.attempt = await asyncio.to_thread(
                ledger.reserve,
                self.identity,
                self.workspace,
                self.id,
                self.request,
                self.prompt,
                model,
                self.input_overhead,
            )
