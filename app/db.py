import os
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# 1. Securely load the database URL from environment variables.
# If not found (e.g., running locally without setting it), it falls back to local SQLite.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///floodwatch.db")

# 2. Configure the engine based on the database type.
if DATABASE_URL.startswith("sqlite"):
    # SQLite specific settings for local development
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    # Postgres/Neon specific settings for production
    # pool_pre_ping=True is crucial: it reconnects automatically if the free-tier DB "sleeps"
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class Farmer(Base):
    __tablename__ = "farmers"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=True)
    language = Column(String, nullable=False, default="ny")   # 'en' or 'ny'
    catchment_id = Column(String, nullable=False)
    crops = Column(String, nullable=True)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False,
                        default=lambda: datetime.now(timezone.utc))


def init_db():
    """Create tables in the database if they don't exist yet."""
    Base.metadata.create_all(bind=engine)


def normalize_phone(raw: str) -> str:
    """Normalize Malawian numbers to +265XXXXXXXXX."""
    p = "".join(ch for ch in raw if ch.isdigit() or ch == "+")
    digits = p.replace("+", "")
    if digits.startswith("265"):
        return "+" + digits
    if digits.startswith("0"):
        return "+265" + digits[1:]
    if len(digits) == 9:
        return "+265" + digits
    return "+" + digits if digits else raw


def valid_phone(phone: str) -> bool:
    return phone.startswith("+265") and len(phone) == 13 and phone[1:].isdigit()