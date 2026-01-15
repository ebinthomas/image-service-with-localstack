"""Lambda handler for listing images with filters."""
import json
import base64
from typing import Dict, Any, Optional

from services.dynamodb_service import DynamoDBService
from models.image import ImageStatus
from utils.response import success_response, error_response


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle list images request with filtering support.
    
    Query Parameters:
        - user_id: Filter by user ID
        - tags: Comma-separated list of tags (matches any)
        - content_type: Filter by MIME type (e.g., image/jpeg)
        - limit: Maximum results (default: 100, max: 1000)
        - next_token: Pagination token from previous response
    
    Response:
        {
            "success": true,
            "data": {
                "images": [...],
                "count": 10,
                "next_token": "base64-encoded-key"  // only if more results
            }
        }
    """
    try:
        # Parse query parameters
        query_params = event.get("queryStringParameters") or {}
        
        user_id: Optional[str] = query_params.get("user_id")
        tags_param: Optional[str] = query_params.get("tags")
        content_type: Optional[str] = query_params.get("content_type")
        
        # Parse and validate limit
        try:
            limit = min(int(query_params.get("limit", 100)), 1000)
        except ValueError:
            return error_response("Invalid limit parameter", status_code=400)
        
        # Parse tags (comma-separated)
        tags = None
        if tags_param:
            tags = [tag.strip() for tag in tags_param.split(",") if tag.strip()]
        
        # Parse pagination token
        last_evaluated_key = None
        next_token = query_params.get("next_token")
        if next_token:
            try:
                last_evaluated_key = json.loads(
                    base64.b64decode(next_token).decode("utf-8")
                )
            except Exception:
                return error_response("Invalid pagination token", status_code=400)
        
        # Query DynamoDB (only COMPLETED images by default)
        dynamodb_service = DynamoDBService()
        result = dynamodb_service.list_images(
            user_id=user_id,
            tags=tags,
            content_type=content_type,
            status=ImageStatus.COMPLETED,
            limit=limit,
            last_evaluated_key=last_evaluated_key,
        )
        
        # Prepare response
        response_data: Dict[str, Any] = {
            "images": [item.to_dict() for item in result["items"]],
            "count": result["count"],
        }
        
        # Add pagination token if more results exist
        if result.get("last_evaluated_key"):
            response_data["next_token"] = base64.b64encode(
                json.dumps(result["last_evaluated_key"]).encode("utf-8")
            ).decode("utf-8")
        
        return success_response(response_data)
    
    except Exception as e:
        print(f"Error listing images: {str(e)}")
        return error_response(f"Internal server error: {str(e)}", status_code=500)

