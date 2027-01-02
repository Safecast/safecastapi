"""
User model for authentication and profile management
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class User(Base):
    """User model for authentication and profiles"""
    
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Authentication
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    
    # Profile information
    name = Column(String(255), nullable=False)
    time_zone = Column(String(50), default="UTC")
    default_locale = Column(String(10), default="en-US")
    
    # Account status
    is_active = Column(Boolean, default=True)
    is_confirmed = Column(Boolean, default=False)
    is_moderator = Column(Boolean, default=False)
    
    # Confirmation tokens
    confirmation_token = Column(String(255))
    confirmed_at = Column(DateTime)
    confirmation_sent_at = Column(DateTime)
    
    # Password reset
    reset_password_token = Column(String(255))
    reset_password_sent_at = Column(DateTime)
    
    # Session tracking
    sign_in_count = Column(Integer, default=0)
    current_sign_in_at = Column(DateTime)
    last_sign_in_at = Column(DateTime)
    current_sign_in_ip = Column(String(45))  # IPv6 compatible
    last_sign_in_ip = Column(String(45))
    
    # Authentication token (legacy compatibility)
    authentication_token = Column(String(255))
    authentication_token_created_at = Column(DateTime)
    
    # Remember me
    remember_created_at = Column(DateTime)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    measurements = relationship("Measurement", back_populates="user")
    bgeigie_imports = relationship("BGeigieImport", back_populates="user")
    maps = relationship("Map", back_populates="user")
    device_story_comments = relationship("DeviceStoryComment", back_populates="user")
    
    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}', name='{self.name}')>"
    
    @property
    def measurements_count(self) -> int:
        """Get count of user's measurements"""
        return len(self.measurements) if self.measurements else 0
    
    @property
    def is_authenticated(self) -> bool:
        """Check if user is authenticated"""
        return self.is_active and self.is_confirmed
    
    def can_moderate(self) -> bool:
        """Check if user has moderation privileges"""
        return self.is_moderator and self.is_active
