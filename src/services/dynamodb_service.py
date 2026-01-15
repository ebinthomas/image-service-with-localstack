"""DynamoDB service for image metadata operations."""
import os
import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError
from typing import Optional, List, Dict, Any

from models.image import ImageMetadata, ImageStatus


# GSI name for user_id queries
USER_ID_INDEX = "UserIdIndex"


class DynamoDBService:
    """
    Service class for DynamoDB operations.
    
    Handles image metadata CRUD operations with filtering support.
    """
    
    def __init__(self, table_name: Optional[str] = None):
        """
        Initialize DynamoDB service.
        
        Args:
            table_name: DynamoDB table name. Defaults to DYNAMODB_TABLE_NAME env var.
        """
        self.table_name = table_name or os.environ.get("DYNAMODB_TABLE_NAME", "image-metadata")
        self.endpoint_url = os.environ.get("AWS_ENDPOINT_URL")
        self.region = os.environ.get("AWS_REGION", "ap-south-1")
        
        # Build client kwargs
        client_kwargs = {
            "region_name": self.region,
        }
        
        # For local development (LocalStack), use explicit fake credentials and region
        if self.endpoint_url:
            client_kwargs["endpoint_url"] = self.endpoint_url
            client_kwargs["aws_access_key_id"] = os.environ.get("AWS_ACCESS_KEY_ID", "test")
            client_kwargs["aws_secret_access_key"] = os.environ.get("AWS_SECRET_ACCESS_KEY", "test")
            # Use LOCALSTACK_REGION if set, as AWS_REGION can't be overridden in Lambda
            client_kwargs["region_name"] = os.environ.get("LOCALSTACK_REGION", self.region)
        
        self.dynamodb = boto3.resource("dynamodb", **client_kwargs)
        self.table = self.dynamodb.Table(self.table_name)
    
    def save_metadata(self, metadata: ImageMetadata) -> ImageMetadata:
        """
        Save or update image metadata in DynamoDB.
        
        Args:
            metadata: ImageMetadata object to save.
            
        Returns:
            The saved ImageMetadata object.
            
        Raises:
            Exception: If save operation fails.
        """
        try:
            self.table.put_item(Item=metadata.to_dict())
            return metadata
            
        except ClientError as e:
            raise Exception(f"Failed to save metadata: {str(e)}")
    
    def get_metadata(self, image_id: str) -> Optional[ImageMetadata]:
        """
        Get image metadata by ID.
        
        Args:
            image_id: Unique image identifier.
            
        Returns:
            ImageMetadata object if found, None otherwise.
            
        Raises:
            Exception: If get operation fails.
        """
        try:
            response = self.table.get_item(Key={"image_id": image_id})
            
            if "Item" not in response:
                return None
                
            return ImageMetadata.from_dict(response["Item"])
            
        except ClientError as e:
            raise Exception(f"Failed to get metadata: {str(e)}")
    
    def delete_metadata(self, image_id: str) -> bool:
        """
        Delete image metadata by ID.
        
        Args:
            image_id: Unique image identifier.
            
        Returns:
            True if deletion was successful.
            
        Raises:
            Exception: If delete operation fails.
        """
        try:
            self.table.delete_item(Key={"image_id": image_id})
            return True
            
        except ClientError as e:
            raise Exception(f"Failed to delete metadata: {str(e)}")
    
    def list_images(
        self,
        user_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        content_type: Optional[str] = None,
        status: Optional[ImageStatus] = ImageStatus.COMPLETED,
        limit: int = 100,
        last_evaluated_key: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        List images with optional filters.
        
        When user_id is provided, uses GSI Query (efficient).
        Otherwise, falls back to Scan (less efficient but necessary).
        
        Supports filtering by:
        - user_id: Filter by user ID (uses GSI - efficient)
        - tags: Filter by any matching tag (OR condition)
        - content_type: Filter by MIME type
        - status: Filter by upload status (defaults to COMPLETED)
        
        Args:
            user_id: Optional user ID filter (uses GSI for efficient query).
            tags: Optional list of tags (matches any).
            content_type: Optional content type filter.
            status: Optional status filter (default: COMPLETED).
            limit: Maximum number of results (default: 100).
            last_evaluated_key: Pagination key from previous request.
            
        Returns:
            Dictionary with 'items', 'count', and optional 'last_evaluated_key'.
            
        Raises:
            Exception: If list operation fails.
        """
        try:
            # Build filter expressions for non-key attributes
            filter_expressions = []
            
            # Filter by status (default to COMPLETED to exclude pending uploads)
            if status:
                filter_expressions.append(Attr("status").eq(status.value))
            
            # Filter by tags (OR condition - match any tag)
            if tags:
                tag_conditions = [Attr("tags").contains(tag) for tag in tags]
                if len(tag_conditions) == 1:
                    filter_expressions.append(tag_conditions[0])
                else:
                    combined = tag_conditions[0]
                    for condition in tag_conditions[1:]:
                        combined = combined | condition
                    filter_expressions.append(combined)
            
            # Filter by content_type
            if content_type:
                filter_expressions.append(Attr("content_type").eq(content_type))
            
            # Build final filter expression
            filter_expression = None
            if filter_expressions:
                filter_expression = filter_expressions[0]
                for expr in filter_expressions[1:]:
                    filter_expression = filter_expression & expr
            
            # Use GSI Query if user_id is provided (efficient)
            # Otherwise use Scan (less efficient but necessary)
            if user_id:
                response = self._query_by_user_id(
                    user_id=user_id,
                    filter_expression=filter_expression,
                    limit=limit,
                    last_evaluated_key=last_evaluated_key,
                )
            else:
                response = self._scan_images(
                    filter_expression=filter_expression,
                    limit=limit,
                    last_evaluated_key=last_evaluated_key,
                )
            
            # Convert items to ImageMetadata objects
            items = [ImageMetadata.from_dict(item) for item in response.get("Items", [])]
            
            return {
                "items": items,
                "count": len(items),
                "last_evaluated_key": response.get("LastEvaluatedKey"),
            }
            
        except ClientError as e:
            raise Exception(f"Failed to list images: {str(e)}")
    
    def _query_by_user_id(
        self,
        user_id: str,
        filter_expression: Optional[Any] = None,
        limit: int = 100,
        last_evaluated_key: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Query images by user_id using GSI (efficient).
        
        Uses UserIdIndex GSI with user_id as partition key and created_at as sort key.
        Results are sorted by created_at in descending order (newest first).
        
        Args:
            user_id: User ID to query.
            filter_expression: Optional filter expression for additional filtering.
            limit: Maximum number of results.
            last_evaluated_key: Pagination key.
            
        Returns:
            DynamoDB query response.
        """
        query_kwargs: Dict[str, Any] = {
            "IndexName": USER_ID_INDEX,
            "KeyConditionExpression": Key("user_id").eq(user_id),
            "ScanIndexForward": False,  # Sort by created_at DESC (newest first)
            "Limit": limit,
        }
        
        if filter_expression is not None:
            query_kwargs["FilterExpression"] = filter_expression
        
        if last_evaluated_key:
            query_kwargs["ExclusiveStartKey"] = last_evaluated_key
        
        return self.table.query(**query_kwargs)
    
    def _scan_images(
        self,
        filter_expression: Optional[Any] = None,
        limit: int = 100,
        last_evaluated_key: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Scan images table (less efficient, use when user_id not provided).
        
        Args:
            filter_expression: Optional filter expression.
            limit: Maximum number of results.
            last_evaluated_key: Pagination key.
            
        Returns:
            DynamoDB scan response.
        """
        scan_kwargs: Dict[str, Any] = {"Limit": limit}
        
        if filter_expression is not None:
            scan_kwargs["FilterExpression"] = filter_expression
        
        if last_evaluated_key:
            scan_kwargs["ExclusiveStartKey"] = last_evaluated_key
        
        return self.table.scan(**scan_kwargs)
    
    def update_status(
        self,
        image_id: str,
        status: ImageStatus,
        size_bytes: Optional[int] = None,
    ) -> Optional[ImageMetadata]:
        """
        Update image status and optionally size.
        
        Args:
            image_id: Unique image identifier.
            status: New status value.
            size_bytes: Optional actual file size.
            
        Returns:
            Updated ImageMetadata if found, None otherwise.
        """
        metadata = self.get_metadata(image_id)
        if not metadata:
            return None
        
        if status == ImageStatus.COMPLETED:
            metadata.mark_completed(size_bytes)
        elif status == ImageStatus.FAILED:
            metadata.mark_failed()
        else:
            metadata.status = status
        
        self.save_metadata(metadata)
        return metadata

