# ASR Fallback Service

A Flask-based automatic speech recognition (ASR) service with intelligent fallback between OpenAI Whisper API and local faster-whisper processing. This service ensures reliable transcription by automatically falling back to local processing when the OpenAI API is unavailable or rate-limited.

## Features

- **Multiple ASR Providers**: Support for OpenAI Whisper API and local faster-whisper
- **Automatic Fallback**: Seamlessly switches to local processing on API failures
- **RESTful API**: Simple HTTP endpoint for audio transcription
- **OpenAI-Compatible Output**: Local ASR returns the same JSON format as OpenAI
- **Docker Support**: Fully containerized for easy deployment
- **Configurable**: Environment-based configuration for flexibility

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.11+ (for local development)
- OpenAI API key (optional, for OpenAI provider)

### Installation

1. Clone the repository:
```bash
git clone git@github.com:mahabubul470/speech2text.git
cd speech2text
```

2. Copy the environment file:
```bash
cp .env.example .env
```

3. Edit `.env` and add your OpenAI API key (if using OpenAI provider):
```bash
OPEN_AI_KEY=your_openai_api_key_here
```

4. Start the service:
```bash
docker compose up -d
```

5. Verify the service is running:
```bash
curl http://localhost:5000/health
```

**Note:** To run on a different port, set `APP_PORT` in your `.env` file:
```bash
APP_PORT=8080
```

## Configuration

### Environment Files

The application supports different environment configurations:

- **`.env.example`** - Template with all available environment variables
- **`dev.env`** - Development configuration (uses LocalStack)
- **`test.env`** - Test configuration (uses faster-whisper only)
- **`prod.env.example`** - Production template (use real AWS)

Copy the appropriate example file and modify as needed:
```bash
# For development
cp dev.env .env

# For production
cp prod.env.example prod.env
# Edit prod.env with real credentials
```

### Environment Variables

Configure the service by setting these variables in your `.env` file:

| Variable | Description | Options | Default |
|----------|-------------|---------|---------|
| `FLASK_ENV` | Flask environment | `development`, `production` | `development` |
| `FLASK_DEBUG` | Enable Flask debug mode | `0`, `1` | `1` |
| `APP_PORT` | Application port | Number | `5000` |
| `WHISPER_PROVIDER` | ASR provider selection | `openai`, `faster-whisper`, `auto` | `auto` |
| `OPEN_AI_KEY` | OpenAI API key | String | None |
| `S3_BUCKET_NAME` | S3 bucket for SRT storage | String | `asr-outputs` |
| `AWS_ACCESS_KEY_ID` | AWS access key | String | `test` |
| `AWS_SECRET_ACCESS_KEY` | AWS secret key | String | `test` |
| `AWS_DEFAULT_REGION` | AWS region | String | `us-east-1` |
| `LOCALSTACK_ENDPOINT` | LocalStack S3 endpoint | URL | None |

### Provider Modes

- **`openai`**: Uses only OpenAI Whisper API (requires API key)
- **`faster-whisper`**: Uses only local faster-whisper model
- **`auto`**: Tries OpenAI first, falls back to local on any error (recommended)

## API Endpoints

### Health Check

```
GET /health
```

Returns the service status and configured ASR provider.

**Response:**
```json
{
  "status": "healthy",
  "whisper_provider": "auto"
}
```

### Transcribe Audio

```
POST /build_srt_file/<project_id>
```

Transcribes an audio file using the configured ASR provider.

**Parameters:**
- `project_id` (path): Unique identifier for the transcription job
- `audio` (form-data): Audio file to transcribe

**Example Request:**
```bash
# From the project root directory
curl -X POST -F "audio=@assets/audio.mp3" \
  http://localhost:5000/build_srt_file/project123

# Or with a different audio format
curl -X POST -F "audio=@assets/sample.wav" \
  http://localhost:5000/build_srt_file/test_project
```

**Supported Audio Formats:**
- `.mp3` - MPEG Audio Layer 3
- `.wav` - Waveform Audio File Format
- `.m4a` - MPEG-4 Audio
- `.mp4` - MPEG-4 (with audio track)
- `.mpeg` / `.mpga` - MPEG Audio
- `.webm` - WebM Audio

**File Validation:**
- Maximum file size: 100MB
- File must not be empty
- File extension must be one of the supported formats

**Success Response (200):**
```json
{
  "success": true,
  "message": "SRT file created successfully for project project123",
  "project_id": "project123"
}
```

**Error Response (500):**
```json
{
  "success": false,
  "error": "Failed to build SRT file: <error details>"
}
```

### Download SRT File

```
GET /download?key=<s3_key>
```

Generates a presigned URL for downloading SRT files from S3.

**Query Parameters:**
- `key` (required): S3 object key (e.g., `srt/project123.srt`)

**Example Request:**
```bash
curl "http://localhost:5000/download?key=srt/project123.srt"
```

**Success Response (200):**
```json
{
  "success": true,
  "url": "https://asr-outputs.s3.amazonaws.com/srt/project123.srt?...",
  "expiry_seconds": 900,
  "key": "srt/project123.srt"
}
```

**Error Response (400/500):**
```json
{
  "success": false,
  "error": "Missing 'key' parameter"
}
```

**Note:** The presigned URL expires after 15 minutes (900 seconds).

## Development

### Local Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set environment variables:
```bash
export FLASK_ENV=development
export WHISPER_PROVIDER=auto
export OPEN_AI_KEY=your_key_here
```

3. Run the application:
```bash
python src/app.py
```

### Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ --cov=src --cov-report=html
```

### Project Structure

```
.
├── src/
│   ├── app.py              # Flask application
│   └── utils/
│       ├── asr_local.py    # Local ASR implementation
│       ├── s3_storage.py   # S3 storage utilities
│       └── video_utils.py  # ASR provider switching logic
├── tests/                  # Unit tests
│   ├── test_asr_fallback.py # ASR fallback tests
│   └── test_s3_download.py  # S3 download tests
├── assets/                # Sample audio files
│   └── audio.mp3         # Sample audio for testing
├── docker-compose.yml      # Docker composition
├── Dockerfile             # Container definition
├── requirements.txt       # Python dependencies
├── .env.example          # General environment template
├── dev.env               # Development environment
├── test.env              # Test environment  
├── prod.env.example      # Production environment template
└── .env                  # Active environment variables (git-ignored)
```

## S3 Storage & Downloads

The service automatically stores generated SRT files in S3 (or LocalStack for local development). This enables:

- Persistent storage of transcription results
- Secure downloads via presigned URLs
- Easy integration with other services

### LocalStack Setup (Development)

For local development with S3-compatible storage:

1. Add LocalStack to your `docker-compose.yml`:
```yaml
services:
  localstack:
    image: localstack/localstack
    environment:
      - SERVICES=s3
    ports:
      - "4566:4566"
```

2. Configure environment variables:
```bash
LOCALSTACK_ENDPOINT=http://localstack:4566
S3_BUCKET_NAME=asr-outputs
```

### Production S3 Setup

For production AWS S3:

1. Create an S3 bucket
2. Configure IAM permissions for `s3:GetObject`, `s3:PutObject`
3. Set environment variables with real AWS credentials
4. Remove `LOCALSTACK_ENDPOINT` from configuration

## Troubleshooting

### OpenAI Rate Limits
If you encounter 429 errors from OpenAI:
- The service will automatically fall back to local processing
- Consider reducing request frequency
- Check your OpenAI API quota

### Local Model Download
The Docker image includes the tiny model pre-downloaded (~39MB):
- No download needed on first use when running in Docker
- For local development, the model will be downloaded on first use
- Models are cached in `~/.cache/huggingface/`
- To manually pre-download: `python -c "from faster_whisper import WhisperModel; WhisperModel('tiny')"`

### Memory Issues
If you encounter memory issues with local processing:
- Use a smaller model (tiny or base)
- Increase Docker memory allocation
- Process shorter audio files

## ASR Provider Switch

### How to Run with Different Providers

#### OpenAI Provider
To use OpenAI's Whisper API for transcription:

1. Set your OpenAI API key:
```bash
OPEN_AI_KEY=your_openai_api_key_here
```

2. Configure the provider:
```bash
WHISPER_PROVIDER=openai
```

3. Keep the current flow as-is - the service will use OpenAI's API exclusively.

#### Local Provider (faster-whisper)
To use local transcription with faster-whisper:

1. Install faster-whisper (if running locally):
```bash
pip install faster-whisper==1.0.3
```

2. Configure the provider:
```bash
WHISPER_PROVIDER=faster-whisper
```

3. The service will use the local faster-whisper model for all transcriptions.

#### Auto Mode (Recommended)
For automatic fallback from OpenAI to local processing:

```bash
WHISPER_PROVIDER=auto
```

This mode tries OpenAI first and automatically falls back to local processing on any error (rate limits, network issues, etc.).

### Security Note
- **Never commit secrets or API keys** to the repository
- Always use environment files (.env) for sensitive configuration
- The `.gitignore` file is configured to exclude `.env` files automatically

### FFmpeg Troubleshooting
If you encounter audio processing issues during local runs:
- Ensure FFmpeg is installed on your system
- For Ubuntu/Debian: `sudo apt-get install ffmpeg`
- For macOS: `brew install ffmpeg`
- Reference: [FFmpeg Download Page](https://ffmpeg.org/download.html)

## Architecture

```
┌──────────────┐     ┌─────────────────┐
│   Client     │────▶│  Flask App      │
└──────────────┘     └────────┬────────┘
                              │
                    ┌─────────▼─────────┐
                    │  Provider Switch  │
                    └─────────┬─────────┘
                              │
                ┌─────────────┴─────────────┐
                │                           │
        ┌───────▼────────┐         ┌───────▼────────┐
        │  OpenAI API    │         │ Local Whisper  │
        │  (Primary)     │         │  (Fallback)    │
        └────────────────┘         └────────────────┘
```

## Testing

A test script is included for quick verification:

```bash
python test_api.py
```

This will:
1. Create a test audio file
2. Send it to the API
3. Verify the response

## Security

- Never commit `.env` files with real API keys
- Use environment variables for sensitive data
- The `.gitignore` file automatically excludes `.env`
- Consider rate limiting for public deployments

