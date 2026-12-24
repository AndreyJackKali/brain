"""Teeny's two reviewed lists of websites, both in deploy/ and owned by the
operator:

  deploy/browser-allow.txt  the hosts OpenHuman's raw `http_request` tool may
                            reach, which bin/lib/core_sections/automation.py
                            writes into the core's config. It no longer
                            bounds the browser.
  deploy/browser-deny.txt   the hosts the browser never opens. The browser
                            may start on any public https page (`open_web`)
                            that is not on it (`denied`); hands/tasks refuses
                            any other start, and the desk hands the list to
                            the operator with every task.

Both lists name plain hosts; a host matches itself and its subdomains."""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from urllib.parse import urlsplit

from . import hand

_HOST = re.compile(r"^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$")


class BadList(ValueError):
    pass


def path(root: Path | None = None) -> Path:
    return (root or hand.root()) / "deploy" / "browser-allow.txt"


def parse(text: str) -> list[str]:
    """One lowercase host per line; blank lines and `#` comments skipped. A
    wildcard or anything that is not a plain host name is an error, not
    something to skip: a typo must not quietly widen or empty the list."""
    hosts: list[str] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip().lower()
        if not line:
            continue
        if not _HOST.match(line):
            raise BadList(f"line {number}: {raw.strip()!r} is not a plain host name")
        if line not in hosts:
            hosts.append(line)
    if not hosts:
        raise BadList("the list is empty")
    return hosts


def _read(file: Path) -> list[str]:
    """The hosts in a list file. Bytes that are not UTF-8 are a bad list like
    any other, so a caller that catches BadList catches them too."""
    try:
        return parse(file.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        raise BadList(f"it is not UTF-8 text ({exc})") from exc


def load(root: Path | None = None) -> list[str]:
    return _read(path(root))


def _has_control(url: str) -> bool:
    return any(ord(c) < 0x20 or ord(c) == 0x7F for c in url)


def allowed(url: str, hosts: list[str]) -> bool:
    """An https (or http) URL whose host is on the list or under one of its
    hosts. No credentials in the URL, no other scheme."""
    if _has_control(url):
        return False
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    if (parts.scheme not in ("https", "http") or parts.username is not None or parts.password is not None
            or port == 0 or "[" in parts.netloc):
        return False
    host = (parts.hostname or "").lower().rstrip(".")
    return any(host == h or host.endswith("." + h) for h in hosts)


# --- the open web and its deny list (deploy/browser-deny.txt) ---------------------

def deny_path(root: Path | None = None) -> Path:
    return (root or hand.root()) / "deploy" / "browser-deny.txt"


def load_deny(root: Path | None = None) -> list[str]:
    """The deny list. A missing file is an error, not an empty list: without
    it the open web would have no fence at all."""
    return _read(deny_path(root))


def host_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def denied(url: str, hosts: list[str]) -> bool:
    """Whether the URL's host is a denied host or under one."""
    host = host_of(url)
    return any(host == h or host.endswith("." + h) for h in hosts)


def _not_a_public_name(host: str) -> bool:
    """A bare IP address, a single label, or a local or internal name. The
    open web is reached by name: an address in a link is not a reputed one."""
    if not host or "." not in host or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        return True
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        # Browsers also read 127.1, 0177.0.0.1 and 0x7f.1 as IPv4
        # addresses, which ip_address rejects and _HOST accepts. A public
        # name never ends in a numeric or hex label, so refuse those too.
        last = host.rsplit(".", 1)[-1]
        if last.isdigit() or re.fullmatch(r"0x[0-9a-f]*", last):
            return True
        return not _HOST.match(host)
    return True


def open_web(url: str) -> str | None:
    """Why a URL is no page the browser may start on, or None when it may:
    https only, no credentials in it, a public host name."""
    if _has_control(url):
        return "it is not a URL"
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return "it is not a URL"
    if port == 0:
        return "it is not a URL"
    if parts.scheme != "https":
        return "only https pages"
    if parts.username is not None or parts.password is not None:
        return "no credentials in the URL"
    # Brackets hold an address, never a name, but urlsplit reads the "future"
    # form [v1.example.com] as the host v1.example.com.
    if "[" in parts.netloc or _not_a_public_name(host_of(url)):
        return "not a public host"
    return None
