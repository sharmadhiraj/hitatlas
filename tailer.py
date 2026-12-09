import glob
import ipaddress
import json
import logging
import os
import queue
import re
import threading
import time

logger = logging.getLogger(__name__)

DEFAULT_LOGS = (
    "/var/log/nginx/access.log",
    "/var/log/apache2/access.log",
    "/var/log/httpd/access_log",
    "/var/log/caddy/access.log",
    "/home/*/logs/nginx/access.log",
)
DEFAULT_PATTERN = re.compile(r"^(?P<ip>[0-9a-fA-F:.]+) ")
RESCAN_SECONDS = 30
POLL_SECONDS = 0.5


def extract_ip(line: str, pattern: re.Pattern[str] = DEFAULT_PATTERN) -> str | None:
    if line.startswith("{"):
        try:
            request = json.loads(line).get("request", {})
        except (json.JSONDecodeError, AttributeError):
            return None
        return request.get("client_ip") or request.get("remote_ip")
    match = pattern.match(line)
    return match.group("ip") if match else None


def is_public_ip(ip: str) -> bool:
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return address.is_global and not address.is_multicast


def follow(path: str):
    while not os.path.exists(path):
        time.sleep(1)
    logger.info("tailing %s", path)
    file = open(path)
    file.seek(0, os.SEEK_END)
    inode = os.fstat(file.fileno()).st_ino
    while True:
        line = file.readline()
        if line:
            yield line
            continue
        time.sleep(POLL_SECONDS)
        try:
            if os.stat(path).st_ino != inode:
                file.close()
                file = open(path)
                inode = os.fstat(file.fileno()).st_ino
        except FileNotFoundError:
            continue


class LogWatcher:
    """Tails every log matching the given paths or globs and queues visitor IPs."""

    def __init__(self, patterns: list[str], pattern: re.Pattern[str] = DEFAULT_PATTERN):
        self.patterns = patterns
        self.pattern = pattern
        self.ips: "queue.Queue[str]" = queue.Queue()
        self._tailed: set[str] = set()

    def start(self) -> int:
        self._scan()
        threading.Thread(target=self._rescan_forever, daemon=True).start()
        return len(self._tailed)

    def _scan(self) -> None:
        for pattern in self.patterns:
            for path in sorted(glob.glob(pattern)) or ([pattern] if not glob.has_magic(pattern) else []):
                if path not in self._tailed:
                    self._tailed.add(path)
                    threading.Thread(target=self._tail, args=(path,), daemon=True).start()

    def _rescan_forever(self) -> None:
        while True:
            time.sleep(RESCAN_SECONDS)
            self._scan()

    def _tail(self, path: str) -> None:
        for line in follow(path):
            ip = extract_ip(line, self.pattern)
            if ip and is_public_ip(ip):
                self.ips.put(ip)
