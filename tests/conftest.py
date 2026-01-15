"""Pytest fixtures for unit tests."""
import os
import sys
import json
import base64
import pytest
import boto3
from moto import mock_aws

# Add src to path for imports (both project root and src/ for SAM-style imports)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Set test environment variables before importing modules
os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
os.environ["AWS_SECURITY_TOKEN"] = "testing"
os.environ["AWS_SESSION_TOKEN"] = "testing"
os.environ["AWS_DEFAULT_REGION"] = "ap-south-1"
os.environ["AWS_REGION"] = "ap-south-1"
os.environ["S3_BUCKET_NAME"] = "test-image-bucket"
os.environ["DYNAMODB_TABLE_NAME"] = "test-image-metadata"
os.environ["CDN_DOMAIN"] = ""  # Empty for local testing


@pytest.fixture
def aws_credentials():
    """Mocked AWS Credentials for moto."""
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "ap-south-1"


@pytest.fixture
def mock_s3(aws_credentials):
    """Create mock S3 bucket."""
    with mock_aws():
        conn = boto3.client("s3", region_name="ap-south-1")
        conn.create_bucket(
            Bucket="test-image-bucket",
            CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
        )
        yield conn


@pytest.fixture
def mock_dynamodb(aws_credentials):
    """Create mock DynamoDB table with GSI."""
    with mock_aws():
        conn = boto3.resource("dynamodb", region_name="ap-south-1")
        table = conn.create_table(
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
        yield table


@pytest.fixture
def mock_aws_services(aws_credentials):
    """Combined AWS mock fixture for both S3 and DynamoDB with GSI."""
    with mock_aws():
        # Create S3 bucket
        s3 = boto3.client("s3", region_name="ap-south-1")
        s3.create_bucket(
            Bucket="test-image-bucket",
            CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
        )
        
        # Create DynamoDB table with GSI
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
        
        yield {"s3": s3, "dynamodb": table}


@pytest.fixture
def sample_image_data():
    """Sample base64 encoded image data (minimal valid PNG - 1x1 pixel)."""
    # Minimal valid PNG (1x1 transparent pixel)
    png_data = bytes([
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0x00, 0x00, 0x0D,
        0x49, 0x48, 0x44, 0x52, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
        0x08, 0x06, 0x00, 0x00, 0x00, 0x1F, 0x15, 0xC4, 0x89, 0x00, 0x00, 0x00,
        0x0A, 0x49, 0x44, 0x41, 0x54, 0x78, 0x9C, 0x63, 0x00, 0x01, 0x00, 0x00,
        0x05, 0x00, 0x01, 0x0D, 0x0A, 0x2D, 0xB4, 0x00, 0x00, 0x00, 0x00, 0x49,
        0x45, 0x4E, 0x44, 0xAE, 0x42, 0x60, 0x82
    ])
    return base64.b64encode(png_data).decode("utf-8")


@pytest.fixture
def sample_upload_request():
    """Sample request body for upload URL generation."""
    return {
        "user_id": "user-123",
        "filename": "test-image.png",
        "content_type": "image/png",
        "file_size": 1024,
        "tags": ["nature", "landscape"],
        "description": "A beautiful landscape photo",
    }


@pytest.fixture
def sample_api_event(sample_upload_request):
    """Sample API Gateway event for upload URL request."""
    return {
        "body": json.dumps(sample_upload_request),
        "isBase64Encoded": False,
        "httpMethod": "POST",
        "path": "/images/upload-url",
        "pathParameters": None,
        "queryStringParameters": None,
        "headers": {
            "Content-Type": "application/json",
        },
    }


@pytest.fixture
def sample_get_event():
    """Sample API Gateway event for get image request."""
    return {
        "body": None,
        "isBase64Encoded": False,
        "httpMethod": "GET",
        "path": "/images/test-image-id",
        "pathParameters": {"image_id": "test-image-id"},
        "queryStringParameters": None,
        "headers": {},
    }


@pytest.fixture
def sample_list_event():
    """Sample API Gateway event for list images request."""
    return {
        "body": None,
        "isBase64Encoded": False,
        "httpMethod": "GET",
        "path": "/images",
        "pathParameters": None,
        "queryStringParameters": None,
        "headers": {},
    }


@pytest.fixture
def sample_delete_event():
    """Sample API Gateway event for delete image request."""
    return {
        "body": None,
        "isBase64Encoded": False,
        "httpMethod": "DELETE",
        "path": "/images/test-image-id",
        "pathParameters": {"image_id": "test-image-id"},
        "queryStringParameters": None,
        "headers": {},
    }


@pytest.fixture
def sample_s3_event():
    """Sample S3 event for upload confirmation."""
    return {
        "Records": [
            {
                "eventSource": "aws:s3",
                "eventName": "ObjectCreated:Put",
                "s3": {
                    "bucket": {"name": "test-image-bucket"},
                    "object": {
                        "key": "user-123/test-image-id/test-image.png",
                        "size": 1024,
                    },
                },
            }
        ]
    }

