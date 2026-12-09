"""Load a new synthetic workspace dataset in one PostgreSQL transaction."""

import argparse
import hashlib
import json
import os
from datetime import date, timedelta
from pathlib import Path
from uuid import UUID

import numpy as np
import psycopg
from dotenv import load_dotenv
from evidence import documents, scenarios
from faker import Faker
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
SIZES = {"tiny": 4, "small": 24, "medium": 120, "large": 1000}
DEPARTMENTS = [
    "Sales",
    "Marketing",
    "Finance",
    "Customer Support",
    "Inventory",
    "Logistics",
    "Product",
    "Engineering",
    "Human Resources",
]


def generate(seed, scale):
    rng = np.random.default_rng(seed)
    fake = Faker("en_US")
    fake.seed_instance(seed)
    tables = {}

    def add(table, *values):
        rows = tables.setdefault(table, [])
        ident = len(rows) + 1
        rows.append((ident, *values))
        return ident

    n = SIZES[scale]
    for name in DEPARTMENTS:
        add("departments", name)
    for i in range(max(9, n // 6)):
        add("employees", 1 + i % 9, fake.name())
    for _ in range(n * 10):
        add("customers", fake.name())
    for name in ("Electronics", "Home"):
        add("categories", name)
    for name in ("Larch Components", "Elm Supply"):
        add("suppliers", name)
    for name in ("West", "East"):
        add("warehouses", name)
    for i in range(max(4, n)):
        add(
            "products",
            1 + i % 2,
            1 + i % 2,
            f"Meridian {fake.word()} {i + 1}",
            int(rng.integers(1500, 8000)),
        )
    add("marketing_campaigns", "Spring acquisition")
    for period in (0, 1):
        start = date(2025, 3 + period, 1)
        add("campaign_performance", 1, start, 100000 * (1 + period), 100)
        for day in range(28):
            for slot in range(2 * n):
                warehouse = 1 + slot % 2
                if period and warehouse == 1 and slot % 4 == 0:
                    continue
                placed = start + timedelta(days=day)
                customer = int(rng.integers(1, n * 10 + 1))
                order = add("orders", customer, placed)
                product = (
                    1
                    if warehouse == 1
                    else 2 + int(rng.integers(len(tables["products"]) - 1))
                )
                price = tables["products"][product - 1][-1]
                add("order_items", order, product, 1, price)
                add("payments", order, price)
                add(
                    "shipments",
                    order,
                    warehouse,
                    placed + timedelta(days=7 if period and warehouse == 1 else 2),
                )
                if product == 1 and (day % 3 == 0 if period else day == 0):
                    add("refunds", order, price)
                    add("product_reviews", order, product, 1)
                    ticket = add("support_tickets", order, 4, "defective unit")
                    add(
                        "ticket_messages",
                        ticket,
                        "Unit failed inspection after delivery.",
                    )
        add(
            "inventory_movements",
            1,
            1,
            start + timedelta(days=1 + 7 * period),
            start + timedelta(days=1),
            28 * n,
        )
    add("inventory", 1, 1, 0)
    add("inventory", 2, 2, 2 * n)
    add(
        "business_events",
        date(2025, 4, 1),
        "West replenishment delayed. April allocation reduced.",
    )
    add("action_items", 5, "Review West replenishment lead times", "proposed")
    return tables


def main():
    p = argparse.ArgumentParser()
    p.add_argument("workspace", type=UUID)
    p.add_argument("--output", type=Path, default=ROOT / "demo_company/generated")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--size", choices=SIZES, default="small")
    args = p.parse_args()
    load_dotenv(ROOT / ".env")
    data = generate(args.seed, args.size)
    digest = hashlib.sha256()
    for name, rows in data.items():
        digest.update(name.encode())
        for row in rows:
            digest.update((json.dumps(row, default=str) + "\n").encode())
    checksum = digest.hexdigest()
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        if not db.execute(
            "SELECT 1 FROM identity.workspaces WHERE id=%s FOR UPDATE",
            (args.workspace,),
        ).fetchone():
            p.error("Create the target workspace first")
        existing = db.execute(
            "SELECT checksum FROM commerce.dataset_versions WHERE workspace_id=%s",
            (args.workspace,),
        ).fetchone()
        if existing and existing[0] != checksum:
            p.error("Target already has a different dataset. Create a new workspace.")
        if not existing:
            with db.cursor() as cur:
                for table, rows in data.items():
                    with cur.copy(
                        sql.SQL("COPY commerce.{} FROM STDIN").format(
                            sql.Identifier(table)
                        )
                    ) as copy:
                        for row in rows:
                            copy.write_row((args.workspace, *row))
            db.execute(
                "INSERT INTO commerce.dataset_versions VALUES (%s,%s,%s,%s)",
                (args.workspace, checksum, args.seed, args.size),
            )
        truth = scenarios(db, args.workspace, data)
    target = args.output / str(args.workspace)
    target.mkdir(parents=True, exist_ok=True)
    documents(target, truth)
    (target / "manifest.json").write_text(
        json.dumps(
            {
                "version": 1,
                "seed": args.seed,
                "size": args.size,
                "sha256": checksum,
                "scenarios": truth,
            },
            indent=2,
        ),
        encoding="utf8",
    )
    print(f"{len(data['orders'])} orders | {checksum} | {target}")


if __name__ == "__main__":
    main()
