# python -m honeypot
import asyncio
import logging
import os

from prometheus_client import start_http_server

from . import ssh, web
from .events import emit


async def main():
    ssh_port = int(os.environ.get("SSH_PORT", 2222))
    http_port = int(os.environ.get("HTTP_PORT", 8080))
    metrics_port = int(os.environ.get("METRICS_PORT", 9100))
    key = os.environ.get("HOST_KEY", "/data/ssh_host_key")

    # asyncssh logs every failed auth at INFO, that's our job, keep stdout for events only
    logging.getLogger("asyncssh").setLevel(logging.WARNING)
    start_http_server(metrics_port)
    await ssh.start(ssh_port, key)
    await web.start(http_port)
    emit("started", ssh_port=ssh_port, http_port=http_port, metrics_port=metrics_port)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
