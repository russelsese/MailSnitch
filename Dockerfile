FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# SMTP port | HTTP port
EXPOSE 1025 8025

CMD ["python", "main.py", \
     "--smtp-host", "0.0.0.0", \
     "--http-host", "0.0.0.0", \
     "--storage", "sqlite", \
     "--storage-path", "/data/mailsnitch.db"]
