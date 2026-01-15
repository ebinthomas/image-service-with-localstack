"""Request validation utilities."""
from typing import List, Optional, Set

# Allowed image content types
ALLOWED_CONTENT_TYPES: Set[str] = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
}

# Maximum file size (10MB)
MAX_FILE_SIZE: int = 10 * 1024 * 1024

# Presigned URL expiration (1 hour)
PRESIGNED_URL_EXPIRATION: int = 3600


class ValidationError(Exception):
    """Custom validation error."""
    
    def __init__(self, message: str, field: Optional[str] = None):
        self.message = message
        self.field = field
        super().__init__(self.message)


def validate_required_fields(data: dict, required_fields: List[str]) -> None:
    """
    Validate that all required fields are present in data.
    
    Args:
        data: Dictionary to validate.
        required_fields: List of required field names.
        
    Raises:
        ValidationError: If any required field is missing.
    """
    missing_fields = [f for f in required_fields if f not in data or data[f] is None]
    if missing_fields:
        raise ValidationError(
            f"Missing required fields: {', '.join(missing_fields)}",
            field=missing_fields[0],
        )


def validate_content_type(content_type: str) -> None:
    """
    Validate that content type is allowed.
    
    Args:
        content_type: MIME type to validate.
        
    Raises:
        ValidationError: If content type is not allowed.
    """
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValidationError(
            f"Invalid content type '{content_type}'. Allowed types: {', '.join(sorted(ALLOWED_CONTENT_TYPES))}",
            field="content_type",
        )


def validate_file_size(size_bytes: int) -> None:
    """
    Validate that file size is within limits.
    
    Args:
        size_bytes: File size in bytes.
        
    Raises:
        ValidationError: If file size exceeds limit.
    """
    if size_bytes > MAX_FILE_SIZE:
        max_mb = MAX_FILE_SIZE // (1024 * 1024)
        raise ValidationError(
            f"File size exceeds maximum limit of {max_mb}MB",
            field="file_size",
        )


def validate_tags(tags: List[str], max_tags: int = 10, max_tag_length: int = 50) -> None:
    """
    Validate tags list.
    
    Args:
        tags: List of tags to validate.
        max_tags: Maximum number of tags allowed.
        max_tag_length: Maximum length of each tag.
        
    Raises:
        ValidationError: If tags are invalid.
    """
    if len(tags) > max_tags:
        raise ValidationError(
            f"Too many tags. Maximum allowed: {max_tags}",
            field="tags",
        )
    
    for tag in tags:
        if len(tag) > max_tag_length:
            raise ValidationError(
                f"Tag '{tag[:20]}...' exceeds maximum length of {max_tag_length} characters",
                field="tags",
            )
        if not tag.strip():
            raise ValidationError(
                "Empty tags are not allowed",
                field="tags",
            )


def validate_user_id(user_id: str) -> None:
    """
    Validate user ID format.
    
    Args:
        user_id: User ID to validate.
        
    Raises:
        ValidationError: If user ID is invalid.
    """
    if not user_id or not user_id.strip():
        raise ValidationError("User ID cannot be empty", field="user_id")
    
    if len(user_id) > 128:
        raise ValidationError("User ID exceeds maximum length of 128 characters", field="user_id")


def validate_filename(filename: str) -> None:
    """
    Validate filename.
    
    Args:
        filename: Filename to validate.
        
    Raises:
        ValidationError: If filename is invalid.
    """
    if not filename or not filename.strip():
        raise ValidationError("Filename cannot be empty", field="filename")
    
    if len(filename) > 255:
        raise ValidationError("Filename exceeds maximum length of 255 characters", field="filename")
    
    # Check for path traversal attempts
    if ".." in filename or filename.startswith("/"):
        raise ValidationError("Invalid filename", field="filename")

