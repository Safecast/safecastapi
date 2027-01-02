"""
Measurements API endpoints
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.measurement import Measurement
from app.models.user import User
from app.schemas.measurement import (
    MeasurementCreate, 
    MeasurementUpdate, 
    MeasurementResponse, 
    MeasurementList,
    MeasurementQuery
)
from app.core.logging import logger

router = APIRouter()


@router.get("/", response_model=MeasurementList)
async def get_measurements(
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(100, ge=1, le=1000, description="Items per page"),
    latitude: Optional[float] = Query(None, ge=-90, le=90),
    longitude: Optional[float] = Query(None, ge=-180, le=180),
    distance: Optional[float] = Query(None, gt=0, description="Distance in meters"),
    unit: Optional[str] = Query(None, description="Filter by unit"),
    device_id: Optional[int] = Query(None, gt=0),
    user_id: Optional[int] = Query(None, gt=0),
    measurement_import_id: Optional[int] = Query(None, gt=0),
    captured_after: Optional[str] = Query(None, description="ISO datetime string"),
    captured_before: Optional[str] = Query(None, description="ISO datetime string"),
    order: Optional[str] = Query("desc", description="Sort order (asc/desc)"),
    sort_by: Optional[str] = Query("captured_at", description="Sort field"),
    db: Session = Depends(get_db)
):
    """
    Get measurements with filtering and pagination.
    
    Supports spatial queries, time filtering, and various data filters.
    """
    
    # Build query
    query = db.query(Measurement)
    
    # Apply filters
    if latitude is not None and longitude is not None and distance is not None:
        # Spatial filtering using DuckDB spatial functions
        point_wkt = f"POINT({longitude} {latitude})"
        query = query.filter(
            func.ST_DWithin(
                func.ST_GeomFromText(Measurement.location_geom, 4326),
                func.ST_GeomFromText(point_wkt, 4326),
                distance
            )
        )
    
    if unit:
        query = query.filter(Measurement.unit == unit)
    
    if device_id:
        query = query.filter(Measurement.device_id == device_id)
    
    if user_id:
        query = query.filter(Measurement.user_id == user_id)
    
    if measurement_import_id:
        query = query.filter(Measurement.measurement_import_id == measurement_import_id)
    
    if captured_after:
        from datetime import datetime
        try:
            after_dt = datetime.fromisoformat(captured_after.replace('Z', '+00:00'))
            query = query.filter(Measurement.captured_at > after_dt)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid captured_after format")
    
    if captured_before:
        from datetime import datetime
        try:
            before_dt = datetime.fromisoformat(captured_before.replace('Z', '+00:00'))
            query = query.filter(Measurement.captured_at < before_dt)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid captured_before format")
    
    # Apply sorting
    sort_field = getattr(Measurement, sort_by, Measurement.captured_at)
    if order.lower() == "desc":
        query = query.order_by(sort_field.desc())
    else:
        query = query.order_by(sort_field.asc())
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * per_page
    measurements = query.offset(offset).limit(per_page).all()
    
    # Calculate pagination info
    pages = (total + per_page - 1) // per_page
    
    return MeasurementList(
        measurements=measurements,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages
    )


@router.get("/{measurement_id}", response_model=MeasurementResponse)
async def get_measurement(
    measurement_id: int,
    db: Session = Depends(get_db)
):
    """Get a specific measurement by ID"""
    
    measurement = db.query(Measurement).filter(Measurement.id == measurement_id).first()
    if not measurement:
        raise HTTPException(status_code=404, detail="Measurement not found")
    
    return measurement


@router.post("/", response_model=MeasurementResponse, status_code=201)
async def create_measurement(
    measurement: MeasurementCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new measurement"""
    
    # Verify user can create measurements
    if current_user.id != measurement.user_id and not current_user.can_moderate():
        raise HTTPException(status_code=403, detail="Not authorized to create measurements for this user")
    
    # Create measurement
    db_measurement = Measurement(**measurement.dict())
    
    # Set location geometry
    db_measurement.set_location_from_wkt(db_measurement.location_wkt)
    
    # Generate MD5 hash for deduplication
    import hashlib
    hash_string = f"{measurement.value}{measurement.latitude}{measurement.longitude}{measurement.captured_at}"
    db_measurement.md5sum = hashlib.md5(hash_string.encode()).hexdigest()
    
    # Set original ID for revision tracking
    db_measurement.original_id = None  # Will be set after save
    
    try:
        db.add(db_measurement)
        db.commit()
        db.refresh(db_measurement)
        
        # Set original ID to self for new measurements
        db_measurement.original_id = db_measurement.id
        db.commit()
        
        logger.info(f"Created measurement {db_measurement.id} for user {current_user.id}")
        return db_measurement
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create measurement: {e}")
        raise HTTPException(status_code=500, detail="Failed to create measurement")


@router.put("/{measurement_id}", response_model=MeasurementResponse)
async def update_measurement(
    measurement_id: int,
    measurement_update: MeasurementUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a measurement (creates a new revision)"""
    
    # Get existing measurement
    existing = db.query(Measurement).filter(Measurement.id == measurement_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Measurement not found")
    
    # Check permissions
    if current_user.id != existing.user_id and not current_user.can_moderate():
        raise HTTPException(status_code=403, detail="Not authorized to update this measurement")
    
    # Create new revision
    new_measurement = Measurement(**existing.__dict__)
    new_measurement.id = None  # New ID will be assigned
    new_measurement.original_id = existing.original_id or existing.id
    new_measurement.replaced_by = None
    new_measurement.updated_by = current_user.id
    
    # Update fields
    update_data = measurement_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(new_measurement, field, value)
    
    # Update location geometry if coordinates changed
    if 'latitude' in update_data or 'longitude' in update_data:
        new_measurement.set_location_from_wkt(new_measurement.location_wkt)
    
    # Generate new MD5 hash
    import hashlib
    hash_string = f"{new_measurement.value}{new_measurement.latitude}{new_measurement.longitude}{new_measurement.captured_at}"
    new_measurement.md5sum = hashlib.md5(hash_string.encode()).hexdigest()
    
    try:
        # Mark old measurement as replaced
        existing.replaced_by = None  # Will be set after save
        
        # Save new measurement
        db.add(new_measurement)
        db.commit()
        db.refresh(new_measurement)
        
        # Update old measurement
        existing.replaced_by = new_measurement.id
        db.commit()
        
        logger.info(f"Updated measurement {measurement_id} -> {new_measurement.id} by user {current_user.id}")
        return new_measurement
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update measurement: {e}")
        raise HTTPException(status_code=500, detail="Failed to update measurement")


@router.delete("/{measurement_id}", status_code=204)
async def delete_measurement(
    measurement_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a measurement (soft delete by marking as expired)"""
    
    measurement = db.query(Measurement).filter(Measurement.id == measurement_id).first()
    if not measurement:
        raise HTTPException(status_code=404, detail="Measurement not found")
    
    # Check permissions
    if current_user.id != measurement.user_id and not current_user.can_moderate():
        raise HTTPException(status_code=403, detail="Not authorized to delete this measurement")
    
    try:
        # Soft delete by setting expiration
        from datetime import datetime, timedelta
        measurement.expired_at = datetime.utcnow()
        measurement.updated_by = current_user.id
        db.commit()
        
        logger.info(f"Deleted measurement {measurement_id} by user {current_user.id}")
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete measurement: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete measurement")


@router.get("/count")
async def get_measurement_count(
    db: Session = Depends(get_db)
):
    """Get total count of measurements"""
    
    count = db.query(Measurement).count()
    return {"count": count}
