"""Lambda handler for direct image viewing (redirect endpoint)."""
import os
from typing import Dict, Any
from urllib.parse import quote

from services.dynamodb_service import DynamoDBService
from services.s3_service import S3Service
from models.image import ImageStatus
from utils.response import redirect_response, error_response


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle direct image view request - returns HTTP redirect to CDN/S3.
    
    This endpoint is designed for use in <img src=""> tags and direct browser access.
    It always returns a 302 redirect to the actual image URL.
    
    Path Parameters:
        - image_id: Unique image identifier
    
    Response:
        HTTP 302 redirect to CDN/S3 URL
    """
    try:
        # Get image ID from path parameters
        path_params = event.get("pathParameters") or {}
        image_id = path_params.get("image_id")
        
        if not image_id:
            return error_response("Image ID is required", status_code=400)
        
        # Get metadata from DynamoDB
        dynamodb_service = DynamoDBService()
        metadata = dynamodb_service.get_metadata(image_id)
        
        if not metadata:
            return error_response("Image not found", status_code=404)
        
        if metadata.status != ImageStatus.COMPLETED:
            return error_response("Image upload not completed", status_code=404)
        
        # Get image URL
        image_url = _get_image_url(metadata.s3_key)
        
        return redirect_response(
            location=image_url,
            status_code=302,
            cache_control="public, max-age=3600",  # Cache redirect for 1 hour
        )
    
    except Exception as e:
        print(f"Error viewing image: {str(e)}")
        return error_response(f"Internal server error: {str(e)}", status_code=500)


def _get_image_url(s3_key: str) -> str:
    """Get CDN or S3 presigned URL for the image."""
    cdn_domain = os.environ.get("CDN_DOMAIN")
    
    if cdn_domain:
        return f"https://{cdn_domain}/{s3_key}"
    else:
        s3_service = S3Service()
        return s3_service.generate_presigned_download_url(s3_key=s3_key, expiration=3600)

