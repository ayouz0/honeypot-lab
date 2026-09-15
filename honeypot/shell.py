# a fake shell good enough to keep a bot talking. it never runs anything:
# every command is answered from canned output, unknown ones get "command not found".
import re
import shlex

HOSTNAME = "web-prod-02"

FILES = {
    "/etc/passwd": "root:x:0:0:root:/root:/bin/bash\ndaemon:x:1:1:daemon:/usr/sbin:/usr/sbin/nologin\n"
                   "www-data:x:33:33:www-data:/var/www:/usr/sbin/nologin\nubuntu:x:1000:1000:Ubuntu:/home/ubuntu:/bin/bash\n",
    "/etc/hostname": HOSTNAME + "\n",
    "/proc/cpuinfo": "".join(f"processor\t: {i}\nmodel name\t: Intel(R) Xeon(R) CPU E5-2686 v4 @ 2.30GHz\ncpu MHz\t\t: 2300.000\n\n" for i in range(4)),
    "/proc/meminfo": "MemTotal:       16384000 kB\nMemFree:        12011220 kB\nMemAvailable:   14102284 kB\n",
}

DIRS = {
    "/": "bin  boot  dev  etc  home  lib  opt  proc  root  run  srv  tmp  usr  var",
    "/root": "",
    "/home": "ubuntu",
    "/tmp": "",
    "/var/www": "html",
}

CANNED = {
    "whoami": "{user}",
    "id": "uid=0(root) gid=0(root) groups=0(root)",
    "hostname": HOSTNAME,
    "uname": "Linux",
    "uname -a": f"Linux {HOSTNAME} 5.15.0-119-generic #129-Ubuntu SMP x86_64 x86_64 x86_64 GNU/Linux",
    "uname -m": "x86_64",
    "nproc": "4",
    "uptime": " 14:02:11 up 41 days,  3:17,  1 user,  load average: 0.08, 0.11, 0.09",
    "w": " 14:02:11 up 41 days,  3:17,  1 user,  load average: 0.08, 0.11, 0.09",
    "free -m": "               total        used        free\nMem:           16000        3270       11730\nSwap:              0           0           0",
    "df -h": "Filesystem      Size  Used Avail Use% Mounted on\n/dev/root        78G   21G   57G  27% /",
    "pwd": "{cwd}",
    "echo $SHELL": "/bin/bash",
}

URL = re.compile(r"(?:https?|ftp)://[^\s'\";|&]+")


class Shell:
    def __init__(self, user: str):
        self.user = user
        self.cwd = "/root" if user == "root" else f"/home/{user}"

    @property
    def prompt(self) -> str:
        sign = "#" if self.user == "root" else "$"
        return f"{self.user}@{HOSTNAME}:{self.cwd.replace('/root', '~')}{sign} "

    def run(self, line: str) -> tuple[str, list[str]]:
        """returns (output, urls the command tried to download)"""
        urls = URL.findall(line)
        out = []
        # bots chain everything with ; && || - answer each part
        for part in re.split(r"\s*(?:;|&&|\|\|)\s*", line.strip()):
            if part:
                out.append(self._one(part))
        return "\n".join(o for o in out if o), urls

    def _one(self, cmd: str) -> str:
        if cmd in CANNED:
            return CANNED[cmd].format(user=self.user, cwd=self.cwd)
        try:
            argv = shlex.split(cmd)
        except ValueError:
            return "bash: syntax error: unexpected end of file"
        name, args = argv[0], argv[1:]
        if name == "cd":
            target = args[0] if args else "/root"
            self.cwd = target if target.startswith("/") else (self.cwd.rstrip("/") + "/" + target)
            return ""
        if name == "ls":
            path = next((a for a in args if not a.startswith("-")), self.cwd)
            return DIRS.get(path, "")
        if name == "cat":
            return "\n".join(FILES.get(a, f"cat: {a}: No such file or directory") for a in args).rstrip("\n")
        if name in ("echo", "printf"):
            return " ".join(args)
        if name in ("wget", "curl"):
            # look like the network is just slow and broken, so they don't try a different trick
            return f"{name}: unable to resolve host address" if name == "wget" else "curl: (6) Could not resolve host"
        if name in ("chmod", "export", "rm", "mkdir", "touch", "history", "unset", "sleep", "nohup", "kill", "pkill"):
            return ""
        return f"bash: {name}: command not found"
