"""Unit tests for get_upload_url handler."""
import json
import pytest
from moto import mock_aws
import boto3

from src.handlers.get_upload_url import handler


class TestGetUploadUrlHandler:
    """Test cases for get upload URL handler."""
    
    @mock_aws
    def test_get_upload_url_success(self, sample_api_event):
        """Test successful upload URL generation."""
        self._setup_mocks()
        
        response = handler(sample_api_event, None)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
        assert "data" in body
        assert "image_id" in body["data"]
        assert "upload_url" in body["data"]
        assert "upload_fields" in body["data"]
        assert "expires_in" in body["data"]
        assert "s3_key" in body["data"]
        assert body["data"]["expires_in"] == 3600
    
    @mock_aws
    def test_get_upload_url_missing_required_fields(self):
        """Test upload URL request with missing required fields."""
        self._setup_mocks()
        
        event = {"body": json.dumps({"user_id": "user-123"})}
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Missing required fields" in body["error"]["message"]
    
    @mock_aws
    def test_get_upload_url_invalid_content_type(self, sample_upload_request):
        """Test upload URL request with invalid content type."""
        self._setup_mocks()
        
        sample_upload_request["content_type"] = "text/plain"
        event = {"body": json.dumps(sample_upload_request)}
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Invalid content type" in body["error"]["message"]
    
    @mock_aws
    def test_get_upload_url_file_size_exceeded(self, sample_upload_request):
        """Test upload URL request with file size exceeding limit."""
        self._setup_mocks()
        
        sample_upload_request["file_size"] = 100 * 1024 * 1024  # 100MB
        event = {"body": json.dumps(sample_upload_request)}
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "exceeds maximum limit" in body["error"]["message"]
    
    @mock_aws
    def test_get_upload_url_with_tags(self, sample_upload_request):
        """Test upload URL request with tags."""
        self._setup_mocks()
        
        sample_upload_request["tags"] = ["nature", "landscape", "sunset"]
        event = {"body": json.dumps(sample_upload_request)}
        response = handler(event, None)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["success"] is True
    
    @mock_aws
    def test_get_upload_url_empty_user_id(self, sample_upload_request):
        """Test upload URL request with empty user_id."""
        self._setup_mocks()
        
        sample_upload_request["user_id"] = ""
        event = {"body": json.dumps(sample_upload_request)}
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
    
    @mock_aws
    def test_get_upload_url_invalid_json(self):
        """Test upload URL request with invalid JSON body."""
        self._setup_mocks()
        
        event = {"body": "not-valid-json{"}
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
        assert "Invalid JSON" in body["error"]["message"]
    
    @mock_aws
    def test_get_upload_url_empty_body(self):
        """Test upload URL request with empty body."""
        self._setup_mocks()
        
        event = {"body": ""}
        response = handler(event, None)
        
        assert response["statusCode"] == 400
        body = json.loads(response["body"])
        assert body["success"] is False
    
    @mock_aws
    def test_get_upload_url_s3_key_format(self, sample_upload_request):
        """Test that S3 key follows expected format: user_id/image_id/filename."""
        self._setup_mocks()
        
        event = {"body": json.dumps(sample_upload_request)}
        response = handler(event, None)
        
        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        s3_key = body["data"]["s3_key"]
        
        # Verify S3 key format
        parts = s3_key.split("/")
        assert len(parts) == 3
        assert parts[0] == "user-123"  # user_id
        assert parts[2] == "test-image.png"  # filename
    
    @mock_aws
    def test_get_upload_url_all_content_types(self, sample_upload_request):
        """Test upload URL generation for all allowed content types."""
        self._setup_mocks()
        
        allowed_types = ["image/jpeg", "image/png", "image/gif", "image/webp"]
        
        for content_type in allowed_types:
            sample_upload_request["content_type"] = content_type
            event = {"body": json.dumps(sample_upload_request)}
            response = handler(event, None)
            
            assert response["statusCode"] == 201, f"Failed for {content_type}"
    
    def _setup_mocks(self):
        """Setup AWS mocks with GSI."""
        s3 = boto3.client("s3", region_name="ap-south-1")
        s3.create_bucket(
            Bucket="test-image-bucket",
            CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
        )
        
        dynamodb = boto3.resource("dynamodb", region_name="ap-south-1")
        dynamodb.create_table(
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

