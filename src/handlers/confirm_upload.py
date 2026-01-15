"""Lambda handler triggered by S3 upload events to confirm image upload."""
import urllib.parse
from typing import Dict, Any

from services.dynamodb_service import DynamoDBService
from models.image import ImageStatus


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle S3 PutObject event to confirm upload and update metadata.
    
    This Lambda is triggered by S3 when a new object is uploaded.
    It updates the metadata status from PENDING to COMPLETED and removes the TTL.
    
    S3 Event structure:
        {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "bucket-name"},
                        "object": {
                            "key": "user-id/image-id/filename.jpg",
                            "size": 12345
                        }
                    }
                }
            ]
        }
    """
    dynamodb_service = DynamoDBService()
    processed = 0
    errors = 0
    
    for record in event.get("Records", []):
        try:
            # Get S3 object info from event
            s3_info = record.get("s3", {})
            bucket = s3_info.get("bucket", {}).get("name")
            s3_key = urllib.parse.unquote_plus(
                s3_info.get("object", {}).get("key", "")
            )
            size_bytes = s3_info.get("object", {}).get("size", 0)
            
            if not s3_key:
                print("No S3 key in event record, skipping")
                continue
            
            # Extract image_id from S3 key (format: user_id/image_id/filename)
            parts = s3_key.split("/")
            if len(parts) < 3:
                print(f"Invalid S3 key format: {s3_key}")
                continue
            
            image_id = parts[1]
            
            # Get existing metadata
            metadata = dynamodb_service.get_metadata(image_id)
            if not metadata:
                print(f"Metadata not found for image_id: {image_id}")
                continue
            
            # Only update if status is PENDING
            if metadata.status != ImageStatus.PENDING:
                print(f"Image {image_id} is not PENDING (status: {metadata.status}), skipping")
                continue
            
            # Mark as completed (removes TTL so it won't be deleted)
            metadata.mark_completed(size_bytes=size_bytes)
            dynamodb_service.save_metadata(metadata)
            
            print(f"Confirmed upload: image_id={image_id}, size={size_bytes} bytes, bucket={bucket}")
            processed += 1
            
        except Exception as e:
            print(f"Error processing record: {str(e)}")
            errors += 1
            continue
    
    return {
        "statusCode": 200,
        "body": {
            "processed": processed,
            "errors": errors,
        },
    }

