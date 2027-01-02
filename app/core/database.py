"""
Database configuration and connection setup for DuckDB
"""

import os
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.logging import logger

# Create SQLAlchemy engine for DuckDB
engine = create_engine(
    f"duckdb:///{settings.DATABASE_PATH}",
    poolclass=StaticPool,
    connect_args={
        "check_same_thread": False,
        "config": {
            "memory_limit": "1GB",
            "threads": 4,
        }
    }
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def init_db():
    """Initialize database tables and extensions"""
    try:
        # Create database directory if it doesn't exist
        os.makedirs(os.path.dirname(settings.DATABASE_PATH), exist_ok=True)
        
        # Create tables
        Base.metadata.create_all(bind=engine)
        
        # Initialize DuckDB with spatial extensions
        with engine.connect() as conn:
            # Enable spatial extensions
            conn.execute(text("INSTALL spatial"))
            conn.execute(text("LOAD spatial"))
            
            # Create spatial functions
            conn.execute(text("""
                CREATE OR REPLACE FUNCTION ST_GeomFromText(wkt TEXT, srid INTEGER DEFAULT 4326)
                RETURNS GEOMETRY AS $$
                    SELECT ST_GeomFromText(wkt, srid)
                $$;
            """))
            
            conn.execute(text("""
                CREATE OR REPLACE FUNCTION ST_AsText(geom GEOMETRY)
                RETURNS TEXT AS $$
                    SELECT ST_AsText(geom)
                $$;
            """))
            
            conn.execute(text("""
                CREATE OR REPLACE FUNCTION ST_DWithin(geom1 GEOMETRY, geom2 GEOMETRY, distance DOUBLE)
                RETURNS BOOLEAN AS $$
                    SELECT ST_DWithin(geom1, geom2, distance)
                $$;
            """))
            
            conn.commit()
        
        logger.info("Database initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise


def close_db():
    """Close database connections"""
    engine.dispose()
    logger.info("Database connections closed")
