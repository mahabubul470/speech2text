"""Tests for S3 storage and download functionality."""

import os
import pytest
from unittest.mock import patch, MagicMock
from moto import mock_aws
import boto3

from src.utils.s3_storage import S3Storage
from src.app import create_app


@mock_aws
class TestS3Storage:
    """Test S3 storage functionality."""
    
    def setup_method(self, method):
        """Set up test environment."""
        os.environ['S3_BUCKET_NAME'] = 'test-asr-outputs'
        os.environ['AWS_ACCESS_KEY_ID'] = 'test'
        os.environ['AWS_SECRET_ACCESS_KEY'] = 'test'
        os.environ['AWS_DEFAULT_REGION'] = 'us-east-1'
        
    def test_upload_srt(self):
        """Test uploading SRT content to S3."""
        storage = S3Storage()
        project_id = "test_project_123"
        srt_content = """1
00:00:00,000 --> 00:00:02,500
Hello, this is a test.

2
00:00:02,500 --> 00:00:05,000
Testing SRT upload to S3.
"""
        
        # Upload SRT
        key = storage.upload_srt(project_id, srt_content)
        
        # Verify the key format
        assert key == f"srt/{project_id}.srt"
        
        # Verify content was uploaded
        retrieved_content = storage.get_srt(project_id)
        assert retrieved_content == srt_content
    
    def test_generate_presigned_url(self):
        """Test generating presigned URL."""
        storage = S3Storage()
        
        # Upload test content first
        project_id = "test_url_123"
        storage.upload_srt(project_id, "Test SRT content")
        
        # Generate presigned URL
        key = f"srt/{project_id}.srt"
        url = storage.generate_presigned_url(key)
        
        # Verify URL format
        assert url.startswith("https://")
        assert "test-asr-outputs" in url
        assert key in url
        # Check expiry is in URL (moto uses Expires instead of X-Amz-Expires)
        assert "Expires=" in url
    
    def test_get_srt_not_found(self):
        """Test retrieving non-existent SRT."""
        storage = S3Storage()
        
        # Try to get non-existent SRT
        result = storage.get_srt("non_existent_project")
        assert result is None


class TestDownloadEndpoint:
    """Test the download endpoint."""
    
    def setup_method(self, method):
        """Set up test client."""
        os.environ['FLASK_ENV'] = 'testing'
        os.environ['WHISPER_PROVIDER'] = 'faster-whisper'
        self.app = create_app()
        self.client = self.app.test_client()
    
    @mock_aws
    def test_download_endpoint_success(self):
        """Test successful download URL generation."""
        # First upload some content
        storage = S3Storage()
        project_id = "download_test_123"
        storage.upload_srt(project_id, "Test SRT for download")
        
        # Request download URL
        key = f"srt/{project_id}.srt"
        response = self.client.get(f'/download?key={key}')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert 'url' in data
        assert data['expiry_seconds'] == 900
        assert data['key'] == key
    
    def test_download_endpoint_missing_key(self):
        """Test download endpoint with missing key parameter."""
        response = self.client.get('/download')
        
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
        assert "Missing 'key' parameter" in data['error']
    
    @patch('src.utils.s3_storage.S3Storage.generate_presigned_url')
    def test_download_endpoint_s3_error(self, mock_generate):
        """Test download endpoint when S3 fails."""
        # Mock S3 error
        mock_generate.side_effect = Exception("S3 connection failed")
        
        response = self.client.get('/download?key=srt/test.srt')
        
        assert response.status_code == 500
        data = response.get_json()
        assert data['success'] is False
        assert "Failed to generate download URL" in data['error']


@mock_aws
class TestIntegrationWithUpload:
    """Test integration between upload and download."""
    
    def setup_method(self, method):
        """Set up test environment."""
        os.environ['FLASK_ENV'] = 'testing'
        os.environ['WHISPER_PROVIDER'] = 'faster-whisper'
        os.environ['S3_BUCKET_NAME'] = 'test-asr-outputs'
        self.app = create_app()
        self.client = self.app.test_client()
    
    @patch('utils.video_utils.transcribe_local')
    def test_upload_and_download_flow(self, mock_transcribe):
        """Test complete flow: upload audio, create SRT, download."""
        # Mock transcription
        mock_transcribe.return_value = {
            "text": "Test transcription",
            "segments": [{
                "id": 0,
                "start": 0.0,
                "end": 2.0,
                "text": "Test transcription",
                "words": []
            }]
        }
        
        # Upload audio
        project_id = "integration_test_123"
        from io import BytesIO
        audio_data = BytesIO(b'fake audio data')
        response = self.client.post(
            f'/build_srt_file/{project_id}',
            data={'audio': (audio_data, 'test.mp3')}
        )
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        
        # Request download URL
        key = f"srt/{project_id}.srt"
        response = self.client.get(f'/download?key={key}')
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert 'url' in data
        
        # Verify SRT content exists in S3
        storage = S3Storage()
        srt_content = storage.get_srt(project_id)
        assert srt_content is not None
        assert "Test transcription" in srt_content