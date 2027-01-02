"""
DeviceStoryComment model for device story comments
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class DeviceStoryComment(Base):
    """DeviceStoryComment model for device story comments"""
    
    __tablename__ = "device_story_comments"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Comment content
    content = Column(Text, nullable=False, comment="Comment content")
    
    # User who made the comment
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Device story this comment belongs to
    device_story_id = Column(Integer, ForeignKey("device_stories.id"), nullable=False)
    
    # Parent comment for threaded comments
    parent_comment_id = Column(Integer, ForeignKey("device_story_comments.id"), comment="Parent comment ID")
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="device_story_comments")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_device_story_comments_user_id', 'user_id'),
        Index('idx_device_story_comments_device_story_id', 'device_story_id'),
        Index('idx_device_story_comments_created_at', 'created_at'),
    )
    
    def __repr__(self):
        return f"<DeviceStoryComment(id={self.id}, user_id={self.user_id}, device_story_id={self.device_story_id})>"
