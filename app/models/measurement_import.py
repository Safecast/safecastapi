"""
MeasurementImport model for batch data imports
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class MeasurementImport(Base):
    """MeasurementImport model for batch data imports"""
    
    __tablename__ = "measurement_imports"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Import metadata
    name = Column(String(255), comment="Import name/description")
    source = Column(String(255), comment="Data source (file, API, etc.)")
    import_type = Column(String(50), comment="Import type (manual, automated, etc.)")
    
    # Status tracking
    status = Column(String(50), default="pending", comment="Import status")
    total_records = Column(Integer, default=0, comment="Total records to import")
    processed_records = Column(Integer, default=0, comment="Records processed so far")
    failed_records = Column(Integer, default=0, comment="Records that failed to import")
    
    # File information
    filename = Column(String(255), comment="Original filename if applicable")
    file_size = Column(Integer, comment="File size in bytes")
    checksum = Column(String(64), comment="File checksum")
    
    # Processing information
    started_at = Column(DateTime, comment="When processing started")
    completed_at = Column(DateTime, comment="When processing completed")
    error_message = Column(Text, comment="Error message if import failed")
    
    # User who initiated the import
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="measurement_imports")
    measurements = relationship("Measurement", back_populates="measurement_import")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_measurement_imports_status', 'status'),
        Index('idx_measurement_imports_user_id', 'user_id'),
        Index('idx_measurement_imports_created_at', 'created_at'),
    )
    
    def __repr__(self):
        return f"<MeasurementImport(id={self.id}, name='{self.name}', status='{self.status}')>"
    
    @property
    def is_completed(self) -> bool:
        """Check if import is completed"""
        return self.status in ["completed", "failed"]
    
    @property
    def success_rate(self) -> float:
        """Calculate import success rate"""
        if self.total_records == 0:
            return 0.0
        return (self.processed_records - self.failed_records) / self.total_records * 100
