"""
Users API endpoints
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.core.auth import get_current_user, get_current_moderator, get_password_hash
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate, UserResponse, UserList, PasswordChange
from app.core.logging import logger

router = APIRouter()


@router.get("/", response_model=UserList)
async def get_users(
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(100, ge=1, le=1000, description="Items per page"),
    search: Optional[str] = Query(None, description="Search by name or email"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    is_moderator: Optional[bool] = Query(None, description="Filter by moderator status"),
    current_user: User = Depends(get_current_moderator),
    db: Session = Depends(get_db)
):
    """
    Get users with filtering and pagination (moderator only)
    """
    
    # Build query
    query = db.query(User)
    
    # Apply filters
    if search:
        search_term = f"%{search.lower()}%"
        query = query.filter(
            func.or_(
                func.lower(User.name).like(search_term),
                func.lower(User.email).like(search_term)
            )
        )
    
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    
    if is_moderator is not None:
        query = query.filter(User.is_moderator == is_moderator)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * per_page
    users = query.offset(offset).limit(per_page).all()
    
    # Calculate pagination info
    pages = (total + per_page - 1) // per_page
    
    return UserList(
        users=users,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages
    )


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get user by ID (users can only see their own profile, moderators can see all)
    """
    
    if current_user.id != user_id and not current_user.can_moderate():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this user"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update user information (users can only update their own profile, moderators can update all)
    """
    
    if current_user.id != user_id and not current_user.can_moderate():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this user"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Update fields
    update_data = user_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    
    try:
        db.commit()
        db.refresh(user)
        
        logger.info(f"Updated user {user_id} by user {current_user.id}")
        return user
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update user"
        )


@router.delete("/{user_id}", status_code=204)
async def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_moderator),
    db: Session = Depends(get_db)
):
    """
    Delete user (moderator only, soft delete)
    """
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    try:
        # Soft delete by deactivating
        user.is_active = False
        db.commit()
        
        logger.info(f"Deleted user {user_id} by moderator {current_user.id}")
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete user"
        )


@router.post("/{user_id}/change-password")
async def change_password(
    user_id: int,
    password_change: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Change user password (users can only change their own password)
    """
    
    if current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Can only change your own password"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Verify current password
    from app.core.auth import verify_password
    if not verify_password(password_change.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    
    try:
        # Update password
        user.hashed_password = get_password_hash(password_change.new_password)
        db.commit()
        
        logger.info(f"User {user_id} changed password")
        return {"message": "Password changed successfully"}
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to change password: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to change password"
        )


@router.get("/{user_id}/measurements")
async def get_user_measurements(
    user_id: int,
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(100, ge=1, le=1000, description="Items per page"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get measurements for a specific user
    """
    
    if current_user.id != user_id and not current_user.can_moderate():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this user's measurements"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get user's measurements
    from app.models.measurement import Measurement
    query = db.query(Measurement).filter(Measurement.user_id == user_id)
    
    total = query.count()
    offset = (page - 1) * per_page
    measurements = query.offset(offset).limit(per_page).all()
    
    pages = (total + per_page - 1) // per_page
    
    return {
        "measurements": measurements,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages
    }
