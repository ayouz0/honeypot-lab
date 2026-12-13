FROM python:3.13-slim

RUN useradd --uid 10001 --no-create-home honeypot && mkdir /data && chown honeypot /data
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY honeypot ./honeypot

# never root: if someone finds a bug in the fake shell, they land as a nobody
# in a read-only container with no capabilities (see docker-compose.yml)
USER honeypot
ENV PYTHONUNBUFFERED=1 PYTHONWARNINGS=ignore HOST_KEY=/data/ssh_host_key EVENTS_FILE=/data/events.jsonl
EXPOSE 2222 8080 9100
CMD ["python", "-m", "honeypot"]
