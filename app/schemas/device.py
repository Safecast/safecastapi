"""
Pydantic schemas for device data validation
"""

from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, validator
from datetime import datetime


class DeviceBase(BaseModel):
    """Base device schema"""
    
    manufacturer: str = Field(..., min_length=1, max_length=255, description="Device manufacturer")
    model: str = Field(..., min_length=1, max_length=255, description="Device model")
    sensor: str = Field(..., min_length=1, max_length=255, description="Sensor type")
    
    # Optional metadata
    serial_number: Optional[str] = Field(None, max_length=255, description="Device serial number")
    firmware_version: Optional[str] = Field(None, max_length=100, description="Firmware version")
    calibration_date: Optional[datetime] = Field(None, description="Last calibration date")
    calibration_factor: Optional[str] = Field(None, description="Calibration factor or coefficients")
    
    # Device capabilities
    measurement_units: Optional[str] = Field(None, description="Supported measurement units (JSON)")
    detection_range: Optional[str] = Field(None, description="Detection range (JSON)")
    accuracy: Optional[str] = Field(None, max_length=255, description="Measurement accuracy")
    
    # Device status
    is_active: str = Field("active", description="Device status")


class DeviceCreate(DeviceBase):
    """Schema for creating a new device"""
    
    @validator('is_active')
    def validate_status(cls, v):
        valid_statuses = ['active', 'inactive', 'maintenance', 'retired']
        if v not in valid_statuses:
            raise ValueError(f'Status must be one of: {", ".join(valid_statuses)}')
        return v


class DeviceUpdate(BaseModel):
    """Schema for updating device information"""
    
    manufacturer: Optional[str] = Field(None, min_length=1, max_length=255)
    model: Optional[str] = Field(None, min_length=1, max_length=255)
    sensor: Optional[str] = Field(None, min_length=1, max_length=255)
    serial_number: Optional[str] = Field(None, max_length=255)
    firmware_version: Optional[str] = Field(None, max_length=100)
    calibration_date: Optional[datetime] = None
    calibration_factor: Optional[str] = None
    measurement_units: Optional[str] = None
    detection_range: Optional[str] = None
    accuracy: Optional[str] = Field(None, max_length=255)
    is_active: Optional[str] = None
    
    @validator('is_active')
    def validate_status(cls, v):
        if v is not None:
            valid_statuses = ['active', 'inactive', 'maintenance', 'retired']
            if v not in valid_statuses:
                raise ValueError(f'Status must be one of: {", ".join(valid_statuses)}')
        return v


class DeviceResponse(DeviceBase):
    """Schema for device response"""
    
    id: int
    measurements_count: int
    last_seen: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    # Computed fields
    identifier: str
    
    class Config:
        from_attributes = True


class DeviceList(BaseModel):
    """Schema for device list response"""
    
    devices: list[DeviceResponse]
    total: int
    page: int
    per_page: int
    pages: int


class DeviceStats(BaseModel):
    """Schema for device statistics"""
    
    total_devices: int
    active_devices: int
    inactive_devices: int
    manufacturers: list[Dict[str, Any]]
    sensors: list[Dict[str, Any]]
