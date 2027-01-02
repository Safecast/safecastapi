"""
Pydantic schemas for user data validation
"""

from typing import Optional
from pydantic import BaseModel, Field, EmailStr, validator
from datetime import datetime


class UserBase(BaseModel):
    """Base user schema"""
    
    email: EmailStr = Field(..., description="User email address")
    name: str = Field(..., min_length=1, max_length=255, description="User's full name")
    time_zone: Optional[str] = Field("UTC", description="User's timezone")
    default_locale: Optional[str] = Field("en-US", description="User's preferred locale")


class UserCreate(UserBase):
    """Schema for creating a new user"""
    
    password: str = Field(..., min_length=8, description="User password (min 8 characters)")
    password_confirm: str = Field(..., description="Password confirmation")
    
    @validator('password_confirm')
    def passwords_match(cls, v, values):
        if 'password' in values and v != values['password']:
            raise ValueError('Passwords do not match')
        return v


class UserUpdate(BaseModel):
    """Schema for updating user information"""
    
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    time_zone: Optional[str] = None
    default_locale: Optional[str] = None
    is_active: Optional[bool] = None
    is_moderator: Optional[bool] = None


class UserResponse(UserBase):
    """Schema for user response"""
    
    id: int
    is_active: bool
    is_confirmed: bool
    is_moderator: bool
    measurements_count: int
    sign_in_count: int
    current_sign_in_at: Optional[datetime]
    last_sign_in_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class UserList(BaseModel):
    """Schema for user list response"""
    
    users: list[UserResponse]
    total: int
    page: int
    per_page: int
    pages: int


class Token(BaseModel):
    """Schema for authentication token response"""
    
    access_token: str
    token_type: str
    user: UserResponse


class PasswordChange(BaseModel):
    """Schema for password change"""
    
    current_password: str = Field(..., description="Current password")
    new_password: str = Field(..., min_length=8, description="New password (min 8 characters)")
    new_password_confirm: str = Field(..., description="New password confirmation")
    
    @validator('new_password_confirm')
    def passwords_match(cls, v, values):
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v


class PasswordReset(BaseModel):
    """Schema for password reset request"""
    
    email: EmailStr = Field(..., description="User email address")


class PasswordResetConfirm(BaseModel):
    """Schema for password reset confirmation"""
    
    token: str = Field(..., description="Password reset token")
    new_password: str = Field(..., min_length=8, description="New password (min 8 characters)")
    new_password_confirm: str = Field(..., description="New password confirmation")
    
    @validator('new_password_confirm')
    def passwords_match(cls, v, values):
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v
