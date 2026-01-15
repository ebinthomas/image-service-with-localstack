"""Unit tests for confirm_upload handler."""
import json
import pytest
from moto import mock_aws
import boto3

from src.handlers.confirm_upload import handler
from src.models.image import ImageMetadata, ImageStatus


class TestConfirmUploadHandler:
    """Test cases for confirm upload handler (S3 event trigger)."""
    
    @mock_aws
    def test_confirm_upload_success(self, sample_s3_event):
        """Test successful upload confirmation."""
        table = self._setup_mocks()
        
        # Create pending metadata
        metadata = ImageMetadata(
            image_id="test-image-id",
            user_id="user-123",
            filename="test-image.png",
            content_type="image/png",
            s3_key="user-123/test-image-id/test-image.png",
            status=ImageStatus.PENDING,
        )
        table.put_item(Item=metadata.to_dict())
        
        response = handler(sample_s3_event, None)
        
        assert response["statusCode"] == 200
        assert response["body"]["processed"] == 1
        assert response["body"]["errors"] == 0
        
        # Verify metadata was updated
        result = table.get_item(Key={"image_id": "test-image-id"})
        assert result["Item"]["status"] == "COMPLETED"
        assert "ttl" not in result["Item"]  # TTL should be removed
    
    @mock_aws
    def test_confirm_upload_updates_size(self, sample_s3_event):
        """Test that upload confirmation updates file size."""
        table = self._setup_mocks()
        
        # Create pending metadata with different size
        metadata = ImageMetadata(
            image_id="test-image-id",
            user_id="user-123",
            filename="test-image.png",
            content_type="image/png",
            s3_key="user-123/test-image-id/test-image.png",
            size_bytes=500,  # Original size
            status=ImageStatus.PENDING,
        )
        table.put_item(Item=metadata.to_dict())
        
        # S3 event has size=1024
        response = handler(sample_s3_event, None)
        
        assert response["statusCode"] == 200
        
        # Verify size was updated
        result = table.get_item(Key={"image_id": "test-image-id"})
        assert result["Item"]["size_bytes"] == 1024
    
    @mock_aws
    def test_confirm_upload_metadata_not_found(self, sample_s3_event):
        """Test upload confirmation when metadata doesn't exist."""
        self._setup_mocks()
        
        # No metadata created - simulates orphaned S3 upload
        response = handler(sample_s3_event, None)
        
        assert response["statusCode"] == 200
        assert response["body"]["processed"] == 0
    
    @mock_aws
    def test_confirm_upload_already_completed(self, sample_s3_event):
        """Test upload confirmation for already completed image."""
        table = self._setup_mocks()
        
        # Create already completed metadata
        metadata = ImageMetadata(
            image_id="test-image-id",
            user_id="user-123",
            filename="test-image.png",
            content_type="image/png",
            s3_key="user-123/test-image-id/test-image.png",
            status=ImageStatus.COMPLETED,
        )
        metadata.ttl = None  # Completed images don't have TTL
        table.put_item(Item=metadata.to_dict())
        
        response = handler(sample_s3_event, None)
        
        assert response["statusCode"] == 200
        assert response["body"]["processed"] == 0  # Should skip already completed
    
    @mock_aws
    def test_confirm_upload_invalid_s3_key_format(self):
        """Test upload confirmation with invalid S3 key format."""
        self._setup_mocks()
        
        event = {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "test-image-bucket"},
                        "object": {
                            "key": "invalid-key",  # Not in user_id/image_id/filename format
                            "size": 1024,
                        },
                    },
                }
            ]
        }
        
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        assert response["body"]["processed"] == 0
    
    @mock_aws
    def test_confirm_upload_empty_records(self):
        """Test upload confirmation with empty records."""
        self._setup_mocks()
        
        event = {"Records": []}
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        assert response["body"]["processed"] == 0
    
    @mock_aws
    def test_confirm_upload_multiple_records(self):
        """Test upload confirmation with multiple S3 events."""
        table = self._setup_mocks()
        
        # Create pending metadata for two images
        for i in range(2):
            metadata = ImageMetadata(
                image_id=f"test-image-{i}",
                user_id="user-123",
                filename=f"test-{i}.png",
                content_type="image/png",
                s3_key=f"user-123/test-image-{i}/test-{i}.png",
                status=ImageStatus.PENDING,
            )
            table.put_item(Item=metadata.to_dict())
        
        event = {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "test-image-bucket"},
                        "object": {
                            "key": f"user-123/test-image-{i}/test-{i}.png",
                            "size": 1024,
                        },
                    },
                }
                for i in range(2)
            ]
        }
        
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        assert response["body"]["processed"] == 2
    
    @mock_aws
    def test_confirm_upload_url_encoded_key(self):
        """Test upload confirmation with URL-encoded S3 key."""
        table = self._setup_mocks()
        
        # Create metadata with special characters in filename
        metadata = ImageMetadata(
            image_id="test-image-id",
            user_id="user-123",
            filename="test image.png",  # Space in filename
            content_type="image/png",
            s3_key="user-123/test-image-id/test image.png",
            status=ImageStatus.PENDING,
        )
        table.put_item(Item=metadata.to_dict())
        
        event = {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "test-image-bucket"},
                        "object": {
                            "key": "user-123/test-image-id/test+image.png",  # URL encoded
                            "size": 1024,
                        },
                    },
                }
            ]
        }
        
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        assert response["body"]["processed"] == 1
    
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
        return table

