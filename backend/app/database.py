from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.models.models import Base
from app.config import settings
import logging

# Configure logging for database operations
logger = logging.getLogger(__name__)

# Create database engine (with connection health checks)
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,  # Ensures stale connections are reconnected automatically
    future=True  
)

# SessionLocal factory for database sessions
SessionLocal: sessionmaker = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=Session
)

def init_db() -> None:
    """
    Initialize database tables at application startup.
    """
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables initialized successfully.")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        raise

def get_db():
    """
    FastAPI dependency for creating and cleaning up database sessions.

    Yields:
        Session: SQLAlchemy database session.
    """
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()