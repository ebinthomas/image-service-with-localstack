"""Image metadata model with TTL support for DynamoDB."""
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional, List
from enum import Enum
import uuid
import time


class ImageStatus(str, Enum):
    """Image upload status enumeration."""
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# TTL for pending uploads (1 hour)
PENDING_TTL_SECONDS = 3600


@dataclass
class ImageMetadata:
    """
    Image metadata model for DynamoDB storage.
    
    Attributes:
        image_id: Unique identifier for the image (UUID)
        user_id: ID of the user who uploaded the image
        filename: Original filename of the image
        content_type: MIME type of the image
        size_bytes: Size of the image in bytes
        s3_key: S3 object key where the image is stored
        tags: List of tags associated with the image
        description: Optional description of the image
        status: Upload status (PENDING, COMPLETED, FAILED)
        created_at: ISO timestamp of creation
        updated_at: ISO timestamp of last update
        ttl: Unix timestamp for DynamoDB TTL (auto-delete for PENDING records)
    """
    
    image_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    filename: str = ""
    content_type: str = ""
    size_bytes: int = 0
    s3_key: str = ""
    tags: List[str] = field(default_factory=list)
    description: Optional[str] = None
    status: ImageStatus = ImageStatus.PENDING
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    ttl: Optional[int] = None
    
    def __post_init__(self):
        """Set TTL for PENDING records automatically."""
        if self.status == ImageStatus.PENDING and self.ttl is None:
            self.ttl = int(time.time()) + PENDING_TTL_SECONDS
    
    def to_dict(self) -> dict:
        """
        Convert to dictionary for DynamoDB storage.
        
        Returns:
            Dictionary representation suitable for DynamoDB.
        """
        data = asdict(self)
        data["status"] = self.status.value if isinstance(self.status, ImageStatus) else self.status
        # Remove ttl if None (for COMPLETED records to persist)
        if data.get("ttl") is None:
            data.pop("ttl", None)
        return data
    
    @classmethod
    def from_dict(cls, data: dict) -> "ImageMetadata":
        """
        Create instance from dictionary.
        
        Args:
            data: Dictionary from DynamoDB.
            
        Returns:
            ImageMetadata instance.
        """
        # Handle status conversion
        if "status" in data and isinstance(data["status"], str):
            data = data.copy()
            data["status"] = ImageStatus(data["status"])
        
        # Filter only known fields
        valid_fields = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid_fields)
    
    def mark_completed(self, size_bytes: Optional[int] = None) -> None:
        """
        Mark upload as completed and remove TTL.
        
        Args:
            size_bytes: Optional actual file size from S3.
        """
        self.status = ImageStatus.COMPLETED
        self.ttl = None  # Remove TTL so record persists forever
        self.updated_at = datetime.now(timezone.utc).isoformat()
        if size_bytes is not None:
            self.size_bytes = size_bytes
    
    def mark_failed(self, reason: Optional[str] = None) -> None:
        """
        Mark upload as failed.
        
        Args:
            reason: Optional failure reason.
        """
        self.status = ImageStatus.FAILED
        self.updated_at = datetime.now(timezone.utc).isoformat()
        if reason:
            self.description = f"Failed: {reason}"

