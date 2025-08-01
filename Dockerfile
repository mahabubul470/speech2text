# Use Python 3.11 slim image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Note: Model will be downloaded on first use
# To include model in image, uncomment the following:
# COPY download_model.py .
# RUN python download_model.py && rm download_model.py

# Copy the application code
COPY src/ ./src/
COPY *.py ./

# Expose the Flask port
EXPOSE 5000

# Run the Flask application
CMD ["python", "src/app.py"]