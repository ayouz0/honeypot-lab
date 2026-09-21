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


async def handle(process: asyncssh.SSHServerProcess):
    srv: Server = process.get_extra_info("honeypot")
    sh = Shell(process.get_extra_info("username") or "root")

    def run(line: str):
        line = line.strip()
        if not line:
            return ""
        srv.commands.append(line)
        COMMANDS.inc()
        out, urls = sh.run(line)
        emit("command", session=srv.sid, src_ip=srv.ip, cwd=sh.cwd, input=line)
        for u in urls:
            DOWNLOADS.inc()
            emit("download", session=srv.sid, src_ip=srv.ip, url=u)
        return out

    # "ssh host 'uname -a; nproc'" - most bots do this, no interactive shell at all
    if process.command:
        out = run(process.command)
        process.stdout.write(out + ("\n" if out else ""))
        process.exit(0)
        return

    process.stdout.write(f"Welcome to Ubuntu 22.04.4 LTS (GNU/Linux 5.15.0-119-generic x86_64)\n\n{sh.prompt}")
    try:
        async for line in process.stdin:
            if line.strip() in ("exit", "logout"):
                break
            out = run(line)
            process.stdout.write((out + "\n" if out else "") + sh.prompt)
    except (asyncssh.BreakReceived, asyncssh.TerminalSizeChanged, asyncssh.ConnectionLost):
        pass
    process.exit(0)


async def start(port: int, key_path: str):
    try:
        key = asyncssh.read_private_key(key_path)
    except (FileNotFoundError, OSError):
        # one key for the life of the container's volume: a host key that changes every
        # restart is a classic honeypot tell
        key = asyncssh.generate_private_key("ssh-ed25519")
        key.write_private_key(key_path)
    return await asyncssh.create_server(
        Server, "", port, server_host_keys=[key], process_factory=handle,
        server_version=BANNER.removeprefix("SSH-2.0-"), login_timeout=30, keepalive_interval=30)
