"""Video utility functions with ASR provider switching.

This module handles video processing and transcription with support
for multiple ASR providers (OpenAI, faster-whisper, auto).
"""

import json
import logging
import os
from typing import Any

import requests

from .asr_local import transcribe_local
from .s3_storage import S3Storage

logger = logging.getLogger(__name__)


def get_whisper_srt(f_name: str, audio_bytes: bytes) -> bytes:
    """Get SRT transcription using configured whisper provider.

    Args:
        f_name: Filename (used for logging/context).
        audio_bytes: Audio data in bytes format.

    Returns:
        Transcription result in OpenAI verbose_json format as bytes.

    Raises:
        Exception: If transcription fails with all available providers.
    """
    provider = os.getenv("WHISPER_PROVIDER", "auto")

    logger.info("Using whisper provider: %s for file: %s", provider, f_name)

    if provider == "openai":
        return _transcribe_with_openai(audio_bytes)
    if provider == "faster-whisper":
        result = transcribe_local(audio_bytes)
        return json.dumps(result).encode("utf-8")
    if provider == "auto":
        try:
            logger.info("Attempting OpenAI transcription first...")
            return _transcribe_with_openai(audio_bytes)
        except Exception as e:
            logger.warning("OpenAI transcription failed: %s, falling back to local", str(e))
            result = transcribe_local(audio_bytes)
            return json.dumps(result).encode("utf-8")
    else:
        raise ValueError(f"Unknown WHISPER_PROVIDER: {provider}")


def _transcribe_with_openai(audio_bytes: bytes) -> bytes:
    """Transcribe audio using OpenAI Whisper API.

    Args:
        audio_bytes: Audio data in bytes format.

    Returns:
        Transcription result in verbose_json format as bytes.

    Raises:
        Exception: If OpenAI API call fails.
    """
    api_key = os.getenv("OPEN_AI_KEY")
    if not api_key:
        raise ValueError("OPEN_AI_KEY environment variable not set")

    headers = {
        "Authorization": f"Bearer {api_key}",
    }

    files = {
        "file": ("audio.mp3", audio_bytes, "audio/mpeg"),
    }

    data = {
        "model": "whisper-1",
        "response_format": "verbose_json",
    }

    try:
        response = requests.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers=headers,
            files=files,
            data=data,
            timeout=300,  # 5 minute timeout
        )
        response.raise_for_status()
        return response.content
    except requests.exceptions.RequestException:
        logger.exception("OpenAI API request failed")
        raise


def build_srt_file_callable(
    project_id: str, audio_bytes: bytes, update_status_func: Any
) -> tuple[bool, str]:
    """Build SRT file for a project.

    This is a simplified version of the actual function that would exist
    in the real codebase. It demonstrates the integration point.

    Args:
        project_id: The project identifier.
        audio_bytes: Audio data to transcribe.
        update_status_func: Function to update project status.

    Returns:
        Tuple of (success: bool, message: str).
    """
    try:
        # Get transcription using configured provider
        verbose_json_bytes = get_whisper_srt(f"project_{project_id}", audio_bytes)

        # Parse the result
        transcription_data = json.loads(verbose_json_bytes)

        # Convert to SRT format (simplified)
        srt_content = _convert_to_srt(transcription_data)

        # Upload to S3
        try:
            s3_storage = S3Storage()
            s3_key = s3_storage.upload_srt(project_id, srt_content)
            logger.info(f"SRT uploaded to S3 with key: {s3_key}")
        except Exception as s3_error:
            logger.warning(f"Failed to upload to S3: {s3_error}")
            # Continue without S3 upload - don't fail the whole process

        # Update project status
        update_status_func("MEDIA_SRT_CREATED")

        return True, f"SRT file created successfully for project {project_id}"

    except Exception as e:
        logger.exception("Failed to build SRT file")
        return False, f"Failed to build SRT file: {e!s}"


def _convert_to_srt(transcription_data: dict[str, Any]) -> str:
    """Convert transcription data to SRT format.

    Args:
        transcription_data: Transcription in OpenAI verbose_json format.

    Returns:
        SRT formatted string.
    """
    srt_lines = []

    for idx, segment in enumerate(transcription_data.get("segments", []), 1):
        # Format: subtitle number
        srt_lines.append(str(idx))

        # Add timestamps
        start_time = _seconds_to_srt_time(segment["start"])
        end_time = _seconds_to_srt_time(segment["end"])
        srt_lines.append(f"{start_time} --> {end_time}")

        # Add text
        srt_lines.append(segment["text"])

        # Empty line between subtitles
        srt_lines.append("")

    return "\n".join(srt_lines)


def _seconds_to_srt_time(seconds: float) -> str:
    """Convert seconds to SRT timestamp format.

    Args:
        seconds: Time in seconds.

    Returns:
        SRT timestamp string (HH:MM:SS,mmm).
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)

    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
