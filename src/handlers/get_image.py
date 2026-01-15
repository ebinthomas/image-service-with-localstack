"""Lambda handler for getting/viewing/downloading images."""
import os
from typing import Dict, Any
from urllib.parse import quote

from services.dynamodb_service import DynamoDBService
from services.s3_service import S3Service
from models.image import ImageStatus
from utils.response import success_response, error_response, redirect_response


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle get image request.
    
    Supports multiple modes via query parameters:
        - Default: Returns JSON with metadata and CDN/S3 URL
        - ?metadata_only=true: Returns only metadata
        - ?redirect=true: Returns HTTP 302 redirect to CDN/S3
        - ?download=true: Returns redirect with Content-Disposition: attachment
    
    Path Parameters:
        - image_id: Unique image identifier
    
    Response (default):
        {
            "success": true,
            "data": {
                "metadata": {...},
                "url": "https://cdn.../image.jpg",
                "urls": {
                    "original": "https://cdn.../image.jpg"
                }
            }
        }
    
    Response (redirect):
        HTTP 302 with Location header pointing to CDN/S3 URL
    """
    try:
        # Get image ID from path parameters
        path_params = event.get("pathParameters") or {}
        image_id = path_params.get("image_id")
        
        if not image_id:
            return error_response("Image ID is required", status_code=400)
        
        # Parse query parameters
        query_params = event.get("queryStringParameters") or {}
        redirect = query_params.get("redirect", "false").lower() == "true"
        download = query_params.get("download", "false").lower() == "true"
        metadata_only = query_params.get("metadata_only", "false").lower() == "true"
        
        # Get metadata from DynamoDB
        dynamodb_service = DynamoDBService()
        metadata = dynamodb_service.get_metadata(image_id)
        
        if not metadata:
            return error_response("Image not found", status_code=404, error_code="NOT_FOUND")
        
        # Check if image is completed
        if metadata.status != ImageStatus.COMPLETED:
            return error_response(
                "Image upload not completed",
                status_code=404,
                error_code="UPLOAD_PENDING",
            )
        
        # Return only metadata if requested
        if metadata_only:
            return success_response({"metadata": metadata.to_dict()})
        
        # Build image URL
        image_url = _get_image_url(metadata.s3_key, metadata.filename, download)
        
        # Return redirect response
        if redirect or download:
            return redirect_response(
                location=image_url,
                status_code=302,
                cache_control="private, max-age=300",
            )
        
        # Return JSON response with metadata and URL
        cdn_domain = os.environ.get("CDN_DOMAIN")
        
        response_data = {
            "metadata": metadata.to_dict(),
            "url": image_url,
        }
        
        # Include different URL options
        if cdn_domain:
            response_data["urls"] = {
                "original": f"https://{cdn_domain}/{metadata.s3_key}",
                "download": f"https://{cdn_domain}/{metadata.s3_key}?response-content-disposition={quote(f'attachment; filename={metadata.filename}')}",
            }
        
        return success_response(response_data)
    
    except Exception as e:
        print(f"Error getting image: {str(e)}")
        return error_response(f"Internal server error: {str(e)}", status_code=500)


def _get_image_url(s3_key: str, filename: str, download: bool = False) -> str:
    """
    Get the appropriate image URL.
    
    Uses CDN URL if CDN_DOMAIN is configured, otherwise falls back to S3 presigned URL.
    
    Args:
        s3_key: S3 object key.
        filename: Original filename for Content-Disposition.
        download: If True, include Content-Disposition: attachment.
    
    Returns:
        URL string for the image.
    """
    cdn_domain = os.environ.get("CDN_DOMAIN")
    
    if cdn_domain:
        # Use CloudFront CDN URL
        url = f"https://{cdn_domain}/{s3_key}"
        if download:
            url += f"?response-content-disposition={quote(f'attachment; filename={filename}')}"
        return url
    else:
        # Fallback to S3 presigned URL (for local development without CDN)
        s3_service = S3Service()
        content_disposition = f'attachment; filename="{filename}"' if download else None
        return s3_service.generate_presigned_download_url(
            s3_key=s3_key,
            expiration=3600,
            response_content_disposition=content_disposition,
        )

