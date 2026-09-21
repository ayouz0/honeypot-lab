# fake http server. answers like a forgotten wordpress, logs what people ask for.
# plain asyncio, no framework: it only needs to read a request line and some headers.
import asyncio
import re

from .events import HTTP, emit

KINDS = [
    ("wordpress", re.compile(r"wp-login|wp-admin|xmlrpc\.php|wp-content|wp-includes", re.I)),
    ("env-leak", re.compile(r"\.env|\.git/|config\.(php|json|yml)|\.aws|credentials", re.I)),
    ("admin-panel", re.compile(r"phpmyadmin|/admin|/manager/html|/login|/console", re.I)),
    ("exploit", re.compile(r"\.\./|/cgi-bin/|shell|eval\(|\$\{jndi:|/bin/sh|wget|curl", re.I)),
]

LOGIN_PAGE = (b"<!DOCTYPE html><html><head><title>Log In &lsaquo; Blog &#8212; WordPress</title></head>"
              b"<body class=\"login\"><form name=\"loginform\" method=\"post\" action=\"/wp-login.php\">"
              b"<input name=\"log\"><input name=\"pwd\" type=\"password\"><input type=\"submit\" value=\"Log In\">"
              b"</form></body></html>")


def kind(path: str) -> str:
    return next((k for k, rx in KINDS if rx.search(path)), "other")


async def client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    ip = (writer.get_extra_info("peername") or ("?",))[0]
    try:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=10)
        lines = head.decode("latin-1").split("\r\n")
        method, path, *_ = (lines[0].split(" ") + ["", ""])[:3]
        headers = {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in lines[1:] if l)}
        body = b""
        n = min(int(headers.get("content-length", "0") or 0), 8192)   # never read more than 8k from a stranger
        if n:
            body = await asyncio.wait_for(reader.readexactly(n), timeout=10)
        k = kind(path + " " + body.decode("latin-1"))
        HTTP.labels(k).inc()
        emit("http", src_ip=ip, method=method, path=path[:500], kind=k,
             ua=headers.get("user-agent", "")[:300], body=body.decode("latin-1")[:1000])
        if "wp-login" in path:
            status, page = b"200 OK", LOGIN_PAGE
        else:
            status, page = b"404 Not Found", b"<h1>Not Found</h1>"
        writer.write(b"HTTP/1.1 " + status + b"\r\nServer: Apache/2.4.52 (Ubuntu)\r\nContent-Type: text/html\r\n"
                     b"Content-Length: " + str(len(page)).encode() + b"\r\nConnection: close\r\n\r\n" + page)
        await writer.drain()
    except (asyncio.TimeoutError, asyncio.IncompleteReadError, ConnectionError, ValueError):
        pass
    finally:
        writer.close()


async def start(port: int):
    return await asyncio.start_server(client, "", port)
