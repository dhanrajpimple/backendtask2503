from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models.customer import Customer
from services.ingestion import IngestionError, get_customer_by_id, ingest_customers, list_customers


app = FastAPI(title="Customer Pipeline Service", version="1.0.0")


class CustomerResponse(BaseModel):
    customer_id: str
    first_name: str
    last_name: str
    email: str
    phone: str | None
    address: str | None
    date_of_birth: str | None
    account_balance: Decimal | None
    created_at: str | None

    model_config = ConfigDict(from_attributes=True)


class PaginatedCustomersResponse(BaseModel):
    data: list[CustomerResponse]
    total: int
    page: int
    limit: int


class IngestionResponse(BaseModel):
    status: str
    records_processed: int


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


def serialize_customer(customer: Customer) -> CustomerResponse:
    return CustomerResponse(
        customer_id=customer.customer_id,
        first_name=customer.first_name,
        last_name=customer.last_name,
        email=customer.email,
        phone=customer.phone,
        address=customer.address,
        date_of_birth=customer.date_of_birth.isoformat() if customer.date_of_birth else None,
        account_balance=customer.account_balance,
        created_at=customer.created_at.isoformat() if customer.created_at else None,
    )


@app.post("/api/ingest", response_model=IngestionResponse)
def ingest(db: Session = Depends(get_db)):
    try:
        processed = ingest_customers(db)
    except IngestionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Ingestion failed") from exc

    return IngestionResponse(status="success", records_processed=processed)


@app.get("/api/customers", response_model=PaginatedCustomersResponse)
def get_customers(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    customers, total = list_customers(db, page=page, limit=limit)
    return PaginatedCustomersResponse(
        data=[serialize_customer(customer) for customer in customers],
        total=total,
        page=page,
        limit=limit,
    )


@app.get("/api/customers/{customer_id}", response_model=CustomerResponse)
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    customer = get_customer_by_id(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return serialize_customer(customer)
