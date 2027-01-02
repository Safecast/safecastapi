"""
Pydantic schemas for measurement data validation
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, validator
from decimal import Decimal


class MeasurementBase(BaseModel):
    """Base measurement schema"""
    
    value: float = Field(..., gt=0, description="Radiation measurement value")
    unit: str = Field(..., min_length=1, max_length=50, description="Measurement unit")
    
    # Location
    latitude: float = Field(..., ge=-90, le=90, description="GPS latitude")
    longitude: float = Field(..., ge=-180, le=180, description="GPS longitude")
    altitude: Optional[float] = Field(None, description="GPS altitude in meters")
    location_name: Optional[str] = Field(None, max_length=255, description="Location name")
    
    # Metadata
    captured_at: datetime = Field(..., description="When measurement was taken")
    height: Optional[int] = Field(None, ge=0, description="Height above ground in cm")
    surface: Optional[str] = Field(None, max_length=255, description="Surface type")
    radiation: Optional[str] = Field(None, max_length=255, description="Radiation type")
    
    # Device and sensor
    device_id: int = Field(..., gt=0, description="Device ID")
    sensor_id: Optional[int] = Field(None, description="Sensor identifier")
    channel_id: Optional[int] = Field(None, description="Channel identifier")
    station_id: Optional[int] = Field(None, description="Station identifier")
    
    @validator('unit')
    def validate_unit(cls, v):
        """Validate measurement unit"""
        valid_units = ['cpm', 'μSv/h', 'mSv/h', 'nSv/h', 'counts', 'Bq/m³']
        if v not in valid_units:
            raise ValueError(f'Unit must be one of: {", ".join(valid_units)}')
        return v
    
    @validator('captured_at')
    def validate_captured_at(cls, v):
        """Validate captured_at is not in the future"""
        if v > datetime.utcnow():
            raise ValueError('captured_at cannot be in the future')
        return v


class MeasurementCreate(MeasurementBase):
    """Schema for creating a new measurement"""
    
    user_id: int = Field(..., gt=0, description="User ID")
    measurement_import_id: Optional[int] = Field(None, description="Import batch ID")


class MeasurementUpdate(BaseModel):
    """Schema for updating a measurement"""
    
    value: Optional[float] = Field(None, gt=0)
    unit: Optional[str] = Field(None, min_length=1, max_length=50)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    altitude: Optional[float] = None
    location_name: Optional[str] = Field(None, max_length=255)
    captured_at: Optional[datetime] = None
    height: Optional[int] = Field(None, ge=0)
    surface: Optional[str] = Field(None, max_length=255)
    radiation: Optional[str] = Field(None, max_length=255)
    sensor_id: Optional[int] = None
    channel_id: Optional[int] = None
    station_id: Optional[int] = None


class MeasurementResponse(MeasurementBase):
    """Schema for measurement response"""
    
    id: int
    user_id: int
    measurement_import_id: Optional[int]
    original_id: Optional[int]
    replaced_by: Optional[int]
    updated_by: Optional[int]
    created_at: datetime
    updated_at: datetime
    expired_at: Optional[datetime]
    md5sum: str
    
    # Computed fields
    location_wkt: str
    
    class Config:
        from_attributes = True


class MeasurementList(BaseModel):
    """Schema for measurement list response"""
    
    measurements: List[MeasurementResponse]
    total: int
    page: int
    per_page: int
    pages: int


class MeasurementQuery(BaseModel):
    """Schema for measurement query parameters"""
    
    # Pagination
    page: int = Field(1, ge=1, description="Page number")
    per_page: int = Field(100, ge=1, le=1000, description="Items per page")
    
    # Spatial filtering
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    distance: Optional[float] = Field(None, gt=0, description="Distance in meters")
    
    # Data filtering
    unit: Optional[str] = Field(None, description="Filter by unit")
    device_id: Optional[int] = Field(None, gt=0)
    user_id: Optional[int] = Field(None, gt=0)
    measurement_import_id: Optional[int] = Field(None, gt=0)
    
    # Time filtering
    captured_after: Optional[datetime] = None
    captured_before: Optional[datetime] = None
    since: Optional[datetime] = None
    until: Optional[datetime] = None
    
    # Sorting
    order: Optional[str] = Field(None, description="Sort order (asc/desc)")
    sort_by: Optional[str] = Field("captured_at", description="Sort field")
    
    # Legacy compatibility
    original_id: Optional[int] = Field(None, description="Original measurement ID")
    limit: Optional[int] = Field(None, ge=1, le=1000, description="Limit results")
    
    @validator('captured_before')
    def validate_captured_before(cls, v, values):
        """Validate captured_before is after captured_after"""
        if v and 'captured_after' in values and values['captured_after']:
            if v <= values['captured_after']:
                raise ValueError('captured_before must be after captured_after')
        return v
