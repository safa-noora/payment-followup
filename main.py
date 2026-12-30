import os
from datetime import date
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import ForeignKey, Numeric, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

# SQLite for now; set DATABASE_URL to switch to PostgreSQL later
engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///app.db"))


# ---------- Database tables ----------
class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(20))
    email: Mapped[str] = mapped_column(String(100))


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    issue_date: Mapped[date]
    due_date: Mapped[date]


Base.metadata.create_all(engine)


# ---------- Input validation ----------
class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(max_length=20)
    email: str = Field(max_length=100)


class InvoiceIn(BaseModel):
    number: str = Field(min_length=1, max_length=30)
    customer_id: int
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    issue_date: date
    due_date: date

    @model_validator(mode="after")
    def check_dates(self):
        if self.due_date < self.issue_date:
            raise ValueError("due_date cannot be before issue_date")
        return self


app = FastAPI(title="Payment Follow-up System")


def get_db():
    with Session(engine) as db:
        yield db


def find(db, model, item_id):
    item = db.get(model, item_id)
    if not item:
        raise HTTPException(404, f"{model.__name__} not found")
    return item


def save(db, item, data):
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def check_invoice(db, data, current_id=None):
    find(db, Customer, data.customer_id)
    other = db.scalar(select(Invoice).where(Invoice.number == data.number))
    if other and other.id != current_id:
        raise HTTPException(409, "Invoice number already exists")


# ---------- Customers ----------
@app.post("/customers", status_code=201)
def add_customer(data: CustomerIn, db: Session = Depends(get_db)):
    return save(db, Customer(), data)


@app.get("/customers")
def list_customers(db: Session = Depends(get_db)):
    return db.scalars(select(Customer)).all()


@app.put("/customers/{item_id}")
def edit_customer(item_id: int, data: CustomerIn, db: Session = Depends(get_db)):
    return save(db, find(db, Customer, item_id), data)


@app.delete("/customers/{item_id}", status_code=204)
def delete_customer(item_id: int, db: Session = Depends(get_db)):
    customer = find(db, Customer, item_id)
    if db.scalar(select(Invoice).where(Invoice.customer_id == item_id)):
        raise HTTPException(409, "Customer has invoices, so cannot be deleted")
    db.delete(customer)
    db.commit()


# ---------- Invoices ----------
@app.post("/invoices", status_code=201)
def add_invoice(data: InvoiceIn, db: Session = Depends(get_db)):
    check_invoice(db, data)
    return save(db, Invoice(), data)


@app.get("/invoices")
def list_invoices(db: Session = Depends(get_db)):
    return db.scalars(select(Invoice).order_by(Invoice.due_date)).all()


@app.put("/invoices/{item_id}")
def edit_invoice(item_id: int, data: InvoiceIn, db: Session = Depends(get_db)):
    invoice = find(db, Invoice, item_id)
    check_invoice(db, data, item_id)
    return save(db, invoice, data)


@app.delete("/invoices/{item_id}", status_code=204)
def delete_invoice(item_id: int, db: Session = Depends(get_db)):
    db.delete(find(db, Invoice, item_id))
    db.commit()