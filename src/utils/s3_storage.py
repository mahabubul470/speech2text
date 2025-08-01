"""S3 storage utilities for SRT files."""

import os
import logging
from typing import Optional
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class S3Storage:
    """Handle S3 storage operations for SRT files."""
    
    def __init__(self):
        """Initialize S3 client with LocalStack support."""
        self.bucket_name = os.getenv('S3_BUCKET_NAME', 'asr-outputs')
        endpoint_url = os.getenv('LOCALSTACK_ENDPOINT')
        
        # Create S3 client
        self.s3_client = boto3.client(
            's3',
            endpoint_url=endpoint_url,
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID', 'test'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY', 'test'),
            region_name=os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
        )
        
        # Ensure bucket exists
        self._ensure_bucket_exists()
    
    def _ensure_bucket_exists(self):
        """Create bucket if it doesn't exist."""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
        except ClientError as e:
            error_code = int(e.response['Error']['Code'])
            if error_code == 404:
                try:
                    self.s3_client.create_bucket(Bucket=self.bucket_name)
                    logger.info(f"Created S3 bucket: {self.bucket_name}")
                except ClientError as create_error:
                    logger.error(f"Failed to create bucket: {create_error}")
                    raise
            else:
                logger.error(f"Error checking bucket: {e}")
                raise
    
    def upload_srt(self, project_id: str, srt_content: str) -> str:
        """Upload SRT content to S3.
        
        Args:
            project_id: The project identifier
            srt_content: The SRT file content
            
        Returns:
            The S3 object key
        """
        key = f"srt/{project_id}.srt"
        
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=srt_content.encode('utf-8'),
                ContentType='text/plain'
            )
            logger.info(f"Uploaded SRT to S3: {key}")
            return key
        except ClientError as e:
            logger.error(f"Failed to upload SRT to S3: {e}")
            raise
    
    def generate_presigned_url(self, key: str, expiry_seconds: int = 900) -> str:
        """Generate a presigned URL for downloading.
        
        Args:
            key: The S3 object key
            expiry_seconds: URL expiry time in seconds (default 15 minutes)
            
        Returns:
            The presigned URL
        """
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={
                    'Bucket': self.bucket_name,
                    'Key': key
                },
                ExpiresIn=expiry_seconds
            )
            return url
        except ClientError as e:
            logger.error(f"Failed to generate presigned URL: {e}")
            raise
    
    def get_srt(self, project_id: str) -> Optional[str]:
        """Retrieve SRT content from S3.
        
        Args:
            project_id: The project identifier
            
        Returns:
            The SRT content or None if not found
        """
        key = f"srt/{project_id}.srt"
        
        try:
            response = self.s3_client.get_object(
                Bucket=self.bucket_name,
                Key=key
            )
            return response['Body'].read().decode('utf-8')
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'NoSuchKey' or e.response['ResponseMetadata']['HTTPStatusCode'] == 404:
                logger.warning(f"SRT not found in S3: {key}")
                return None
            else:
                logger.error(f"Failed to get SRT from S3: {e}")
                raise