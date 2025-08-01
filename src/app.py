"""Flask application for ASR fallback demo.

This module provides a simple Flask application to demonstrate
the ASR provider switching functionality.
"""

import logging
import os
from typing import Any

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from utils.video_utils import build_srt_file_callable
from utils.s3_storage import S3Storage

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def load_env_vars() -> None:
    """Load environment variables from .env files."""
    env = os.getenv("FLASK_ENV", "development")

    if env == "development":
        load_dotenv("dev.env")
    elif env == "testing":
        load_dotenv("test.env")
    else:
        load_dotenv()

    # Log configuration
    logger.info("Environment: %s", env)
    logger.info("WHISPER_PROVIDER: %s", os.getenv('WHISPER_PROVIDER', 'not set'))


def download_model_on_startup() -> None:
    """Download the faster-whisper model on startup if not already cached."""
    provider = os.getenv("WHISPER_PROVIDER", "auto")
    if provider in ["faster-whisper", "auto"]:
        try:
            logger.info("Checking/downloading faster-whisper model...")
            from faster_whisper import WhisperModel
            # This will download the model if not already cached
            model = WhisperModel("tiny", device="cpu", compute_type="int8")
            logger.info("✓ Model ready!")
        except Exception as e:
            logger.warning(f"Failed to pre-download model: {e}")


def create_app() -> Flask:
    """Create and configure the Flask application.

    Returns:
        Configured Flask application instance.
    """
    app = Flask(__name__)

    # Load environment variables
    load_env_vars()
    
    # Download model on startup
    download_model_on_startup()

    # Configure app
    app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100MB max file size

    @app.route("/health", methods=["GET"])
    def health_check() -> dict[str, Any]:
        """Health check endpoint."""
        return jsonify({
            "status": "healthy",
            "whisper_provider": os.getenv("WHISPER_PROVIDER", "not set"),
        })

    @app.route("/build_srt_file/<project_id>", methods=["POST"])
    def build_srt_file(project_id: str) -> Any:
        """Build SRT file for a project.

        Args:
            project_id: The project identifier.

        Returns:
            JSON response with success status and message.
        """
        try:
            # Get audio data from request
            if "audio" not in request.files:
                return jsonify({
                    "success": False,
                    "error": "No audio file provided",
                }), 400

            audio_file = request.files["audio"]
            
            # Validate file
            if audio_file.filename == '':
                return jsonify({
                    "success": False,
                    "error": "No file selected",
                }), 400
            
            # Check file extension
            allowed_extensions = {'.mp3', '.wav', '.m4a', '.mp4', '.mpeg', '.mpga', '.webm'}
            file_ext = os.path.splitext(audio_file.filename)[1].lower()
            if file_ext not in allowed_extensions:
                return jsonify({
                    "success": False,
                    "error": f"Invalid file type. Allowed types: {', '.join(allowed_extensions)}",
                }), 400
            
            # Check file size (already handled by MAX_CONTENT_LENGTH, but let's be explicit)
            audio_file.seek(0, os.SEEK_END)
            file_size = audio_file.tell()
            audio_file.seek(0)  # Reset to beginning
            
            if file_size == 0:
                return jsonify({
                    "success": False,
                    "error": "Uploaded file is empty",
                }), 400
            
            if file_size > app.config["MAX_CONTENT_LENGTH"]:
                return jsonify({
                    "success": False,
                    "error": f"File too large. Maximum size: {app.config['MAX_CONTENT_LENGTH'] / (1024*1024)}MB",
                }), 400
            
            audio_bytes = audio_file.read()

            # Mock status update function
            def update_status(status: str) -> None:
                logger.info("Project %s status updated to: %s", project_id, status)

            # Process the audio
            success, message = build_srt_file_callable(
                project_id,
                audio_bytes,
                update_status,
            )

            if success:
                return jsonify({
                    "success": True,
                    "message": message,
                    "project_id": project_id,
                }), 200
            return jsonify({
                "success": False,
                "error": message,
            }), 500

        except Exception as e:
            logger.exception("Error processing request")
            return jsonify({
                "success": False,
                "error": f"Internal server error: {e!s}",
            }), 500

    @app.route("/download", methods=["GET"])
    def download_srt() -> Any:
        """Generate presigned URL for SRT download.
        
        Query parameters:
            key: S3 object key (e.g., 'srt/project123.srt')
            
        Returns:
            JSON response with presigned URL or error.
        """
        try:
            # Get the key from query parameters
            key = request.args.get('key')
            if not key:
                return jsonify({
                    "success": False,
                    "error": "Missing 'key' parameter"
                }), 400
            
            # Initialize S3 storage
            s3_storage = S3Storage()
            
            # Generate presigned URL with 15-minute expiry
            presigned_url = s3_storage.generate_presigned_url(key, expiry_seconds=900)
            
            return jsonify({
                "success": True,
                "url": presigned_url,
                "expiry_seconds": 900,
                "key": key
            }), 200
            
        except Exception as e:
            logger.exception("Error generating presigned URL")
            return jsonify({
                "success": False,
                "error": f"Failed to generate download URL: {str(e)}"
            }), 500

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("APP_PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
