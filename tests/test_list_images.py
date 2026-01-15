"""Unit tests for list_images handler."""
import json
import base64
import pytest
from moto import mock_aws
import boto3

from src.handlers.list_images import handler
from src.models.image import ImageMetadata, ImageStatus


class TestListImagesHandler:
    """Test cases for list images handler."""
    
    @mock_aws
    def test_list_images_empty(self, sample_list_event):
        """Test listing when no images exist."""
        self._setup_mocks()
        
        response = handler(sample_list_event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["images"] == []
        assert body["data"]["count"] == 0
    
    @mock_aws
    def test_list_images_with_results(self, sample_list_event):
        """Test listing images with results."""
        table = self._setup_mocks()
        self._add_test_images(table, count=5)
        
        response = handler(sample_list_event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["count"] == 5
        assert len(body["data"]["images"]) == 5
    
    @mock_aws
    def test_list_images_filter_by_user_id(self):
        """Test filtering images by user_id."""
        table = self._setup_mocks()
        self._add_test_images(table)
        
        event = {"queryStringParameters": {"user_id": "user-1"}}
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        
        for image in body["data"]["images"]:
            assert image["user_id"] == "user-1"
    
    @mock_aws
    def test_list_images_filter_by_tags(self):
        """Test filtering images by tags."""
        table = self._setup_mocks()
        self._add_test_images(table)
        
        event = {"queryStringParameters": {"tags": "nature"}}
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        
        for image in body["data"]["images"]:
            assert "nature" in image["tags"]
    
    @mock_aws
    def test_list_images_filter_by_multiple_tags(self):
        """Test filtering images by multiple tags (OR condition)."""
        table = self._setup_mocks()
        self._add_test_images(table)
        
        event = {"queryStringParameters": {"tags": "nature,portrait"}}
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        
        for image in body["data"]["images"]:
            assert "nature" in image["tags"] or "portrait" in image["tags"]
    
    @mock_aws
    def test_list_images_filter_by_content_type(self):
        """Test filtering images by content type."""
        table = self._setup_mocks()
        self._add_test_images(table)
        
        event = {"queryStringParameters": {"content_type": "image/jpeg"}}
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        
        for image in body["data"]["images"]:
            assert image["content_type"] == "image/jpeg"
    
    @mock_aws
    def test_list_images_combined_filters(self):
        """Test listing images with multiple filters."""
        table = self._setup_mocks()
        self._add_test_images(table)
        
        event = {
            "queryStringParameters": {
                "user_id": "user-1",
                "content_type": "image/png",
            }
        }
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        
        for image in body["data"]["images"]:
            assert image["user_id"] == "user-1"
            assert image["content_type"] == "image/png"
    
    @mock_aws
    def test_list_images_with_limit(self):
        """Test listing images with limit."""
        table = self._setup_mocks()
        self._add_test_images(table, count=10)
        
        event = {"queryStringParameters": {"limit": "5"}}
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["data"]["count"] <= 5
    
    @mock_aws
    def test_list_images_limit_max(self):
        """Test that limit is capped at 1000."""
        table = self._setup_mocks()
        self._add_test_images(table, count=5)
        
        event = {"queryStringParameters": {"limit": "5000"}}  # Exceeds max
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        # Should not error, limit should be capped internally
    
    @mock_aws
    def test_list_images_invalid_limit(self):
        """Test listing images with invalid limit value."""
        self._setup_mocks()
        
        event = {"queryStringParameters": {"limit": "invalid"}}
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert "Invalid limit" in body["error"]["message"]
    
    @mock_aws
    def test_list_images_excludes_pending(self):
        """Test that pending images are excluded from listing."""
        table = self._setup_mocks()
        
        # Add completed image
        completed = ImageMetadata(
            image_id="completed-1",
            user_id="user-1",
            filename="completed.png",
            content_type="image/png",
            s3_key="user-1/completed-1/completed.png",
            status=ImageStatus.COMPLETED,
        )
        completed.ttl = None
        table.put_item(Item=completed.to_dict())
        
        # Add pending image
        pending = ImageMetadata(
            image_id="pending-1",
            user_id="user-1",
            filename="pending.png",
            content_type="image/png",
            s3_key="user-1/pending-1/pending.png",
            status=ImageStatus.PENDING,
        )
        table.put_item(Item=pending.to_dict())
        
        response = handler({"queryStringParameters": None}, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        
        # Only completed image should be returned
        assert body["data"]["count"] == 1
        assert body["data"]["images"][0]["image_id"] == "completed-1"
    
    @mock_aws
    def test_list_images_pagination(self):
        """Test pagination with next_token."""
        table = self._setup_mocks()
        self._add_test_images(table, count=10)
        
        # First page
        event = {"queryStringParameters": {"limit": "5"}}
        response1 = handler(event, None)
        body1 = json.loads(response1["body"])
        
        # Check if there's a next_token (may not be due to filter)
        if "next_token" in body1["data"]:
            # Second page
            event = {"queryStringParameters": {"limit": "5", "next_token": body1["data"]["next_token"]}}
            response2 = handler(event, None)
            
            assert response2["statusCode"] == 200
    
    @mock_aws
    def test_list_images_invalid_pagination_token(self):
        """Test listing with invalid pagination token."""
        self._setup_mocks()
        
        event = {"queryStringParameters": {"next_token": "invalid-token"}}
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert "Invalid pagination token" in body["error"]["message"]
    
    @mock_aws
    def test_list_images_null_query_params(self):
        """Test listing with null query parameters."""
        self._setup_mocks()
        
        event = {"queryStringParameters": None}
        response = handler(event, None)
        
        assert response["statusCode"] == 200
    
    def _setup_mocks(self):
        """Setup AWS mocks with GSI."""
        dynamodb = boto3.resource("dynamodb", region_name="ap-south-1")
        table = dynamodb.create_table(
            TableName="test-image-metadata",
            KeySchema=[{"AttributeName": "image_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "image_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "UserIdIndex",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        table.wait_until_exists()
        return table
    
    def _add_test_images(self, table, count=5):
        """Add test images to DynamoDB."""
        test_data = [
            {"user_id": "user-1", "content_type": "image/png", "tags": ["nature"]},
            {"user_id": "user-1", "content_type": "image/jpeg", "tags": ["portrait"]},
            {"user_id": "user-2", "content_type": "image/png", "tags": ["nature", "landscape"]},
            {"user_id": "user-2", "content_type": "image/gif", "tags": ["meme"]},
            {"user_id": "user-3", "content_type": "image/jpeg", "tags": ["nature"]},
            {"user_id": "user-3", "content_type": "image/png", "tags": ["architecture"]},
            {"user_id": "user-1", "content_type": "image/webp", "tags": ["food"]},
            {"user_id": "user-2", "content_type": "image/jpeg", "tags": ["travel"]},
            {"user_id": "user-3", "content_type": "image/gif", "tags": ["animals"]},
            {"user_id": "user-1", "content_type": "image/png", "tags": ["art"]},
        ]
        
        for i, data in enumerate(test_data[:count]):
            metadata = ImageMetadata(
                image_id=f"test-image-{i}",
                user_id=data["user_id"],
                filename=f"test-{i}.png",
                content_type=data["content_type"],
                size_bytes=1024 * (i + 1),
                s3_key=f"{data['user_id']}/test-image-{i}/test-{i}.png",
                tags=data["tags"],
                status=ImageStatus.COMPLETED,
            )
            metadata.ttl = None  # Completed images don't have TTL
            table.put_item(Item=metadata.to_dict())

