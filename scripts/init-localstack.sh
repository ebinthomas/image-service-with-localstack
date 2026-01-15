#!/bin/bash
# LocalStack initialization script
# This script runs automatically when LocalStack starts

set -e

echo "=== Initializing LocalStack resources ==="

# Wait for LocalStack to be ready
echo "Waiting for LocalStack services..."
sleep 5

# Set AWS credentials for LocalStack
export AWS_ACCESS_KEY_ID=test
export AWS_SECRET_ACCESS_KEY=test
export AWS_DEFAULT_REGION=ap-south-1

ENDPOINT_URL="http://localhost:4566"

# Create S3 bucket
echo "Creating S3 bucket..."
awslocal s3 mb s3://image-service-bucket --region ap-south-1 || true

# Configure CORS for the bucket
echo "Configuring S3 CORS..."
awslocal s3api put-bucket-cors --bucket image-service-bucket --cors-configuration '{
    "CORSRules": [
        {
            "AllowedHeaders": ["*"],
            "AllowedMethods": ["GET", "PUT", "POST", "DELETE", "HEAD"],
            "AllowedOrigins": ["*"],
            "MaxAgeSeconds": 3000
        }
    ]
}' || true

# Create DynamoDB table with GSI
echo "Creating DynamoDB table with UserIdIndex GSI..."
awslocal dynamodb create-table \
    --table-name image-metadata \
    --attribute-definitions \
        AttributeName=image_id,AttributeType=S \
        AttributeName=user_id,AttributeType=S \
        AttributeName=created_at,AttributeType=S \
    --key-schema \
        AttributeName=image_id,KeyType=HASH \
    --global-secondary-indexes \
        '[{
            "IndexName": "UserIdIndex",
            "KeySchema": [
                {"AttributeName": "user_id", "KeyType": "HASH"},
                {"AttributeName": "created_at", "KeyType": "RANGE"}
            ],
            "Projection": {"ProjectionType": "ALL"}
        }]' \
    --billing-mode PAY_PER_REQUEST \
    --region ap-south-1 || true

# Enable TTL on DynamoDB table
echo "Enabling TTL on DynamoDB table..."
awslocal dynamodb update-time-to-live \
    --table-name image-metadata \
    --time-to-live-specification Enabled=true,AttributeName=ttl \
    --region ap-south-1 || true

echo "=== LocalStack initialization complete ==="
echo ""
echo "Resources created:"
echo "  - S3 Bucket: image-service-bucket"
echo "  - DynamoDB Table: image-metadata"
echo ""
echo "Endpoint URL: $ENDPOINT_URL"

