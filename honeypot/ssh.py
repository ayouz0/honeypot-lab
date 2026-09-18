# fake ssh server. lets attackers in with weak passwords, gives them the fake shell,
# writes down everything, and tags the session when they leave.
import asyncio
import time
import uuid

import asyncssh

from .events import COMMANDS, DOWNLOADS, LOGINS, SESSIONS, emit
from .shell import Shell
from .tagger import tag

# the passwords that actually work. bots try these first anyway, and a box that never
# lets anyone in only teaches you which passwords are popular, not what people do after
WEAK = {"root", "admin", "123456", "12345678", "password", "1234", "123", "toor", "ubuntu", "test", "qwerty", "admin123", "raspberry"}

BANNER = "SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.10"   # what a lazy ubuntu 22.04 box says


class Server(asyncssh.SSHServer):
    def __init__(self):
        self.sid = uuid.uuid4().hex[:12]
        self.ip = "?"
        self.started = time.time()
        self.logins: list[tuple[str, str, bool]] = []
        self.commands: list[str] = []
        self.client = ""

    def connection_made(self, conn):
        self.ip = (conn.get_extra_info("peername") or ("?",))[0]
        self.client = conn.get_extra_info("client_version") or ""
        conn.set_extra_info(honeypot=self)
        emit("connect", session=self.sid, src_ip=self.ip, proto="ssh")

    def connection_lost(self, exc):
        session = {"logins": self.logins, "commands": self.commands}
        t = tag(session)
        SESSIONS.labels(t).inc()
        emit("session_end", session=self.sid, src_ip=self.ip, tag=t, client=self.client,
             duration=round(time.time() - self.started, 1), n_logins=len(self.logins), n_commands=len(self.commands))

    def begin_auth(self, username):
        return True   # always ask for a password, even for users that "don't exist"

    def password_auth_supported(self):
        return True

    def validate_password(self, username, password):
        ok = password in WEAK
        self.logins.append((username, password, ok))
        LOGINS.labels("ok" if ok else "fail").inc()
        emit("login", session=self.sid, src_ip=self.ip, username=username, password=password, ok=ok)
        return ok


