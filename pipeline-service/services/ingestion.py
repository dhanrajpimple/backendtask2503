from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
import os
from typing import Any

import dlt
import requests
from requests import Response
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models.customer import Customer


MOCK_SERVER_BASE_URL = os.getenv("MOCK_SERVER_BASE_URL", "http://mock-server:5000")


class IngestionError(Exception):
    pass


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


def _normalize_customer_payload(customers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pipeline = dlt.pipeline(
        pipeline_name="customer_ingestion",
        destination="filesystem",
        dataset_name="normalized_customers",
    )
    source = dlt.resource(customers, name="customers", write_disposition="replace")
    pipeline.extract(source)
    return customers


def _fetch_page(page: int, limit: int) -> dict[str, Any]:
    url = f"{MOCK_SERVER_BASE_URL}/api/customers"
    try:
        response: Response = requests.get(
            url, params={"page": page, "limit": limit}, timeout=10
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise IngestionError(f"Failed to fetch customer data from mock server: {exc}") from exc

    payload = response.json()
    if "data" not in payload or "total" not in payload:
        raise IngestionError("Mock server response is missing required pagination fields.")

    return payload


def fetch_all_customers(limit: int = 10) -> list[dict[str, Any]]:
    customers: list[dict[str, Any]] = []
    page = 1
    total = None

    while total is None or len(customers) < total:
        payload = _fetch_page(page=page, limit=limit)
        batch = payload.get("data", [])
        total = payload.get("total", 0)

        if not batch:
            break

        customers.extend(batch)
        page += 1

    return customers


def upsert_customers(db: Session, customers: list[dict[str, Any]]) -> int:
    if not customers:
        return 0

    normalized_customers = _normalize_customer_payload(customers)
    values = [
        {
            "customer_id": customer["customer_id"],
            "first_name": customer["first_name"],
            "last_name": customer["last_name"],
            "email": customer["email"],
            "phone": customer.get("phone"),
            "address": customer.get("address"),
            "date_of_birth": _parse_date(customer.get("date_of_birth")),
            "account_balance": Decimal(str(customer.get("account_balance", 0))),
            "created_at": _parse_datetime(customer.get("created_at")),
        }
        for customer in normalized_customers
    ]

    stmt = insert(Customer).values(values)
    upsert_stmt = stmt.on_conflict_do_update(
        index_elements=[Customer.customer_id],
        set_={
            "first_name": stmt.excluded.first_name,
            "last_name": stmt.excluded.last_name,
            "email": stmt.excluded.email,
            "phone": stmt.excluded.phone,
            "address": stmt.excluded.address,
            "date_of_birth": stmt.excluded.date_of_birth,
            "account_balance": stmt.excluded.account_balance,
            "created_at": stmt.excluded.created_at,
        },
    )

    try:
        db.execute(upsert_stmt)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return len(values)


def ingest_customers(db: Session) -> int:
    customers = fetch_all_customers(limit=10)
    return upsert_customers(db, customers)


def list_customers(db: Session, page: int, limit: int) -> tuple[list[Customer], int]:
    total = db.scalar(select(func.count()).select_from(Customer)) or 0
    offset = (page - 1) * limit
    records = db.scalars(
        select(Customer).order_by(Customer.created_at.asc()).offset(offset).limit(limit)
    ).all()
    return records, total


def get_customer_by_id(db: Session, customer_id: str) -> Customer | None:
    return db.get(Customer, customer_id)
