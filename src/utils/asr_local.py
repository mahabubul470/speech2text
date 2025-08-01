"""Local ASR implementation using faster-whisper.

This module provides local automatic speech recognition capabilities
as a fallback for when OpenAI Whisper API is unavailable.
"""

import logging
from typing import Any, Optional

from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)


def transcribe_local(audio_bytes: bytes, language: Optional[str] = None) -> dict[str, Any]:
    """Transcribe audio using local faster-whisper model.

    Args:
        audio_bytes: Audio data in bytes format.
        language: Optional language code for transcription (e.g., 'en', 'es').
                 If None, language will be auto-detected.

    Returns:
        Dictionary containing transcription in OpenAI verbose_json format:
        {
            "text": "full transcription text",
            "segments": [
                {
                    "id": 0,
                    "start": 0.0,
                    "end": 2.5,
                    "text": "segment text",
                    "words": [
                        {"start": 0.0, "end": 0.5, "word": "Hello"},
                        ...
                    ]
                }
            ]
        }

    Raises:
        Exception: If transcription fails.
    """
    try:
        # Initialize the model (using tiny for speed, can be configured)
        model = WhisperModel("tiny", device="cpu", compute_type="int8")

        # Create a temporary file for the audio bytes
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp_file:
            tmp_file.write(audio_bytes)
            tmp_file_path = tmp_file.name

        try:
            # Transcribe the audio
            segments, info = model.transcribe(
                tmp_file_path,
                language=language,
                word_timestamps=True,
                vad_filter=True,
            )
        finally:
            # Clean up the temporary file
            import os as os_module
            os_module.unlink(tmp_file_path)

        # Convert to OpenAI format
        return _convert_to_openai_format(segments, info)

    except Exception:
        logger.exception("Local transcription failed")
        raise


def _convert_to_openai_format(
    segments: Any, info: dict[str, Any]
) -> dict[str, Any]:
    """Convert faster-whisper output to OpenAI verbose_json format.

    Args:
        segments: Iterator of transcription segments from faster-whisper.
        info: Transcription info dict from faster-whisper.

    Returns:
        Dictionary in OpenAI verbose_json format.
    """
    del info  # Unused parameter
    result_segments = []
    full_text_parts = []

    for idx, segment in enumerate(segments):
        # Extract words if available
        words = []
        if hasattr(segment, "words") and segment.words:
            for word in segment.words:
                words.append({
                    "start": round(word.start, 2),
                    "end": round(word.end, 2),
                    "word": word.word.strip(),
                })

        # Build segment
        segment_dict = {
            "id": idx,
            "start": round(segment.start, 2),
            "end": round(segment.end, 2),
            "text": segment.text.strip(),
            "words": words,
        }

        result_segments.append(segment_dict)
        full_text_parts.append(segment.text.strip())

    # Combine all text
    full_text = " ".join(full_text_parts)

    return {
        "text": full_text,
        "segments": result_segments,
    }


def get_model_size_from_env() -> str:
    """Get the whisper model size from environment variables.

    Returns:
        Model size string (e.g., 'tiny', 'base', 'small').
        Defaults to 'tiny' if not specified.
    """
    import os

    return os.getenv("WHISPER_MODEL_SIZE", "tiny")
