# puts a label on a finished ssh session, so the dashboard can say "40 brute force bots,
# 3 miners, 1 human" instead of a wall of logs.
#
# rules, not ml: there's no labelled data to learn from on day one, and every rule here
# is one line you can read and argue with. order matters, the first match wins.
import re

MINER = re.compile(r"xmrig|minerd|cpuminer|stratum\+tcp|nicehash|c3pool|monero", re.I)
DROPPER = re.compile(r"(wget|curl|tftp|ftpget)\s.*(http|ftp)|chmod\s\+?x|\|\s*(ba)?sh\b|base64\s+-d", re.I)
RECON = re.compile(r"^(uname|whoami|id|w|nproc|lscpu|free|df|ifconfig|ip a|cat /proc/(cpuinfo|meminfo)|hostname|uptime)\b")
PERSIST = re.compile(r"authorized_keys|crontab|/etc/rc\.local|systemctl\s+enable|chattr", re.I)


def tag(session: dict) -> str:
    """session = {"logins": [(user, password, ok)...], "commands": [...], "duration": seconds}"""
    cmds = session.get("commands") or []
    logins = session.get("logins") or []
    text = "\n".join(cmds)

    if not logins:
        return "scanner"             # opened the port, grabbed the banner, left
    if not any(ok for *_, ok in logins):
        return "brute-force"         # only failed passwords
    if not cmds:
        return "credential-check"    # logged in and left: checking a stolen password list still works
    if MINER.search(text):
        return "miner"
    if DROPPER.search(text):
        return "dropper"             # pulls a payload and runs it
    if PERSIST.search(text):
        return "persistence"         # plants a key or a cron job to come back later
    if all(RECON.match(c.strip()) for c in cmds):
        return "recon"               # only looked around
    return "interactive"
