import hashlib
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import ForeignKey, Numeric, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

# SQLite on your computer; DATABASE_URL points to PostgreSQL when online
url = os.getenv("DATABASE_URL", "sqlite:///app.db")
url = url.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(url, pool_pre_ping=True)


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


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    paid_on: Mapped[date]


class Note(Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    text: Mapped[str] = mapped_column(String(500))
    contacted_on: Mapped[date]
    promised_date: Mapped[date | None]
    promised_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    salt: Mapped[str] = mapped_column(String(32))
    password_hash: Mapped[str] = mapped_column(String(128))


Base.metadata.create_all(engine)

# Signs login tokens. Without SECRET_KEY set, a restart logs everyone out.
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
bearer = HTTPBearer(auto_error=False)


def hash_password(password, salt):
    # Passwords are never stored, only this one-way hash
    return hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1
    ).hex()


def require_login(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
):
    if request.url.path == "/login":
        return
    try:
        jwt.decode(
            credentials.credentials if credentials else "",
            SECRET_KEY,
            algorithms=["HS256"],
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Please log in")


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


class PaymentIn(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    paid_on: date
    save_extra_as_advance: bool = False


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    contacted_on: date
    promised_date: date | None = None
    promised_amount: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=2
    )

    @model_validator(mode="after")
    def check_promise(self):
        if (self.promised_date is None) != (self.promised_amount is None):
            raise ValueError("Give both promised_date and promised_amount, or neither")
        if self.promised_date and self.promised_date < self.contacted_on:
            raise ValueError("promised_date cannot be before contacted_on")
        return self


app = FastAPI(title="Payment Follow-up System", dependencies=[Depends(require_login)])
# Allow the React app (a different address) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_URL", "http://localhost:5173")],
    allow_methods=["*"],
    allow_headers=["*"],
)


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


# ---------- Login ----------
class LoginIn(BaseModel):
    username: str = Field(max_length=50)
    password: str = Field(max_length=100)


@app.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == data.username))
    if not user or not secrets.compare_digest(
        hash_password(data.password, user.salt), user.password_hash
    ):
        raise HTTPException(401, "Wrong username or password")
    expires = datetime.now(timezone.utc) + timedelta(hours=8)
    token = jwt.encode({"sub": user.username, "exp": expires}, SECRET_KEY, "HS256")
    return {"token": token}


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
    invoice = find(db, Invoice, item_id)
    if get_payments(db, item_id):
        raise HTTPException(409, "Invoice has payments, so cannot be deleted")
    for note in get_notes(db, item_id):
        db.delete(note)
    db.flush()  # remove notes first, PostgreSQL checks this
    db.delete(invoice)
    db.commit()


# ---------- Payments ----------
def get_payments(db, invoice_id):
    return db.scalars(select(Payment).where(Payment.invoice_id == invoice_id)).all()


def summary(db, invoice):
    paid = sum((p.amount for p in get_payments(db, invoice.id)), Decimal(0))
    balance = max(invoice.amount - paid, Decimal(0))
    if balance == 0:
        status = "Paid"
    elif paid > 0:
        status = "Partly paid"
    else:
        status = "Unpaid"
    return {
        "invoice": invoice.number,
        "amount": invoice.amount,
        "paid": paid,
        "balance": balance,
        "advance": max(paid - invoice.amount, Decimal(0)),
        "status": status,
        "overdue": balance > 0 and date.today() > invoice.due_date,
    }


@app.post("/invoices/{item_id}/payments", status_code=201)
def add_payment(item_id: int, data: PaymentIn, db: Session = Depends(get_db)):
    invoice = find(db, Invoice, item_id)
    balance = summary(db, invoice)["balance"]
    extra = data.amount - balance
    if extra > 0 and not data.save_extra_as_advance:
        raise HTTPException(
            409,
            f"This is {extra:.2f} more than the balance of {balance:.2f}. "
            "To keep the extra as an advance, send again with "
            "save_extra_as_advance set to true.",
        )
    db.add(Payment(invoice_id=item_id, amount=data.amount, paid_on=data.paid_on))
    db.commit()
    return summary(db, invoice)


@app.get("/invoices/{item_id}/summary")
def invoice_summary(item_id: int, db: Session = Depends(get_db)):
    return summary(db, find(db, Invoice, item_id))


@app.get("/invoices/{item_id}/payments")
def list_payments(item_id: int, db: Session = Depends(get_db)):
    find(db, Invoice, item_id)
    return get_payments(db, item_id)


@app.delete("/payments/{item_id}", status_code=204)
def delete_payment(item_id: int, db: Session = Depends(get_db)):
    db.delete(find(db, Payment, item_id))
    db.commit()


# ---------- Call notes and promises ----------
def get_notes(db, invoice_id):
    query = select(Note).where(Note.invoice_id == invoice_id)
    return db.scalars(query.order_by(Note.contacted_on, Note.id)).all()


def promise_status(db, invoice_id):
    promises = [n for n in get_notes(db, invoice_id) if n.promised_date]
    if not promises:
        return "No promise"
    latest = promises[-1]
    paid = sum(
        p.amount
        for p in get_payments(db, invoice_id)
        if latest.contacted_on <= p.paid_on <= latest.promised_date
    )
    if paid >= latest.promised_amount:
        return "Kept"
    return "Broken" if date.today() > latest.promised_date else "Waiting"


@app.post("/invoices/{item_id}/notes", status_code=201)
def add_note(item_id: int, data: NoteIn, db: Session = Depends(get_db)):
    find(db, Invoice, item_id)
    return save(db, Note(invoice_id=item_id), data)


@app.get("/invoices/{item_id}/notes")
def list_notes(item_id: int, db: Session = Depends(get_db)):
    find(db, Invoice, item_id)
    return get_notes(db, item_id)


# ---------- Follow-up list ----------
@app.get("/follow-ups")
def follow_ups(db: Session = Depends(get_db)):
    rows = []
    for invoice in db.scalars(select(Invoice)).all():
        info = summary(db, invoice)
        if not info["overdue"]:
            continue
        customer = db.get(Customer, invoice.customer_id)
        days = (date.today() - invoice.due_date).days
        rows.append(
            {
                "customer": customer.name,
                "phone": customer.phone,
                "id": invoice.id,
                "invoice": invoice.number,
                "balance": info["balance"],
                "days_overdue": days,
                "score": info["balance"] * days,
                "promise": promise_status(db, invoice.id),
            }
        )
    # Broken promises first, then the highest score
    rows.sort(key=lambda r: (r["promise"] == "Broken", r["score"]), reverse=True)
    return rows


# ---------- Dashboard totals ----------
@app.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    pending = overdue = Decimal(0)
    broken = 0
    for invoice in db.scalars(select(Invoice)).all():
        info = summary(db, invoice)
        pending += info["balance"]
        if info["overdue"]:
            overdue += info["balance"]
            if promise_status(db, invoice.id) == "Broken":
                broken += 1
    return {"pending": pending, "overdue": overdue, "broken": broken}