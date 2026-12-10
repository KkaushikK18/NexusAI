import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID, uuid4

from sqlalchemy import Connection, text

from nexus.llm.contracts import GatewayError, Generation, Model, Prompt, Usage
from nexus.workspace_service import require
from nexus.workspaces import engine


@contextmanager
def transaction(identity: tuple[str, str]) -> Iterator[Connection]:
    with engine().begin() as db:
        db.execute(
            text(
                "SELECT set_config('nexus.actor',identity.resolve_user(:i,:s)::text,true)"
            ),
            {"i": identity[0], "s": identity[1]},
        )
        yield db


def estimate_input(request: Generation, prompt: Prompt) -> int:
    schema = json.dumps(prompt.schema.model_json_schema()) if prompt.schema else ""
    return len((request.objective + prompt.system + schema).encode()) + 256


def reserve(
    identity: tuple[str, str],
    space: UUID,
    run: UUID,
    request: Generation,
    prompt: Prompt,
    model: Model,
    input_overhead: int = 0,
) -> UUID:
    ceiling = (
        estimate_input(request, prompt) + request.max_output_tokens + input_overhead
    )
    attempt = uuid4()
    with transaction(identity) as db:
        require(db, space, "llm:generate")
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:id,0))"),
            {"id": str(space)},
        )
        used, active, recent = db.execute(
            text("""
          SELECT coalesce(sum(charged) FILTER(WHERE started_at>=date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'),0),
          count(*) FILTER(WHERE state='pending' AND started_at>now()-interval '2 minutes'),
          count(*) FILTER(WHERE started_at>now()-interval '1 minute')
          FROM identity.model_attempts WHERE workspace_id=:w AND started_at>=least(now()-interval '2 minutes',date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC')
        """),
            {"w": space},
        ).one()
        if used + ceiling > int(os.getenv("NEXUS_DAILY_TOKEN_LIMIT", "100000")):
            raise GatewayError(429, "workspace_token_budget")
        if active >= 2 or recent >= int(os.getenv("NEXUS_MODEL_RATE_PER_MINUTE", "20")):
            raise GatewayError(429, "workspace_rate_limit")
        db.execute(
            text("""INSERT INTO identity.model_attempts(id,run_id,workspace_id,provider,model,prompt,version,reserved,charged)
          VALUES(:id,:run,:w,:provider,:model,:prompt,:version,:amount,:amount)"""),
            {
                "id": attempt,
                "run": run,
                "w": space,
                "provider": model.provider,
                "model": model.name,
                "prompt": request.prompt,
                "version": request.version,
                "amount": ceiling,
            },
        )
    return attempt


def settle(
    identity: tuple[str, str],
    attempt: UUID,
    state: str,
    model: Model,
    usage: Usage | None,
) -> None:
    cost = None
    if usage and model.input_price is not None and model.output_price is not None:
        cost = (
            usage.inputs * model.input_price + usage.outputs * model.output_price
        ) / 1000000
    with transaction(identity) as db:
        db.execute(
            text("""UPDATE identity.model_attempts SET state=:state,charged=coalesce(:total,charged),
          input_tokens=:inputs,output_tokens=:outputs,source=:source,estimated_usd=:cost
          WHERE id=:id AND state='pending'"""),
            {
                "id": attempt,
                "state": state,
                "total": usage.inputs + usage.outputs if usage else None,
                "inputs": usage.inputs if usage else None,
                "outputs": usage.outputs if usage else None,
                "source": usage.source if usage else "reservation",
                "cost": cost,
            },
        )


def totals(db: Connection, space: UUID) -> dict[str, object]:
    require(db, space, "usage:read")
    return dict(
        db.execute(
            text("""SELECT count(*) AS attempts,coalesce(sum(charged),0)::bigint AS budget_tokens,
       coalesce(sum(input_tokens+output_tokens) FILTER(WHERE source='provider'),0)::bigint AS provider_tokens,
       count(*) FILTER(WHERE source='reservation') AS unconfirmed_attempts,
       sum(estimated_usd) AS estimated_usd_for_priced_attempts
       FROM identity.model_attempts WHERE workspace_id=:w AND started_at>=date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"""),
            {"w": space},
        )
        .mappings()
        .one()
    )
