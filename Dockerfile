FROM python:3.12-slim

# Keeps Python from buffering stdout/stderr so logs appear in docker logs immediately
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py proxmox_metrics.py ioc_enrichment.py ./

CMD ["python", "main.py"]