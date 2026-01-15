"""Unit tests for get_image handler."""
import json
import os
import pytest
from moto import mock_aws
import boto3

from src.handlers.get_image import handler
from src.models.image import ImageMetadata, ImageStatus


class TestGetImageHandler:
    """Test cases for get image handler."""
    
    @mock_aws
    def test_get_image_success(self, sample_get_event):
        """Test successful image retrieval."""
        table, s3 = self._setup_mocks()
        self._create_test_image(table, s3, "test-image-id")
        
        response = handler(sample_get_event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert body["success"] is True
        assert "metadata" in body["data"]
        assert "url" in body["data"]
        assert body["data"]["metadata"]["image_id"] == "test-image-id"
    
    @mock_aws
    def test_get_image_not_found(self, sample_get_event):
        """Test getting non-existent image."""
        self._setup_mocks()
        
        response = handler(sample_get_event, None)
        
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["success"] is False
        assert body["error"]["code"] == "NOT_FOUND"
    
    @mock_aws
    def test_get_image_metadata_only(self):
        """Test getting only metadata."""
        table, s3 = self._setup_mocks()
        self._create_test_image(table, s3, "test-image-id")
        
        event = {
            "pathParameters": {"image_id": "test-image-id"},
            "queryStringParameters": {"metadata_only": "true"},
        }
        response = handler(event, None)
        
        assert response["statusCode"] == 200
        body = json.loads(response["body"])
        assert "metadata" in body["data"]
        assert "url" not in body["data"]
    
    @mock_aws
    def test_get_image_redirect(self):
        """Test redirect response mode."""
        table, s3 = self._setup_mocks()
        self._create_test_image(table, s3, "test-image-id")
        
        event = {
            "pathParameters": {"image_id": "test-image-id"},
            "queryStringParameters": {"redirect": "true"},
        }
        response = handler(event, None)
        
        assert response["statusCode"] == 302
        assert "Location" in response["headers"]
        assert response["body"] == ""
    
    @mock_aws
    def test_get_image_download(self):
        """Test download redirect mode."""
        table, s3 = self._setup_mocks()
        self._create_test_image(table, s3, "test-image-id")
        
        event = {
            "pathParameters": {"image_id": "test-image-id"},
            "queryStringParameters": {"download": "true"},
        }
        response = handler(event, None)
        
        assert response["statusCode"] == 302
        assert "Location" in response["headers"]
        # Download URL should contain content-disposition
    
    @mock_aws
    def test_get_image_pending_status(self):
        """Test getting image that's still pending upload."""
        table, _ = self._setup_mocks()
        
        # Create pending image (upload not completed)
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
        
        assert response["statusCode"] == 404
        body = json.loads(response["body"])
        assert body["error"]["code"] == "UPLOAD_PENDING"
    
    @mock_aws
    def test_get_image_missing_id(self):
        """Test getting image without ID."""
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
    def test_get_image_with_cdn_domain(self):
        """Test image URL generation with CDN domain configured."""
        table, s3 = self._setup_mocks()
        self._create_test_image(table, s3, "test-image-id")
        
        # Set CDN domain
        os.environ["CDN_DOMAIN"] = "d1234.cloudfront.net"
        
        try:
            event = {
                "pathParameters": {"image_id": "test-image-id"},
                "queryStringParameters": None,
            }
            response = handler(event, None)
            
            assert response["statusCode"] == 200
            body = json.loads(response["body"])
            
            # URL should use CDN domain
            assert "d1234.cloudfront.net" in body["data"]["url"]
            assert "urls" in body["data"]
            assert "original" in body["data"]["urls"]
        finally:
            os.environ["CDN_DOMAIN"] = ""  # Reset
    
    @mock_aws
    def test_get_image_null_path_params(self):
        """Test getting image with null path parameters."""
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
        
        # Upload dummy content to S3
        s3.put_object(
            Bucket="test-image-bucket",
            Key=f"user-123/{image_id}/test.png",
            Body=b"fake image data",
            ContentType="image/png",
        )

