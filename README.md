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
git clone <repository-url>
cd random_dude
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

## Configuration

### Environment Variables

Configure the service by setting these variables in your `.env` file:

| Variable | Description | Options | Default |
|----------|-------------|---------|---------|
| `FLASK_ENV` | Flask environment | `development`, `production` | `development` |
| `FLASK_DEBUG` | Enable Flask debug mode | `0`, `1` | `1` |
| `WHISPER_PROVIDER` | ASR provider selection | `openai`, `faster-whisper`, `auto` | `auto` |
| `OPEN_AI_KEY` | OpenAI API key | String | None |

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
curl -X POST -F "audio=@audio.wav" \
  http://localhost:5000/build_srt_file/project123
```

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
│       └── video_utils.py  # ASR provider switching logic
├── tests/                  # Unit tests
├── docker-compose.yml      # Docker composition
├── Dockerfile             # Container definition
├── requirements.txt       # Python dependencies
├── .env.example          # Environment template
└── .env                  # Environment variables (git-ignored)
```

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

## License

This project is provided as-is for educational and demonstration purposes.