"""
Devices API endpoints
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.core.auth import get_current_user, get_current_moderator
from app.models.device import Device
from app.schemas.device import DeviceCreate, DeviceUpdate, DeviceResponse, DeviceList
from app.core.logging import logger

router = APIRouter()


@router.get("/", response_model=DeviceList)
async def get_devices(
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(100, ge=1, le=1000, description="Items per page"),
    search: Optional[str] = Query(None, description="Search by manufacturer, model, or sensor"),
    manufacturer: Optional[str] = Query(None, description="Filter by manufacturer"),
    model: Optional[str] = Query(None, description="Filter by model"),
    sensor: Optional[str] = Query(None, description="Filter by sensor"),
    is_active: Optional[str] = Query(None, description="Filter by active status"),
    db: Session = Depends(get_db)
):
    """
    Get devices with filtering and pagination
    """
    
    # Build query
    query = db.query(Device)
    
    # Apply filters
    if search:
        search_term = f"%{search.lower()}%"
        query = query.filter(
            func.or_(
                func.lower(Device.manufacturer).like(search_term),
                func.lower(Device.model).like(search_term),
                func.lower(Device.sensor).like(search_term)
            )
        )
    
    if manufacturer:
        query = query.filter(func.lower(Device.manufacturer) == manufacturer.lower())
    
    if model:
        query = query.filter(func.lower(Device.model) == model.lower())
    
    if sensor:
        query = query.filter(func.lower(Device.sensor) == sensor.lower())
    
    if is_active:
        query = query.filter(Device.is_active == is_active)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * per_page
    devices = query.offset(offset).limit(per_page).all()
    
    # Calculate pagination info
    pages = (total + per_page - 1) // per_page
    
    return DeviceList(
        devices=devices,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages
    )


@router.get("/{device_id}", response_model=DeviceResponse)
async def get_device(
    device_id: int,
    db: Session = Depends(get_db)
):
    """Get device by ID"""
    
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    return device


@router.post("/", response_model=DeviceResponse, status_code=201)
async def create_device(
    device: DeviceCreate,
    current_user: User = Depends(get_current_moderator),
    db: Session = Depends(get_db)
):
    """Create a new device (moderator only)"""
    
    # Check if device already exists
    existing_device = db.query(Device).filter(
        Device.manufacturer == device.manufacturer,
        Device.model == device.model,
        Device.sensor == device.sensor
    ).first()
    
    if existing_device:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Device with this manufacturer, model, and sensor already exists"
        )
    
    # Create device
    db_device = Device(**device.dict())
    
    try:
        db.add(db_device)
        db.commit()
        db.refresh(db_device)
        
        logger.info(f"Created device {db_device.id} by moderator {current_user.id}")
        return db_device
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create device: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create device"
        )


@router.put("/{device_id}", response_model=DeviceResponse)
async def update_device(
    device_id: int,
    device_update: DeviceUpdate,
    current_user: User = Depends(get_current_moderator),
    db: Session = Depends(get_db)
):
    """Update device information (moderator only)"""
    
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    # Update fields
    update_data = device_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(device, field, value)
    
    try:
        db.commit()
        db.refresh(device)
        
        logger.info(f"Updated device {device_id} by moderator {current_user.id}")
        return device
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update device: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update device"
        )


@router.delete("/{device_id}", status_code=204)
async def delete_device(
    device_id: int,
    current_user: User = Depends(get_current_moderator),
    db: Session = Depends(get_db)
):
    """Delete device (moderator only, soft delete)"""
    
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    # Check if device has measurements
    if device.measurements_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete device with existing measurements"
        )
    
    try:
        # Soft delete by deactivating
        device.is_active = "inactive"
        db.commit()
        
        logger.info(f"Deleted device {device_id} by moderator {current_user.id}")
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete device: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete device"
        )


@router.get("/{device_id}/measurements")
async def get_device_measurements(
    device_id: int,
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(100, ge=1, le=1000, description="Items per page"),
    db: Session = Depends(get_db)
):
    """Get measurements for a specific device"""
    
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    # Get device's measurements
    from app.models.measurement import Measurement
    query = db.query(Measurement).filter(Measurement.device_id == device_id)
    
    total = query.count()
    offset = (page - 1) * per_page
    measurements = query.offset(offset).limit(per_page).all()
    
    pages = (total + per_page - 1) // per_page
    
    return {
        "device": DeviceResponse.from_orm(device),
        "measurements": measurements,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages
    }


@router.get("/stats/summary")
async def get_device_stats(
    db: Session = Depends(get_db)
):
    """Get device statistics summary"""
    
    # Total devices
    total_devices = db.query(Device).count()
    
    # Active devices
    active_devices = db.query(Device).filter(Device.is_active == "active").count()
    
    # Devices by manufacturer
    manufacturers = db.query(
        Device.manufacturer,
        func.count(Device.id).label('count')
    ).group_by(Device.manufacturer).all()
    
    # Devices by sensor type
    sensors = db.query(
        Device.sensor,
        func.count(Device.id).label('count')
    ).group_by(Device.sensor).all()
    
    return {
        "total_devices": total_devices,
        "active_devices": active_devices,
        "inactive_devices": total_devices - active_devices,
        "manufacturers": [{"name": m.manufacturer, "count": m.count} for m in manufacturers],
        "sensors": [{"name": s.sensor, "count": s.count} for s in sensors]
    }
