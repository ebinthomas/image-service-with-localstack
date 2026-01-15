"""Unit tests for data models."""
import time
import pytest
from src.models.image import ImageMetadata, ImageStatus, PENDING_TTL_SECONDS


class TestImageMetadata:
    """Test cases for ImageMetadata model."""
    
    def test_create_metadata_default_values(self):
        """Test creating metadata with default values."""
        metadata = ImageMetadata()
        
        assert metadata.image_id is not None
        assert len(metadata.image_id) == 36  # UUID format
        assert metadata.user_id == ""
        assert metadata.filename == ""
        assert metadata.content_type == ""
        assert metadata.size_bytes == 0
        assert metadata.s3_key == ""
        assert metadata.tags == []
        assert metadata.description is None
        assert metadata.status == ImageStatus.PENDING
        assert metadata.created_at is not None
        assert metadata.updated_at is not None
    
    def test_create_metadata_with_values(self):
        """Test creating metadata with specific values."""
        metadata = ImageMetadata(
            image_id="test-id",
            user_id="user-123",
            filename="photo.jpg",
            content_type="image/jpeg",
            size_bytes=1024,
            s3_key="user-123/test-id/photo.jpg",
            tags=["nature", "landscape"],
            description="A beautiful photo",
        )
        
        assert metadata.image_id == "test-id"
        assert metadata.user_id == "user-123"
        assert metadata.filename == "photo.jpg"
        assert metadata.content_type == "image/jpeg"
        assert metadata.size_bytes == 1024
        assert metadata.tags == ["nature", "landscape"]
        assert metadata.description == "A beautiful photo"
    
    def test_pending_status_sets_ttl(self):
        """Test that PENDING status automatically sets TTL."""
        metadata = ImageMetadata(status=ImageStatus.PENDING)
        
        assert metadata.ttl is not None
        expected_ttl = int(time.time()) + PENDING_TTL_SECONDS
        # Allow 1 second tolerance
        assert abs(metadata.ttl - expected_ttl) <= 1
    
    def test_to_dict(self):
        """Test converting metadata to dictionary."""
        metadata = ImageMetadata(
            image_id="test-id",
            user_id="user-123",
            filename="photo.jpg",
            content_type="image/jpeg",
            status=ImageStatus.COMPLETED,
        )
        metadata.ttl = None  # Completed images don't have TTL
        
        data = metadata.to_dict()
        
        assert data["image_id"] == "test-id"
        assert data["user_id"] == "user-123"
        assert data["status"] == "COMPLETED"
        assert "ttl" not in data  # TTL should be excluded when None
    
    def test_from_dict(self):
        """Test creating metadata from dictionary."""
        data = {
            "image_id": "test-id",
            "user_id": "user-123",
            "filename": "photo.jpg",
            "content_type": "image/jpeg",
            "status": "COMPLETED",
            "tags": ["test"],
        }
        
        metadata = ImageMetadata.from_dict(data)
        
        assert metadata.image_id == "test-id"
        assert metadata.user_id == "user-123"
        assert metadata.status == ImageStatus.COMPLETED
        assert metadata.tags == ["test"]
    
    def test_from_dict_ignores_unknown_fields(self):
        """Test that from_dict ignores unknown fields."""
        data = {
            "image_id": "test-id",
            "unknown_field": "should be ignored",
        }
        
        metadata = ImageMetadata.from_dict(data)
        
        assert metadata.image_id == "test-id"
        assert not hasattr(metadata, "unknown_field")
    
    def test_mark_completed(self):
        """Test marking metadata as completed."""
        metadata = ImageMetadata(status=ImageStatus.PENDING)
        original_ttl = metadata.ttl
        
        assert original_ttl is not None
        assert metadata.status == ImageStatus.PENDING
        
        metadata.mark_completed(size_bytes=2048)
        
        assert metadata.status == ImageStatus.COMPLETED
        assert metadata.ttl is None
        assert metadata.size_bytes == 2048
    
    def test_mark_completed_without_size(self):
        """Test marking as completed without updating size."""
        metadata = ImageMetadata(
            status=ImageStatus.PENDING,
            size_bytes=1024,
        )
        
        metadata.mark_completed()
        
        assert metadata.status == ImageStatus.COMPLETED
        assert metadata.size_bytes == 1024  # Unchanged
    
    def test_mark_failed(self):
        """Test marking metadata as failed."""
        metadata = ImageMetadata(status=ImageStatus.PENDING)
        
        metadata.mark_failed(reason="Upload timeout")
        
        assert metadata.status == ImageStatus.FAILED
        assert "Failed: Upload timeout" in metadata.description
    
    def test_mark_failed_without_reason(self):
        """Test marking as failed without reason."""
        metadata = ImageMetadata(status=ImageStatus.PENDING)
        original_description = metadata.description
        
        metadata.mark_failed()
        
        assert metadata.status == ImageStatus.FAILED
        assert metadata.description == original_description


class TestImageStatus:
    """Test cases for ImageStatus enum."""
    
    def test_status_values(self):
        """Test status enum values."""
        assert ImageStatus.PENDING.value == "PENDING"
        assert ImageStatus.COMPLETED.value == "COMPLETED"
        assert ImageStatus.FAILED.value == "FAILED"
    
    def test_status_from_string(self):
        """Test creating status from string."""
        assert ImageStatus("PENDING") == ImageStatus.PENDING
        assert ImageStatus("COMPLETED") == ImageStatus.COMPLETED
        assert ImageStatus("FAILED") == ImageStatus.FAILED
    
    def test_invalid_status(self):
        """Test that invalid status raises error."""
        with pytest.raises(ValueError):
            ImageStatus("INVALID")

