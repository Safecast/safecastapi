"""
Measurement model for radiation data
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import Column, Integer, Float, String, DateTime, Text, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.core.database import Base


class Measurement(Base):
    """Measurement model for radiation data"""
    
    __tablename__ = "measurements"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Core measurement data
    value = Column(Float, nullable=False, comment="Radiation measurement value")
    unit = Column(String(50), nullable=False, comment="Measurement unit (cpm, μSv/h, etc.)")
    
    # Location data
    latitude = Column(Float, nullable=False, comment="GPS latitude")
    longitude = Column(Float, nullable=False, comment="GPS longitude")
    altitude = Column(Float, comment="GPS altitude in meters")
    location_name = Column(String(255), comment="Human-readable location name")
    
    # Spatial data (PostGIS-style)
    location_geom = Column(Text, comment="WKT geometry representation")
    
    # Metadata
    captured_at = Column(DateTime, nullable=False, comment="When measurement was taken")
    height = Column(Integer, comment="Height above ground in cm")
    surface = Column(String(255), comment="Surface type (ground, air, water)")
    radiation = Column(String(255), comment="Radiation type")
    
    # Device and sensor information
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    sensor_id = Column(Integer, comment="Sensor identifier")
    channel_id = Column(Integer, comment="Channel identifier")
    station_id = Column(Integer, comment="Station identifier")
    
    # User and import information
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    measurement_import_id = Column(Integer, ForeignKey("measurement_imports.id"))
    
    # Revision tracking
    original_id = Column(Integer, comment="ID of original measurement if this is a revision")
    replaced_by = Column(Integer, comment="ID of measurement that replaced this one")
    updated_by = Column(Integer, ForeignKey("users.id"), comment="User who last updated")
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    expired_at = Column(DateTime, comment="When this measurement expires")
    
    # Data integrity
    md5sum = Column(String(32), unique=True, comment="MD5 hash for deduplication")
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id], back_populates="measurements")
    device = relationship("Device", back_populates="measurements")
    measurement_import = relationship("MeasurementImport", back_populates="measurements")
    last_updater = relationship("User", foreign_keys=[updated_by])
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_measurements_location', 'latitude', 'longitude'),
        Index('idx_measurements_captured_at', 'captured_at'),
        Index('idx_measurements_device_id', 'device_id'),
        Index('idx_measurements_user_id', 'user_id'),
        Index('idx_measurements_unit', 'unit'),
        Index('idx_measurements_md5sum', 'md5sum'),
    )
    
    def __repr__(self):
        return f"<Measurement(id={self.id}, value={self.value} {self.unit}, lat={self.latitude}, lng={self.longitude})>"
    
    @property
    def location_wkt(self) -> str:
        """Get location as WKT string"""
        return f"POINT({self.longitude} {self.latitude})"
    
    def set_location_from_wkt(self, wkt: str):
        """Set location from WKT string"""
        if wkt.startswith("POINT("):
            coords = wkt[6:-1].split()
            self.longitude = float(coords[0])
            self.latitude = float(coords[1])
            self.location_geom = wkt
