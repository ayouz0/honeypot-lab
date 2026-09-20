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


