"""
Device model for measurement devices
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Device(Base):
    """Device model for measurement devices"""
    
    __tablename__ = "devices"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Device identification
    manufacturer = Column(String(255), nullable=False, comment="Device manufacturer")
    model = Column(String(255), nullable=False, comment="Device model")
    sensor = Column(String(255), nullable=False, comment="Sensor type")
    
    # Device metadata
    serial_number = Column(String(255), comment="Device serial number")
    firmware_version = Column(String(100), comment="Firmware version")
    calibration_date = Column(DateTime, comment="Last calibration date")
    calibration_factor = Column(Text, comment="Calibration factor or coefficients")
    
    # Device capabilities
    measurement_units = Column(Text, comment="Supported measurement units (JSON)")
    detection_range = Column(Text, comment="Detection range (JSON)")
    accuracy = Column(String(255), comment="Measurement accuracy")
    
    # Device status
    is_active = Column(String(10), default="active", comment="Device status")
    last_seen = Column(DateTime, comment="Last time device was used")
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    measurements = relationship("Measurement", back_populates="device")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_devices_manufacturer_model', 'manufacturer', 'model'),
        Index('idx_devices_sensor', 'sensor'),
        Index('idx_devices_serial', 'serial_number'),
    )
    
    def __repr__(self):
        return f"<Device(id={self.id}, manufacturer='{self.manufacturer}', model='{self.model}', sensor='{self.sensor}')>"
    
    @property
    def identifier(self) -> str:
        """Get device identifier string"""
        return f"{self.manufacturer} - {self.model} ({self.sensor})"
    
    @property
    def measurements_count(self) -> int:
        """Get count of device's measurements"""
        return len(self.measurements) if self.measurements else 0
    
    @property
    def is_operational(self) -> bool:
        """Check if device is operational"""
        return self.is_active == "active"
    
    def get_calibration_info(self) -> dict:
        """Get calibration information"""
        return {
            "calibration_date": self.calibration_date,
            "calibration_factor": self.calibration_factor,
            "accuracy": self.accuracy
        }
