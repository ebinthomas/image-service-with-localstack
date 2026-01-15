"""Unit tests for delete_image handler."""
import json
import pytest
from moto import mock_aws
import boto3

from src.handlers.delete_image import handler
from src.models.image import ImageMetadata, ImageStatus


class TestDeleteImageHandler:
    """Test cases for delete image handler."""
    
    @mock_aws
    def test_delete_image_success(self, sample_delete_event):
        """Test successful image deletion."""
        table, s3 = self._setup_mocks()
        self._create_test_image(table, s3, "test-image-id")
        
        response = handler(sample_delete_event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert body["data"]["image_id"] == "test-image-id"
        
        # Verify image was deleted from DynamoDB
        result = table.get_item(Key={"image_id": "test-image-id"})
        assert "Item" not in result
    
    @mock_aws
    def test_delete_image_not_found(self, sample_delete_event):
        """Test deleting non-existent image."""
        self._setup_mocks()
        
        response = handler(sample_delete_event, None)
        
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["success"] is False
        assert body["error"]["code"] == "NOT_FOUND"
    
    @mock_aws
    def test_delete_image_missing_id(self):
        """Test deleting image without ID."""
        self._setup_mocks()
        
        event = {
            "pathParameters": {},
            "queryStringParameters": None,
        }
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert "Image ID is required" in body["error"]["message"]
    
    @mock_aws
    def test_delete_image_s3_object_missing(self):
        """Test deleting image when S3 object doesn't exist."""
        table, _ = self._setup_mocks()
        
        # Create metadata without S3 object
        metadata = ImageMetadata(
            image_id="no-s3-object",
            user_id="user-123",
            filename="test.png",
            content_type="image/png",
            s3_key="user-123/no-s3-object/test.png",
            status=ImageStatus.COMPLETED,
        )
        metadata.ttl = None
        table.put_item(Item=metadata.to_dict())
        
        event = {
            "pathParameters": {"image_id": "no-s3-object"},
            "queryStringParameters": None,
        }
        response = handler(event, None)
        
        # Should still succeed even if S3 object is missing
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
    
    @mock_aws
    def test_delete_image_removes_from_s3(self, sample_delete_event):
        """Test that deletion removes object from S3."""
        table, s3 = self._setup_mocks()
        self._create_test_image(table, s3, "test-image-id")
        
        # Verify S3 object exists before deletion
        response = s3.list_objects_v2(
            Bucket="test-image-bucket",
            Prefix="user-123/test-image-id/",
        )
        assert response.get("KeyCount", 0) > 0
        
        # Delete image
        handler(sample_delete_event, None)
        
        # Verify S3 object is deleted
        response = s3.list_objects_v2(
            Bucket="test-image-bucket",
            Prefix="user-123/test-image-id/",
        )
        assert response.get("KeyCount", 0) == 0
    
    @mock_aws
    def test_delete_pending_image(self):
        """Test deleting a pending image."""
        table, s3 = self._setup_mocks()
        
        # Create pending image
        metadata = ImageMetadata(
            image_id="pending-image",
            user_id="user-123",
            filename="test.png",
            content_type="image/png",
            s3_key="user-123/pending-image/test.png",
            status=ImageStatus.PENDING,
        )
        table.put_item(Item=metadata.to_dict())
        
        event = {
            "pathParameters": {"image_id": "pending-image"},
            "queryStringParameters": None,
        }
        response = handler(event, None)
        
        # Should be able to delete pending images too
        assert response["statusCode"] == 200
    
    @mock_aws
    def test_delete_image_null_path_params(self):
        """Test deleting image with null path parameters."""
        self._setup_mocks()
        
        event = {
            "pathParameters": None,
            "queryStringParameters": None,
        }
        response = handler(event, None)
        
        assert response["statusCode"] == 400
    
    def _setup_mocks(self):
        """Setup AWS mocks with GSI."""
        s3 = boto3.client("s3", region_name="ap-south-1")
        s3.create_bucket(
            Bucket="test-image-bucket",
            CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
        )
        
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
        return table, s3
    
    def _create_test_image(self, table, s3, image_id):
        """Create a test image in DynamoDB and S3."""
        metadata = ImageMetadata(
            image_id=image_id,
            user_id="user-123",
            filename="test.png",
            content_type="image/png",
            size_bytes=1024,
            s3_key=f"user-123/{image_id}/test.png",
            tags=["test"],
            status=ImageStatus.COMPLETED,
        )
        metadata.ttl = None
        table.put_item(Item=metadata.to_dict())
        
        s3.put_object(
            Bucket="test-image-bucket",
            Key=f"user-123/{image_id}/test.png",
            Body=b"fake image data",
            ContentType="image/png",
        )

