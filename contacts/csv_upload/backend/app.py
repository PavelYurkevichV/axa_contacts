import csv
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import DateTime, Integer, String, create_engine, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import (
    Mapped,
    Session,
    declarative_base,
    mapped_column,
    sessionmaker,
)


BASE_DIR = Path(__file__).resolve().parent

DATABASE_URL_ENV = "DATABASE_URL"
DEFAULT_DATABASE_URL = (
    "postgresql+psycopg2://postgres:postgres@localhost:5432/contacts_db"
)

DATABASE_URL = os.getenv(DATABASE_URL_ENV, DEFAULT_DATABASE_URL)

engine = create_engine(
    DATABASE_URL,
    future=True,
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base: Any = declarative_base()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("contacts_app")


class Contact(Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ContactIn(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=1, max_length=100)


class ContactOut(BaseModel):
    id: int
    email: EmailStr
    name: str
    created_at: str
    updated_at: str


class UploadSummary(BaseModel):
    created: int
    updated: int
    errors: List[str]


class PaginatedContacts(BaseModel):
    items: List[ContactOut]
    total: int
    page: int
    page_size: int


def init_db():
    """
    Initialize database schema.

    In production this should be replaced with a proper migration tool
    (for example Alembic), but for now `create_all` keeps the service
    easy to start against an empty PostgreSQL database.
    """
    Base.metadata.create_all(bind=engine)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(title="Contacts CSV Upload API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()
    logger.info("Database initialized using URL %s", DATABASE_URL)


@app.post("/upload", response_model=UploadSummary)
async def upload_contacts(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    filename = file.filename or ""
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")

    content = (await file.read()).decode("utf-8", errors="ignore")
    reader = csv.DictReader(content.splitlines())
    if (
        not reader.fieldnames
        or "email" not in reader.fieldnames
        or "name" not in reader.fieldnames
    ):
        raise HTTPException(
            status_code=400, detail="CSV must contain 'email' and 'name' columns."
        )

    created = 0
    updated = 0
    errors: List[str] = []
    now = datetime.now(timezone.utc)

    try:
        for idx, row in enumerate(reader, start=2):  # account for header line
            raw_email = (row.get("email") or "").strip()
            raw_name = (row.get("name") or "").strip()

            try:
                contact_in = ContactIn(email=raw_email, name=raw_name)
            except Exception as exc:
                errors.append(f"Line {idx}: {exc}")
                continue

            try:
                existing: Optional[Contact] = db.execute(
                    select(Contact).where(Contact.email == contact_in.email)
                ).scalar_one_or_none()

                if existing:
                    if existing.name != contact_in.name:
                        existing.name = contact_in.name
                        existing.updated_at = now
                        updated += 1
                else:
                    db.add(
                        Contact(
                            email=contact_in.email,
                            name=contact_in.name,
                            created_at=now,
                            updated_at=now,
                        )
                    )
                    created += 1
            except SQLAlchemyError as db_exc:
                logger.exception("Database error while processing row %s", idx)
                errors.append(f"Line {idx}: database error: {db_exc}")

        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Transaction-level database error during CSV upload")
        raise HTTPException(
            status_code=500, detail="Database error while processing upload."
        )

    logger.info(
        "CSV upload processed: created=%d updated=%d errors=%d",
        created,
        updated,
        len(errors),
    )

    return UploadSummary(created=created, updated=updated, errors=errors)


@app.get("/contacts", response_model=PaginatedContacts)
def list_contacts(
    q: Optional[str] = Query(default=None, description="Search by name or email"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    offset = (page - 1) * page_size
    query = select(Contact)

    if q:
        like = f"%{q.strip()}%"
        query = query.where((Contact.email.ilike(like)) | (Contact.name.ilike(like)))

    total_raw = db.scalar(select(func.count()).select_from(query.subquery()))
    total = int(total_raw or 0)

    rows = (
        db.execute(
            query.order_by(Contact.created_at.desc(), Contact.id.desc())
            .limit(page_size)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    items = [
        ContactOut(
            id=row.id,
            email=row.email,
            name=row.name,
            created_at=(
                row.created_at.isoformat()
                if isinstance(row.created_at, datetime)
                else str(row.created_at)
            ),
            updated_at=(
                row.updated_at.isoformat()
                if isinstance(row.updated_at, datetime)
                else str(row.updated_at)
            ),
        )
        for row in rows
    ]

    logger.info(
        "Contacts listed: q=%s page=%d page_size=%d returned=%d total=%d",
        q,
        page,
        page_size,
        len(items),
        total,
    )

    return PaginatedContacts(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@app.get("/health")
def healthcheck():
    return JSONResponse({"status": "ok"})
