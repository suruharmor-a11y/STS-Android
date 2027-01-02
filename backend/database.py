import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "")
ENVIRONMENT = os.getenv("STS_ENVIRONMENT", "development")

if ENVIRONMENT == "production":
    if not DATABASE_URL.startswith("postgresql+psycopg://"):
        raise RuntimeError("Production requires DATABASE_URL using postgresql+psycopg")
    if "sslmode=require" not in DATABASE_URL and "sslmode=verify-full" not in DATABASE_URL:
        raise RuntimeError("Production PostgreSQL connection must require TLS (sslmode=require or verify-full)")

engine = create_engine(
    DATABASE_URL or "sqlite:///./sts-dev.sqlite3",
    pool_pre_ping=True,
    pool_recycle=300,
    pool_size=5,
    max_overflow=5,
    connect_args={"check_same_thread": False} if (DATABASE_URL or "").startswith("sqlite") or not DATABASE_URL else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
