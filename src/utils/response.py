"""API response utilities for Lambda handlers."""
import json
from typing import Any, Optional, Dict


def api_response(
    status_code: int,
    body: Any,
    headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Create standardized API Gateway response.
    
    Args:
        status_code: HTTP status code.
        body: Response body (will be JSON serialized if not a string).
        headers: Optional additional headers.
        
    Returns:
        API Gateway response dictionary.
    """
    default_headers = {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Amz-Date,X-Api-Key",
        "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
    }
    
    if headers:
        default_headers.update(headers)
    
    # Serialize body if not already a string
    if not isinstance(body, str):
        body = json.dumps(body, default=str)
    
    return {
        "statusCode": status_code,
        "headers": default_headers,
        "body": body,
    }


def success_response(
    data: Any,
    status_code: int = 200,
    headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Create success response with standardized format.
    
    Args:
        data: Response data payload.
        status_code: HTTP status code (default 200).
        headers: Optional additional headers.
        
    Returns:
        API Gateway response dictionary.
    """
    return api_response(
        status_code=status_code,
        body={"success": True, "data": data},
        headers=headers,
    )


def error_response(
    message: str,
    status_code: int = 400,
    error_code: Optional[str] = None,
    headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Create error response with standardized format.
    
    Args:
        message: Error message.
        status_code: HTTP status code (default 400).
        error_code: Optional error code for programmatic handling.
        headers: Optional additional headers.
        
    Returns:
        API Gateway response dictionary.
    """
    body: Dict[str, Any] = {
        "success": False,
        "error": {"message": message},
    }
    if error_code:
        body["error"]["code"] = error_code
    
    return api_response(
        status_code=status_code,
        body=body,
        headers=headers,
    )


def redirect_response(
    location: str,
    status_code: int = 302,
    cache_control: str = "private, max-age=300",
) -> Dict[str, Any]:
    """
    Create HTTP redirect response.
    
    Args:
        location: URL to redirect to.
        status_code: HTTP status code (302 Found or 303 See Other).
        cache_control: Cache-Control header value.
        
    Returns:
        API Gateway response dictionary.
    """
    return {
        "statusCode": status_code,
        "headers": {
            "Location": location,
            "Cache-Control": cache_control,
            "Access-Control-Allow-Origin": "*",
        },
        "body": "",
    }

