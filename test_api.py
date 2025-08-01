#!/usr/bin/env python3
"""Test the API endpoint."""

import requests
import io
import wave
import struct

def create_test_audio():
    """Create a simple WAV file."""
    sample_rate = 16000
    duration = 1  # 1 second
    num_samples = sample_rate * duration
    
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, 'wb') as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        
        for _ in range(num_samples):
            wav_file.writeframes(struct.pack('<h', 0))
    
    wav_buffer.seek(0)
    return wav_buffer.read()

def test_endpoint():
    url = "http://localhost:5000/build_srt_file/test_project_123"
    
    audio_data = create_test_audio()
    files = {'audio': ('test.wav', audio_data, 'audio/wav')}
    
    print(f"Sending POST request to {url}...")
    response = requests.post(url, files=files)
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
    
    if response.status_code == 200:
        print("✅ Test passed!")
    else:
        print("❌ Test failed!")

if __name__ == "__main__":
    test_endpoint()