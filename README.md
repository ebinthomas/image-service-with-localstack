# Image Service API

A serverless image upload and storage service built with AWS Lambda, API Gateway, S3, DynamoDB, and CloudFront CDN. Similar to Instagram's backend for image management.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              IMAGE SERVICE ARCHITECTURE                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   UPLOAD FLOW:                                                                   │
│   ┌────────┐     POST /images/upload-url      ┌─────────────┐                   │
│   │ Client │ ─────────────────────────────────►│ API Gateway │                   │
│   └────────┘                                   └──────┬──────┘                   │
│       │                                               │                          │
│       │                                               ▼                          │
│       │                                        ┌─────────────┐                   │
│       │                                        │   Lambda    │                   │
│       │                                        │ GetUploadURL│                   │
│       │                                        └──────┬──────┘                   │
│       │                                               │                          │
│       │          ┌────────────────────────────────────┼─────────────────┐       │
│       │          │                                    │                 │        │
│       │          ▼                                    ▼                 │        │
│       │   ┌─────────────┐                      ┌─────────────┐         │        │
│       │   │  DynamoDB   │                      │   S3        │         │        │
│       │   │  (PENDING)  │                      │ Presigned   │         │        │
│       │   │  + TTL      │                      │    URL      │         │        │
│       │   └─────────────┘                      └──────┬──────┘         │        │
│       │                                               │                 │        │
│       │◄──────────────────────────────────────────────┘                 │        │
│       │         Return presigned URL + image_id                         │        │
│       │                                                                 │        │
│       │         PUT (direct upload to S3)                               │        │
│       │─────────────────────────────────────────────────────────────────►        │
│       │                                                                 │        │
│       │                                        ┌─────────────┐          │        │
│       │                               Trigger  │   Lambda    │          │        │
│       │                              ─────────►│ConfirmUpload│          │        │
│       │                                        └──────┬──────┘          │        │
│       │                                               │                 │        │
│       │                                               ▼                 │        │
│       │                                        ┌─────────────┐          │        │
│       │                                        │  DynamoDB   │          │        │
│       │                                        │ (COMPLETED) │          │        │
│       │                                        │ TTL removed │          │        │
│       │                                        └─────────────┘          │        │
│       │                                                                          │
│   DOWNLOAD FLOW:                                                                 │
│   ┌────────┐      GET /images/{id}            ┌─────────────┐                   │
│   │ Client │ ─────────────────────────────────►│ API Gateway │                   │
│   └────────┘                                   └──────┬──────┘                   │
│       │                                               │                          │
│       │                                               ▼                          │
│       │                                        ┌─────────────┐                   │
│       │                                        │   Lambda    │                   │
│       │                                        │  GetImage   │                   │
│       │                                        └──────┬──────┘                   │
│       │                                               │                          │
│       │◄──────────────────────────────────────────────┘                          │
│       │         Return CDN URL (or 302 redirect)                                 │
│       │                                                                          │
│       │         GET image from CDN                   ┌─────────────┐             │
│       │─────────────────────────────────────────────►│ CloudFront  │             │
│       │                                              │    CDN      │             │
│       │◄─────────────────────────────────────────────┤  (cached)   │             │
│       │         Image data                           └──────┬──────┘             │
│       │                                                     │ cache miss         │
│       │                                                     ▼                    │
│       │                                              ┌─────────────┐             │
│       │                                              │     S3      │             │
│       │                                              │   Bucket    │             │
│       │                                              └─────────────┘             │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

## Features

- **Presigned URL Uploads**: Direct client-to-S3 uploads without Lambda payload limits
- **CDN Delivery**: CloudFront integration for fast, global image delivery
- **Automatic Cleanup**: TTL-based cleanup of abandoned uploads
- **Flexible Filtering**: Filter images by user_id, tags, and content_type
- **Multiple Access Modes**: JSON response, HTTP redirect, or forced download

## Prerequisites

- Python 3.11+
- Docker & Docker Compose
- AWS CLI
- AWS SAM CLI
- LocalStack (for local development)

## Quick Start

### 1. Clone and Install Dependencies

```bash
# Install development dependencies
make install-dev
```

### 2. Start LocalStack

```bash
# Start LocalStack and initialize resources
make setup-local
```

### 3. Run Tests

```bash
# Run all tests
make test

# Run tests with coverage
make test-cov
```

### 4. Start Local API

```bash
# Start SAM local API
make deploy-local
```

The API will be available at `http://localhost:3000`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/images/upload-url` | Get presigned URL for image upload |
| `GET` | `/images` | List images with filters |
| `GET` | `/images/{image_id}` | Get image metadata and URL |
| `GET` | `/images/{image_id}/view` | Redirect to image (for `<img>` tags) |
| `GET` | `/images/{image_id}/download` | Force download image |
| `DELETE` | `/images/{image_id}` | Delete image |

## API Documentation

### 1. Get Upload URL

Generate a presigned URL for direct S3 upload.

**Request:**
```http
POST /images/upload-url
Content-Type: application/json

{
    "user_id": "user-123",
    "filename": "vacation.jpg",
    "content_type": "image/jpeg",
    "file_size": 1048576,
    "tags": ["vacation", "beach"],
    "description": "Beach sunset photo"
}
```

**Required Fields:**
- `user_id` (string): User identifier
- `filename` (string): Original filename
- `content_type` (string): MIME type (image/jpeg, image/png, image/gif, image/webp)

**Optional Fields:**
- `file_size` (integer): Expected file size in bytes
- `tags` (array): List of tags for filtering
- `description` (string): Image description

**Response (201 Created):**
```json
{
    "success": true,
    "data": {
        "image_id": "550e8400-e29b-41d4-a716-446655440000",
        "upload_url": "https://s3.amazonaws.com/bucket-name",
        "upload_fields": {
            "key": "user-123/550e8400.../vacation.jpg",
            "Content-Type": "image/jpeg",
            "policy": "eyJleH...",
            "x-amz-signature": "abc123..."
        },
        "expires_in": 3600,
        "s3_key": "user-123/550e8400.../vacation.jpg"
    }
}
```

**Upload to S3:**
```bash
# Use the presigned POST URL to upload directly to S3
curl -X POST "${upload_url}" \
    -F "key=${upload_fields.key}" \
    -F "Content-Type=${upload_fields.Content-Type}" \
    -F "policy=${upload_fields.policy}" \
    -F "x-amz-signature=${upload_fields.x-amz-signature}" \
    -F "file=@/path/to/vacation.jpg"
```

---

### 2. List Images

List images with optional filters.

**Request:**
```http
GET /images?user_id=user-123&tags=vacation,beach&content_type=image/jpeg&limit=20
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| `user_id` | string | Filter by user ID |
| `tags` | string | Comma-separated tags (OR condition) |
| `content_type` | string | Filter by MIME type |
| `limit` | integer | Max results (default: 100, max: 1000) |
| `next_token` | string | Pagination token |

**Response (200 OK):**
```json
{
    "success": true,
    "data": {
        "images": [
            {
                "image_id": "550e8400-e29b-41d4-a716-446655440000",
                "user_id": "user-123",
                "filename": "vacation.jpg",
                "content_type": "image/jpeg",
                "size_bytes": 1048576,
                "tags": ["vacation", "beach"],
                "description": "Beach sunset photo",
                "status": "COMPLETED",
                "created_at": "2024-01-15T10:30:00Z"
            }
        ],
        "count": 1,
        "next_token": "eyJpbWFnZV9pZCI6Ii4uLiJ9"
    }
}
```

---

### 3. Get Image

Get image metadata and access URL.

**Request:**
```http
GET /images/{image_id}
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| `metadata_only` | boolean | Return only metadata (no URL) |
| `redirect` | boolean | Return HTTP 302 redirect to CDN |
| `download` | boolean | Return redirect with Content-Disposition: attachment |

**Response - Default (200 OK):**
```json
{
    "success": true,
    "data": {
        "metadata": {
            "image_id": "550e8400-e29b-41d4-a716-446655440000",
            "user_id": "user-123",
            "filename": "vacation.jpg",
            "content_type": "image/jpeg",
            "size_bytes": 1048576,
            "tags": ["vacation", "beach"],
            "status": "COMPLETED",
            "created_at": "2024-01-15T10:30:00Z"
        },
        "url": "https://d1234.cloudfront.net/user-123/550e8400.../vacation.jpg",
        "urls": {
            "original": "https://d1234.cloudfront.net/user-123/550e8400.../vacation.jpg",
            "download": "https://d1234.cloudfront.net/user-123/550e8400.../vacation.jpg?response-content-disposition=..."
        }
    }
}
```

**Response - Redirect (302 Found):**
```http
HTTP/1.1 302 Found
Location: https://d1234.cloudfront.net/user-123/550e8400.../vacation.jpg
Cache-Control: private, max-age=300
```

---

### 4. View Image (Redirect)

Direct redirect to image URL. Ideal for `<img src="">` tags.

**Request:**
```http
GET /images/{image_id}/view
```

**Response (302 Found):**
```http
HTTP/1.1 302 Found
Location: https://d1234.cloudfront.net/user-123/550e8400.../vacation.jpg
Cache-Control: public, max-age=3600
```

**HTML Usage:**
```html
<img src="https://api.example.com/images/550e8400.../view" alt="Vacation">
```

---

### 5. Download Image

Redirect to image with `Content-Disposition: attachment` header.

**Request:**
```http
GET /images/{image_id}/download
```

**Response (302 Found):**
```http
HTTP/1.1 302 Found
Location: https://d1234.cloudfront.net/user-123/550e8400.../vacation.jpg?response-content-disposition=attachment%3B%20filename%3Dvacation.jpg
```

---

### 6. Delete Image

Delete an image and its metadata.

**Request:**
```http
DELETE /images/{image_id}
```

**Response (200 OK):**
```json
{
    "success": true,
    "data": {
        "message": "Image deleted successfully",
        "image_id": "550e8400-e29b-41d4-a716-446655440000"
    }
}
```

---

## Error Responses

All errors follow a consistent format:

```json
{
    "success": false,
    "error": {
        "message": "Human-readable error message",
        "code": "ERROR_CODE"
    }
}
```

**Common Error Codes:**

| Status | Code | Description |
|--------|------|-------------|
| 400 | `VALIDATION_ERROR` | Invalid request parameters |
| 404 | `NOT_FOUND` | Image not found |
| 404 | `UPLOAD_PENDING` | Image upload not completed |
| 500 | - | Internal server error |

---

## Testing with cURL

### Complete Upload Flow

```bash
# 1. Get presigned upload URL
RESPONSE=$(curl -s -X POST http://localhost:3000/images/upload-url \
    -H "Content-Type: application/json" \
    -d '{
        "user_id": "user-123",
        "filename": "test.jpg",
        "content_type": "image/jpeg",
        "tags": ["test"]
    }')

echo $RESPONSE | jq .

# Extract values
IMAGE_ID=$(echo $RESPONSE | jq -r '.data.image_id')
UPLOAD_URL=$(echo $RESPONSE | jq -r '.data.upload_url')

# 2. Upload image directly to S3
# (In real scenario, use the presigned POST fields)

# 3. List images
curl -s "http://localhost:3000/images?user_id=user-123" | jq .

# 4. Get image details
curl -s "http://localhost:3000/images/$IMAGE_ID" | jq .

# 5. Delete image
curl -s -X DELETE "http://localhost:3000/images/$IMAGE_ID" | jq .
```

---

## Project Structure

```
image-service/
├── src/
│   ├── handlers/              # Lambda function handlers
│   │   ├── get_upload_url.py  # Generate presigned upload URL
│   │   ├── confirm_upload.py  # S3 event handler
│   │   ├── list_images.py     # List images with filters
│   │   ├── get_image.py       # Get image metadata/URL
│   │   ├── view_image.py      # Redirect to image
│   │   ├── download_image.py  # Force download redirect
│   │   └── delete_image.py    # Delete image
│   ├── services/              # AWS service wrappers
│   │   ├── s3_service.py      # S3 operations
│   │   └── dynamodb_service.py # DynamoDB operations
│   ├── models/                # Data models
│   │   └── image.py           # ImageMetadata model
│   └── utils/                 # Utilities
│       ├── response.py        # API response helpers
│       └── validators.py      # Input validation
├── tests/                     # Unit tests
├── events/                    # Sample Lambda events
├── scripts/                   # Setup scripts
├── template.yaml              # SAM template
├── docker-compose.yml         # LocalStack setup
├── Makefile                   # Build commands
└── README.md                  # This file
```

---

## Development

### Available Make Commands

```bash
make help              # Show all commands
make install-dev       # Install dependencies
make test              # Run tests
make test-cov          # Run tests with coverage
make lint              # Run linters
make format            # Format code
make setup-local       # Start LocalStack
make deploy-local      # Start local API
make clean             # Clean build artifacts
```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `S3_BUCKET_NAME` | S3 bucket for images | `image-service-bucket` |
| `DYNAMODB_TABLE_NAME` | DynamoDB table | `image-metadata` |
| `CDN_DOMAIN` | CloudFront domain | (empty for local) |
| `AWS_REGION` | AWS region | `ap-south-1` |
| `AWS_ENDPOINT_URL` | LocalStack endpoint | (empty for AWS) |

---

## Deployment

### Deploy to AWS

```bash
# Validate template
sam validate

# Build
sam build

# Deploy (guided)
sam deploy --guided

# Deploy with parameters
sam deploy \
    --stack-name image-service-prod \
    --parameter-overrides Environment=prod EnableCDN=true \
    --capabilities CAPABILITY_IAM
```

### CloudFormation Outputs

After deployment:
- `ApiEndpoint`: API Gateway URL
- `ImageBucketName`: S3 bucket name
- `MetadataTableName`: DynamoDB table name
- `CloudFrontDomain`: CDN domain (if enabled)
- `ImageBaseUrl`: Base URL for images

---

## Security (Authentication & Authorization)

The current implementation does not include authentication for simplicity. In production, **authentication** should be handled at the **API Gateway layer** using Cognito User Pools or a Lambda Authorizer to validate JWT tokens. Once authenticated, user claims (user ID, email, roles) are passed to Lambda via `event.requestContext.authorizer`. **Authorization** (permission checks) should be implemented in the **Lambda handlers** to enforce business rules—for example, ensuring users can only access/delete their own images, or that `user_id` in requests matches the authenticated user. Admin roles could bypass ownership checks for moderation purposes.

---

## Scaling Considerations

The current implementation uses DynamoDB Scan with FilterExpression for tag-based searches, which is suitable for small datasets but becomes expensive at scale. For Instagram-scale production deployment, we recommend a multi-tier architecture: **DynamoDB with DAX** as the source of truth for metadata (providing microsecond-latency caching for primary key and GSI queries), **OpenSearch** for tag and full-text search (using DynamoDB Streams CDC to maintain an inverted index that enables O(1) tag lookups), and **Redis ElastiCache** for caching popular query results, trending tags, and rate limiting. The CDC pipeline would use DynamoDB Streams to trigger a Lambda function that indexes documents in OpenSearch and invalidates Redis caches in near real-time. Query routing would direct `image_id` lookups and `user_id` filters to DynamoDB/DAX (efficient), while tag searches and full-text queries would be routed to OpenSearch with Redis as the first cache layer. For hot partition mitigation (celebrity users with millions of images), write sharding can distribute data across multiple partitions with scatter-gather reads.

---

## License

MIT

