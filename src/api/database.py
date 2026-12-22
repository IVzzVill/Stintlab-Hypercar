"""Database configuration and transaction management."""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

class Base(DeclarativeBase):
    """Declarative model base."""

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./stintlab.db")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

def get_session():
    """Yield a request-scoped database session."""
    with SessionLocal() as session:
        yield session
