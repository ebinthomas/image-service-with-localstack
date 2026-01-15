"""Lambda handler for image download (forces download via Content-Disposition)."""
import os
from typing import Dict, Any
from urllib.parse import quote

from services.dynamodb_service import DynamoDBService
from services.s3_service import S3Service
from models.image import ImageStatus
from utils.response import redirect_response, error_response


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle image download request - returns redirect with Content-Disposition: attachment.
    
    This endpoint forces the browser to download the file instead of displaying it.
    
    Path Parameters:
        - image_id: Unique image identifier
    
    Response:
        HTTP 302 redirect to CDN/S3 URL with Content-Disposition: attachment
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
        
        # Get download URL with Content-Disposition
        download_url = _get_download_url(metadata.s3_key, metadata.filename)
        
        return redirect_response(
            location=download_url,
            status_code=302,
            cache_control="private, max-age=300",
        )
    
    except Exception as e:
        print(f"Error downloading image: {str(e)}")
        return error_response(f"Internal server error: {str(e)}", status_code=500)


def _get_download_url(s3_key: str, filename: str) -> str:
    """Get CDN or S3 presigned URL with Content-Disposition: attachment."""
    cdn_domain = os.environ.get("CDN_DOMAIN")
    content_disposition = f'attachment; filename="{filename}"'
    
    if cdn_domain:
        # CloudFront URL with response-content-disposition query param
        return f"https://{cdn_domain}/{s3_key}?response-content-disposition={quote(content_disposition)}"
    else:
        # S3 presigned URL with Content-Disposition
        s3_service = S3Service()
        return s3_service.generate_presigned_download_url(
            s3_key=s3_key,
            expiration=3600,
            response_content_disposition=content_disposition,
        )

