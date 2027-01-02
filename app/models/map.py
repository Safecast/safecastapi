"""
Map model for user-created maps
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Index, Float
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Map(Base):
    """Map model for user-created maps"""
    
    __tablename__ = "maps"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Map information
    name = Column(String(255), nullable=False, comment="Map name")
    description = Column(Text, comment="Map description")
    map_type = Column(String(50), default="custom", comment="Map type")
    
    # Map configuration
    center_lat = Column(Float, comment="Map center latitude")
    center_lng = Column(Float, comment="Map center longitude")
    zoom_level = Column(Integer, default=10, comment="Default zoom level")
    
    # Map data
    map_data = Column(Text, comment="Map configuration data (JSON)")
    
    # User who created the map
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="maps")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_maps_user_id', 'user_id'),
        Index('idx_maps_created_at', 'created_at'),
    )
    
    def __repr__(self):
        return f"<Map(id={self.id}, name='{self.name}', user_id={self.user_id})>"
