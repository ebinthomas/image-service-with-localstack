"""S3 service for image storage operations."""
import os
import boto3
from botocore.exceptions import ClientError
from typing import Optional, Dict, Any


class S3Service:
    """
    Service class for S3 operations.
    
    Handles image upload URL generation, downloads, and deletions.
    Supports LocalStack for local development.
    """
    
    def __init__(self, bucket_name: Optional[str] = None):
        """
        Initialize S3 service.
        
        Args:
            bucket_name: S3 bucket name. Defaults to S3_BUCKET_NAME env var.
        """
        self.bucket_name = bucket_name or os.environ.get("S3_BUCKET_NAME", "image-service-bucket")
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
        
        self.client = boto3.client("s3", **client_kwargs)
    
    def generate_presigned_upload_url(
        self,
        s3_key: str,
        content_type: str,
        expiration: int = 3600,
        max_size: int = 10 * 1024 * 1024,
    ) -> Dict[str, Any]:
        """
        Generate presigned POST URL for direct client upload to S3.
        
        Args:
            s3_key: S3 object key for the upload.
            content_type: Expected content type of the upload.
            expiration: URL expiration time in seconds.
            max_size: Maximum allowed file size in bytes.
            
        Returns:
            Dictionary containing 'url' and 'fields' for presigned POST.
            
        Raises:
            Exception: If URL generation fails.
        """
        try:
            # Define conditions for the presigned POST
            conditions = [
                {"Content-Type": content_type},
                ["content-length-range", 1, max_size],
            ]
            
            fields = {
                "Content-Type": content_type,
            }
            
            presigned_post = self.client.generate_presigned_post(
                Bucket=self.bucket_name,
                Key=s3_key,
                Fields=fields,
                Conditions=conditions,
                ExpiresIn=expiration,
            )
            
            return presigned_post
            
        except ClientError as e:
            raise Exception(f"Failed to generate presigned upload URL: {str(e)}")
    
    def generate_presigned_download_url(
        self,
        s3_key: str,
        expiration: int = 3600,
        response_content_disposition: Optional[str] = None,
    ) -> str:
        """
        Generate presigned URL for image download.
        
        Args:
            s3_key: S3 object key.
            expiration: URL expiration time in seconds.
            response_content_disposition: Optional Content-Disposition header value.
            
        Returns:
            Presigned URL string.
            
        Raises:
            Exception: If URL generation fails.
        """
        try:
            params: Dict[str, Any] = {
                "Bucket": self.bucket_name,
                "Key": s3_key,
            }
            
            if response_content_disposition:
                params["ResponseContentDisposition"] = response_content_disposition
            
            url = self.client.generate_presigned_url(
                "get_object",
                Params=params,
                ExpiresIn=expiration,
            )
            return url
            
        except ClientError as e:
            raise Exception(f"Failed to generate presigned download URL: {str(e)}")
    
    def delete_object(self, s3_key: str) -> bool:
        """
        Delete an object from S3.
        
        Args:
            s3_key: S3 object key to delete.
            
        Returns:
            True if deletion was successful.
            
        Raises:
            Exception: If deletion fails.
        """
        try:
            self.client.delete_object(
                Bucket=self.bucket_name,
                Key=s3_key,
            )
            return True
            
        except ClientError as e:
            raise Exception(f"Failed to delete object: {str(e)}")
    
    def head_object(self, s3_key: str) -> Dict[str, Any]:
        """
        Get object metadata from S3.
        
        Args:
            s3_key: S3 object key.
            
        Returns:
            Dictionary with object metadata.
            
        Raises:
            FileNotFoundError: If object doesn't exist.
            Exception: If operation fails.
        """
        try:
            response = self.client.head_object(
                Bucket=self.bucket_name,
                Key=s3_key,
            )
            return {
                "content_type": response.get("ContentType"),
                "content_length": response.get("ContentLength"),
                "last_modified": response.get("LastModified"),
                "etag": response.get("ETag"),
            }
            
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                raise FileNotFoundError(f"Object not found: {s3_key}")
            raise Exception(f"Failed to get object metadata: {str(e)}")
    
    def object_exists(self, s3_key: str) -> bool:
        """
        Check if an object exists in S3.
        
        Args:
            s3_key: S3 object key.
            
        Returns:
            True if object exists, False otherwise.
        """
        try:
            self.head_object(s3_key)
            return True
        except FileNotFoundError:
            return False

