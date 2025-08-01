#!/usr/bin/env python3
"""Download faster-whisper model during Docker build."""

import os
import sys

def download_model():
    """Download the tiny model for faster-whisper."""
    try:
        print("Downloading faster-whisper tiny model...")
        from faster_whisper import WhisperModel
        
        # This will download the model and cache it
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        
        print("✓ Model downloaded successfully!")
        print(f"Model cached at: {os.path.expanduser('~/.cache/huggingface')}")
        
    except Exception as e:
        print(f"✗ Failed to download model: {e}")
        # Don't fail the build if model download fails
        # It will be downloaded on first use
        sys.exit(0)

if __name__ == "__main__":
    download_model()