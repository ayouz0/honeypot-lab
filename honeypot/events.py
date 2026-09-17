# every thing an attacker does becomes one json line on stdout.
# alloy ships them to loki, so the log line IS the database: no sql, nothing to lose.
import json
import os
import sys
import time

from prometheus_client import Counter

LOGINS = Counter("honeypot_ssh_logins_total", "ssh login attempts", ["result"])
COMMANDS = Counter("honeypot_ssh_commands_total", "commands typed in the fake shell")
SESSIONS = Counter("honeypot_sessions_total", "finished ssh sessions by tag", ["tag"])
HTTP = Counter("honeypot_http_requests_total", "http requests by what they were after", ["kind"])
DOWNLOADS = Counter("honeypot_download_attempts_total", "wget/curl urls attackers tried to fetch")


# also appended to a file on a shared volume: the log shipper tails that file instead of
# reading docker's socket, because whoever can read the docker socket is root on the host
_file = open(os.environ["EVENTS_FILE"], "a", buffering=1) if os.environ.get("EVENTS_FILE") else None


def emit(event: str, **fields):
    line = json.dumps({"ts": round(time.time(), 3), "event": event, **fields}, ensure_ascii=False) + "\n"
    sys.stdout.write(line)
    sys.stdout.flush()
    if _file:
        _file.write(line)
