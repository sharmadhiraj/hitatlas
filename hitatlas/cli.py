import argparse
import functools
import hashlib
import http.server
import logging
import os
import re
import secrets
import sys
import threading
import time

import maxminddb

from hitatlas.geo import find_or_download_db, geolocate
from hitatlas.sse import Handler, broadcast
from hitatlas.tailer import DEFAULT_LOGS, DEFAULT_PATTERN, LogWatcher

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
DEDUPE_SECONDS = 10
SALT = secrets.token_bytes(8)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stderr)
logger = logging.getLogger("hitatlas")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="hitatlas", description="Live world map of your web server's visitors.")
    parser.add_argument("logs", nargs="*", help="access log files or globs (default: common nginx/apache/caddy locations)")
    parser.add_argument("--host", default="127.0.0.1", help="address to listen on (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="port to listen on (default: 8765)")
    parser.add_argument("--geoip", help="path to a .mmdb city database (default: download a free one)")
    parser.add_argument("--regex", help="custom line pattern with a named group (?P<ip>...)")
    parser.add_argument(
        "--ignore-path",
        action="append",
        default=[],
        metavar="PATH",
        help="hide hits on this URL path, * matches anything (repeat for more paths)",
    )
    parser.add_argument("--show-ip", action="store_true", help="send full visitor IPs to the browser (hidden by default)")
    return parser.parse_args()


def anonymous_id(ip: str) -> str:
    return hashlib.sha1(SALT + ip.encode()).hexdigest()[:8]


def run(args: argparse.Namespace) -> None:
    reader = maxminddb.open_database(find_or_download_db(args.geoip))
    pattern = re.compile(args.regex) if args.regex else DEFAULT_PATTERN
    watcher = LogWatcher(args.logs or list(DEFAULT_LOGS), pattern, args.ignore_path)
    count = watcher.start()
    if count == 0:
        logger.warning("no log files found yet, watching for: %s", ", ".join(watcher.patterns))
    else:
        logger.info("tailing %d log file(s)", count)
    if args.ignore_path:
        logger.info("ignoring paths: %s", ", ".join(args.ignore_path))

    recent: dict[str, float] = {}
    while True:
        ip = watcher.ips.get()
        now = time.monotonic()
        if now - recent.get(ip, -DEDUPE_SECONDS) < DEDUPE_SECONDS:
            continue
        recent[ip] = now
        if len(recent) > 5000:
            recent = {key: seen for key, seen in recent.items() if now - seen < DEDUPE_SECONDS}

        hit = geolocate(reader, ip)
        if hit is None:
            continue
        hit["id"] = anonymous_id(ip)
        if args.show_ip:
            hit["ip"] = ip
        broadcast(hit)


def main() -> None:
    args = parse_args()
    handler = functools.partial(Handler, directory=FRONTEND_DIR)
    server = http.server.ThreadingHTTPServer((args.host, args.port), handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    logger.info("open http://%s:%d/  (add ?demo to preview with fake hits)", args.host, args.port)
    try:
        run(args)
    except KeyboardInterrupt:
        logger.info("stopping")

