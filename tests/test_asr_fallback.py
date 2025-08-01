"""Tests for ASR fallback functionality.

This module contains unit and integration tests for the ASR provider
switching and local transcription capabilities.
"""

import json
from typing import Any
from unittest.mock import Mock, patch

import pytest

from src.utils.asr_local import _convert_to_openai_format
from src.utils.video_utils import build_srt_file_callable, get_whisper_srt


class TestASRAdapter:
    """Unit tests for the ASR adapter functionality."""

    def test_convert_to_openai_format_basic(self) -> None:
        """Test basic conversion from faster-whisper to OpenAI format."""
        # Mock faster-whisper segment
        mock_segment = Mock()
        mock_segment.start = 0.0
        mock_segment.end = 2.5
        mock_segment.text = " Hello world "

        # Mock word
        mock_word = Mock()
        mock_word.start = 0.0
        mock_word.end = 0.5
        mock_word.word = " Hello "

        mock_word2 = Mock()
        mock_word2.start = 0.5
        mock_word2.end = 1.0
        mock_word2.word = " world "

        mock_segment.words = [mock_word, mock_word2]

        # Mock info
        mock_info = {"language": "en", "language_probability": 0.99}

        # Convert
        result = _convert_to_openai_format([mock_segment], mock_info)

        # Assertions
        assert "text" in result
        assert "segments" in result
        assert result["text"] == "Hello world"
        assert len(result["segments"]) == 1

        segment = result["segments"][0]
        assert segment["id"] == 0
        assert segment["start"] == 0.0
        assert segment["end"] == 2.5
        assert segment["text"] == "Hello world"
        assert len(segment["words"]) == 2
        assert segment["words"][0] == {"start": 0.0, "end": 0.5, "word": "Hello"}
        assert segment["words"][1] == {"start": 0.5, "end": 1.0, "word": "world"}

    def test_convert_to_openai_format_multiple_segments(self) -> None:
        """Test conversion with multiple segments."""
        # Create multiple mock segments
        segments = []
        for i in range(3):
            mock_segment = Mock()
            mock_segment.start = float(i * 3)
            mock_segment.end = float((i + 1) * 3)
            mock_segment.text = f" Segment {i} "
            mock_segment.words = []
            segments.append(mock_segment)

        mock_info = {"language": "en"}

        result = _convert_to_openai_format(segments, mock_info)

        assert result["text"] == "Segment 0 Segment 1 Segment 2"
        assert len(result["segments"]) == 3
        for i, segment in enumerate(result["segments"]):
            assert segment["id"] == i
            assert segment["text"] == f"Segment {i}"

    def test_convert_to_openai_format_no_words(self) -> None:
        """Test conversion when segments have no word-level timestamps."""
        mock_segment = Mock()
        mock_segment.start = 0.0
        mock_segment.end = 2.0
        mock_segment.text = " Test without words "
        mock_segment.words = None

        result = _convert_to_openai_format([mock_segment], {})

        assert result["segments"][0]["words"] == []


class TestWhisperProvider:
    """Tests for whisper provider switching."""

    @patch.dict("os.environ", {"WHISPER_PROVIDER": "openai", "OPEN_AI_KEY": "test_key"})
    @patch("src.utils.video_utils._transcribe_with_openai")
    def test_get_whisper_srt_openai_provider(
        self, mock_openai: Mock
    ) -> None:
        """Test using OpenAI provider directly."""
        mock_openai.return_value = b'{"text": "test", "segments": []}'

        result = get_whisper_srt("test.mp3", b"audio_data")

        mock_openai.assert_called_once_with(b"audio_data")
        assert result == b'{"text": "test", "segments": []}'

    @patch.dict("os.environ", {"WHISPER_PROVIDER": "faster-whisper"})
    @patch("src.utils.video_utils.transcribe_local")
    def test_get_whisper_srt_local_provider(
        self, mock_local: Mock
    ) -> None:
        """Test using faster-whisper provider directly."""
        mock_local.return_value = {"text": "test", "segments": []}

        result = get_whisper_srt("test.mp3", b"audio_data")

        mock_local.assert_called_once_with(b"audio_data")
        assert json.loads(result) == {"text": "test", "segments": []}

    @patch.dict("os.environ", {"WHISPER_PROVIDER": "auto", "OPEN_AI_KEY": "test_key"})
    @patch("src.utils.video_utils._transcribe_with_openai")
    @patch("src.utils.video_utils.transcribe_local")
    def test_get_whisper_srt_auto_provider_openai_success(
        self, mock_local: Mock, mock_openai: Mock
    ) -> None:
        """Test auto provider when OpenAI succeeds."""
        mock_openai.return_value = b'{"text": "openai", "segments": []}'

        result = get_whisper_srt("test.mp3", b"audio_data")

        mock_openai.assert_called_once_with(b"audio_data")
        mock_local.assert_not_called()
        assert json.loads(result) == {"text": "openai", "segments": []}

    @patch.dict("os.environ", {"WHISPER_PROVIDER": "auto", "OPEN_AI_KEY": "test_key"})
    @patch("src.utils.video_utils._transcribe_with_openai")
    @patch("src.utils.video_utils.transcribe_local")
    def test_get_whisper_srt_auto_provider_fallback(
        self, mock_local: Mock, mock_openai: Mock
    ) -> None:
        """Test auto provider fallback when OpenAI fails."""
        mock_openai.side_effect = Exception("API error")
        mock_local.return_value = {"text": "local", "segments": []}

        result = get_whisper_srt("test.mp3", b"audio_data")

        mock_openai.assert_called_once_with(b"audio_data")
        mock_local.assert_called_once_with(b"audio_data")
        assert json.loads(result) == {"text": "local", "segments": []}

    def test_get_whisper_srt_invalid_provider(self) -> None:
        """Test with invalid provider value."""
        with patch.dict("os.environ", {"WHISPER_PROVIDER": "invalid"}), \
             pytest.raises(ValueError, match="Unknown WHISPER_PROVIDER"):
                get_whisper_srt("test.mp3", b"audio_data")


class TestIntegration:
    """Integration tests using Flask test client."""

    @patch("src.utils.video_utils.transcribe_local")
    def test_build_srt_file_with_local_provider(
        self, mock_transcribe: Mock
    ) -> None:
        """Test full SRT file building with local provider."""
        # Mock transcription result
        mock_transcribe.return_value = {
            "text": "Hello world. This is a test.",
            "segments": [
                {
                    "id": 0,
                    "start": 0.0,
                    "end": 2.0,
                    "text": "Hello world.",
                    "words": [
                        {"start": 0.0, "end": 0.5, "word": "Hello"},
                        {"start": 0.6, "end": 1.0, "word": "world."},
                    ],
                },
                {
                    "id": 1,
                    "start": 2.5,
                    "end": 4.5,
                    "text": "This is a test.",
                    "words": [
                        {"start": 2.5, "end": 2.8, "word": "This"},
                        {"start": 2.9, "end": 3.1, "word": "is"},
                        {"start": 3.2, "end": 3.4, "word": "a"},
                        {"start": 3.5, "end": 4.0, "word": "test."},
                    ],
                },
            ],
        }

        # Mock status update function
        mock_update_status = Mock()

        with patch.dict("os.environ", {"WHISPER_PROVIDER": "faster-whisper"}):
            success, message = build_srt_file_callable(
                "test_project_123",
                b"fake_audio_data",
                mock_update_status,
            )

        # Assertions
        assert success is True
        assert "successfully" in message
        mock_update_status.assert_called_once_with("MEDIA_SRT_CREATED")
        mock_transcribe.assert_called_once_with(b"fake_audio_data")

    @patch("src.utils.video_utils._transcribe_with_openai")
    def test_build_srt_file_error_handling(
        self, mock_openai: Mock
    ) -> None:
        """Test error handling in SRT file building."""
        mock_openai.side_effect = Exception("Transcription failed")
        mock_update_status = Mock()

        with patch.dict("os.environ", {"WHISPER_PROVIDER": "openai", "OPEN_AI_KEY": "test"}):
            success, message = build_srt_file_callable(
                "test_project_123",
                b"fake_audio_data",
                mock_update_status,
            )

        assert success is False
        assert "Failed" in message
        mock_update_status.assert_not_called()


class TestFlaskIntegration:
    """Integration tests simulating Flask endpoints."""

    def test_flask_endpoint_simulation(self) -> None:
        """Simulate Flask endpoint behavior with mocked transcription."""
        from flask import Flask, jsonify

        app = Flask(__name__)

        @app.route("/build_srt_file/<project_id>", methods=["POST"])
        def build_srt_endpoint(project_id: str) -> Any:
            """Simulated endpoint for building SRT files."""
            # Mock audio data extraction
            audio_bytes = b"mock_audio_data"

            # Mock status update
            def update_status(status: str) -> None:
                app.config["last_status"] = status

            with patch("src.utils.video_utils.transcribe_local") as mock_transcribe:
                mock_transcribe.return_value = {
                    "text": "Test transcription",
                    "segments": [
                        {
                            "id": 0,
                            "start": 0.0,
                            "end": 1.0,
                            "text": "Test transcription",
                            "words": [],
                        }
                    ],
                }

                success, message = build_srt_file_callable(
                    project_id, audio_bytes, update_status
                )

            if success:
                return jsonify({"success": True, "message": message}), 200
            return jsonify({"success": False, "error": message}), 500

        # Test the endpoint
        with app.test_client() as client, \
             patch.dict("os.environ", {"WHISPER_PROVIDER": "faster-whisper"}):
                response = client.post("/build_srt_file/test_project_456")

                assert response.status_code == 200
                data = response.get_json()
                assert data["success"] is True
                assert "successfully" in data["message"]
                assert app.config.get("last_status") == "MEDIA_SRT_CREATED"
