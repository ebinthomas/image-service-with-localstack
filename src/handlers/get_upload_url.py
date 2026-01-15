"""Lambda handler for generating presigned upload URLs."""
import json
import uuid
from typing import Dict, Any

from models.image import ImageMetadata
from services.s3_service import S3Service
from services.dynamodb_service import DynamoDBService
from utils.response import success_response, error_response
from utils.validators import (
    validate_required_fields,
    validate_content_type,
    validate_file_size,
    validate_tags,
    validate_user_id,
    validate_filename,
    ValidationError,
    PRESIGNED_URL_EXPIRATION,
    MAX_FILE_SIZE,
)


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Generate presigned URL for direct S3 upload.
    
    Request body:
        {
            "user_id": "user-123",
            "filename": "photo.jpg",
            "content_type": "image/jpeg",
            "file_size": 1048576,  // optional
            "tags": ["vacation", "beach"],  // optional
            "description": "Beach photo"  // optional
        }
    
    Response:
        {
            "success": true,
            "data": {
                "image_id": "uuid",
                "upload_url": "https://s3...",
                "upload_fields": {...},
                "expires_in": 3600,
                "s3_key": "user-123/uuid/photo.jpg"
            }
        }
    """
    try:
        # Parse request body
        body = event.get("body", "{}")
        if isinstance(body, str):
            body = json.loads(body) if body else {}
        
        # Validate required fields
        validate_required_fields(body, ["user_id", "filename", "content_type"])
        
        user_id = body["user_id"]
        filename = body["filename"]
        content_type = body["content_type"]
        file_size = body.get("file_size", 0)
        tags = body.get("tags", [])
        description = body.get("description")
        
        # Validate inputs
        validate_user_id(user_id)
        validate_filename(filename)
        validate_content_type(content_type)
        
        if file_size:
            validate_file_size(file_size)
        
        if tags:
            validate_tags(tags)
        
        # Generate image ID and S3 key
        image_id = str(uuid.uuid4())
        s3_key = f"{user_id}/{image_id}/{filename}"
        
        # Create metadata with PENDING status (will have TTL auto-set)
        metadata = ImageMetadata(
            image_id=image_id,
            user_id=user_id,
            filename=filename,
            content_type=content_type,
            size_bytes=file_size,
            s3_key=s3_key,
            tags=tags,
            description=description,
        )
        
        # Save pending metadata to DynamoDB
        dynamodb_service = DynamoDBService()
        dynamodb_service.save_metadata(metadata)
        
        # Generate presigned URL for upload
        s3_service = S3Service()
        presigned_data = s3_service.generate_presigned_upload_url(
            s3_key=s3_key,
            content_type=content_type,
            expiration=PRESIGNED_URL_EXPIRATION,
            max_size=MAX_FILE_SIZE,
        )
        
        return success_response(
            {
                "image_id": image_id,
                "upload_url": presigned_data["url"],
                "upload_fields": presigned_data.get("fields", {}),
                "expires_in": PRESIGNED_URL_EXPIRATION,
                "s3_key": s3_key,
            },
            status_code=201,
        )
    
    except json.JSONDecodeError:
        return error_response("Invalid JSON in request body", status_code=400)
    except ValidationError as e:
        return error_response(e.message, status_code=400, error_code="VALIDATION_ERROR")
    except Exception as e:
        print(f"Error generating upload URL: {str(e)}")
        return error_response(f"Internal server error: {str(e)}", status_code=500)

