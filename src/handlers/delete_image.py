"""Lambda handler for deleting images."""
from typing import Dict, Any

from services.s3_service import S3Service
from services.dynamodb_service import DynamoDBService
from utils.response import success_response, error_response


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle delete image request.
    
    Deletes both the image from S3 and its metadata from DynamoDB.
    
    Path Parameters:
        - image_id: Unique image identifier
    
    Response:
        {
            "success": true,
            "data": {
                "message": "Image deleted successfully",
                "image_id": "uuid"
            }
        }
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
            return error_response(
                "Image not found",
                status_code=404,
                error_code="NOT_FOUND",
            )
        
        # Delete from S3 (ignore errors if file doesn't exist)
        s3_service = S3Service()
        try:
            s3_service.delete_object(metadata.s3_key)
        except Exception as e:
            print(f"Warning: Failed to delete S3 object {metadata.s3_key}: {str(e)}")
        
        # Delete metadata from DynamoDB
        dynamodb_service.delete_metadata(image_id)
        
        return success_response({
            "message": "Image deleted successfully",
            "image_id": image_id,
        })
    
    except Exception as e:
        print(f"Error deleting image: {str(e)}")
        return error_response(f"Internal server error: {str(e)}", status_code=500)

