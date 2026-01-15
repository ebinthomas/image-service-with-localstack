"""Unit tests for validators."""
import pytest
from src.utils.validators import (
    validate_required_fields,
    validate_content_type,
    validate_file_size,
    validate_tags,
    validate_user_id,
    validate_filename,
    ValidationError,
    ALLOWED_CONTENT_TYPES,
    MAX_FILE_SIZE,
)


class TestValidateRequiredFields:
    """Test cases for validate_required_fields."""
    
    def test_all_fields_present(self):
        """Test validation passes when all fields present."""
        data = {"field1": "value1", "field2": "value2"}
        validate_required_fields(data, ["field1", "field2"])
        # Should not raise
    
    def test_missing_field(self):
        """Test validation fails when field missing."""
        data = {"field1": "value1"}
        
        with pytest.raises(ValidationError) as exc_info:
            validate_required_fields(data, ["field1", "field2"])
        
        assert "field2" in str(exc_info.value.message)
    
    def test_none_value(self):
        """Test validation fails when field is None."""
        data = {"field1": "value1", "field2": None}
        
        with pytest.raises(ValidationError):
            validate_required_fields(data, ["field1", "field2"])
    
    def test_empty_required_list(self):
        """Test validation passes with empty required list."""
        data = {"field1": "value1"}
        validate_required_fields(data, [])


class TestValidateContentType:
    """Test cases for validate_content_type."""
    
    def test_valid_content_types(self):
        """Test validation passes for allowed content types."""
        for ct in ALLOWED_CONTENT_TYPES:
            validate_content_type(ct)  # Should not raise
    
    def test_invalid_content_type(self):
        """Test validation fails for invalid content type."""
        with pytest.raises(ValidationError) as exc_info:
            validate_content_type("text/plain")
        
        assert "Invalid content type" in str(exc_info.value.message)
    
    def test_error_includes_allowed_types(self):
        """Test error message includes allowed types."""
        with pytest.raises(ValidationError) as exc_info:
            validate_content_type("application/pdf")
        
        assert "image/jpeg" in str(exc_info.value.message)


class TestValidateFileSize:
    """Test cases for validate_file_size."""
    
    def test_valid_file_size(self):
        """Test validation passes for valid file size."""
        validate_file_size(1024)  # 1KB
        validate_file_size(MAX_FILE_SIZE)  # Max allowed
    
    def test_file_size_exceeded(self):
        """Test validation fails when file size exceeded."""
        with pytest.raises(ValidationError) as exc_info:
            validate_file_size(MAX_FILE_SIZE + 1)
        
        assert "exceeds maximum limit" in str(exc_info.value.message)
    
    def test_zero_file_size(self):
        """Test validation passes for zero file size."""
        validate_file_size(0)  # Should pass (validation is for max only)


class TestValidateTags:
    """Test cases for validate_tags."""
    
    def test_valid_tags(self):
        """Test validation passes for valid tags."""
        validate_tags(["nature", "landscape", "sunset"])
    
    def test_empty_tags_list(self):
        """Test validation passes for empty tags list."""
        validate_tags([])
    
    def test_too_many_tags(self):
        """Test validation fails when too many tags."""
        tags = [f"tag-{i}" for i in range(15)]
        
        with pytest.raises(ValidationError) as exc_info:
            validate_tags(tags, max_tags=10)
        
        assert "Too many tags" in str(exc_info.value.message)
    
    def test_tag_too_long(self):
        """Test validation fails when tag is too long."""
        tags = ["a" * 100]  # Very long tag
        
        with pytest.raises(ValidationError) as exc_info:
            validate_tags(tags, max_tag_length=50)
        
        assert "exceeds maximum length" in str(exc_info.value.message)
    
    def test_empty_tag(self):
        """Test validation fails for empty tag."""
        tags = ["valid", "", "another"]
        
        with pytest.raises(ValidationError) as exc_info:
            validate_tags(tags)
        
        assert "Empty tags" in str(exc_info.value.message)
    
    def test_whitespace_only_tag(self):
        """Test validation fails for whitespace-only tag."""
        tags = ["valid", "   ", "another"]
        
        with pytest.raises(ValidationError):
            validate_tags(tags)


class TestValidateUserId:
    """Test cases for validate_user_id."""
    
    def test_valid_user_id(self):
        """Test validation passes for valid user ID."""
        validate_user_id("user-123")
        validate_user_id("user@example.com")
        validate_user_id("12345")
    
    def test_empty_user_id(self):
        """Test validation fails for empty user ID."""
        with pytest.raises(ValidationError) as exc_info:
            validate_user_id("")
        
        assert "cannot be empty" in str(exc_info.value.message)
    
    def test_whitespace_user_id(self):
        """Test validation fails for whitespace-only user ID."""
        with pytest.raises(ValidationError):
            validate_user_id("   ")
    
    def test_user_id_too_long(self):
        """Test validation fails for user ID exceeding max length."""
        long_user_id = "a" * 200
        
        with pytest.raises(ValidationError) as exc_info:
            validate_user_id(long_user_id)
        
        assert "exceeds maximum length" in str(exc_info.value.message)


class TestValidateFilename:
    """Test cases for validate_filename."""
    
    def test_valid_filename(self):
        """Test validation passes for valid filename."""
        validate_filename("photo.jpg")
        validate_filename("my-image_2024.png")
        validate_filename("document (1).pdf")
    
    def test_empty_filename(self):
        """Test validation fails for empty filename."""
        with pytest.raises(ValidationError) as exc_info:
            validate_filename("")
        
        assert "cannot be empty" in str(exc_info.value.message)
    
    def test_whitespace_filename(self):
        """Test validation fails for whitespace-only filename."""
        with pytest.raises(ValidationError):
            validate_filename("   ")
    
    def test_filename_too_long(self):
        """Test validation fails for filename exceeding max length."""
        long_filename = "a" * 300 + ".jpg"
        
        with pytest.raises(ValidationError) as exc_info:
            validate_filename(long_filename)
        
        assert "exceeds maximum length" in str(exc_info.value.message)
    
    def test_path_traversal_double_dots(self):
        """Test validation fails for path traversal attempts."""
        with pytest.raises(ValidationError) as exc_info:
            validate_filename("../../../etc/passwd")
        
        assert "Invalid filename" in str(exc_info.value.message)
    
    def test_path_traversal_absolute_path(self):
        """Test validation fails for absolute path."""
        with pytest.raises(ValidationError) as exc_info:
            validate_filename("/etc/passwd")
        
        assert "Invalid filename" in str(exc_info.value.message)


class TestValidationError:
    """Test cases for ValidationError exception."""
    
    def test_error_with_message(self):
        """Test creating error with message."""
        error = ValidationError("Test error message")
        
        assert error.message == "Test error message"
        assert str(error) == "Test error message"
    
    def test_error_with_field(self):
        """Test creating error with field."""
        error = ValidationError("Test error", field="test_field")
        
        assert error.message == "Test error"
        assert error.field == "test_field"
    
    def test_error_without_field(self):
        """Test creating error without field."""
        error = ValidationError("Test error")
        
        assert error.field is None

