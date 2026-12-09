import collections
import http.server
import json
import logging
import queue
import threading

logger = logging.getLogger(__name__)

KEEPALIVE_SECONDS = 15
HISTORY_SIZE = 20

_subscribers: list["queue.Queue[str]"] = []
_history: collections.deque[str] = collections.deque(maxlen=HISTORY_SIZE)
_lock = threading.Lock()


def broadcast(hit: dict[str, object]) -> None:
    payload = json.dumps(hit)
    with _lock:
        _history.append(payload)
        for subscriber in _subscribers:
            try:
                subscriber.put_nowait(payload)
            except queue.Full:
                pass


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/events":
            self._stream_events()
        elif self.path == "/health":
            self._send_text("ok")
        else:
            super().do_GET()

    def _send_text(self, text: str) -> None:
        body = text.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _stream_events(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        mailbox: "queue.Queue[str]" = queue.Queue(maxsize=100)
        with _lock:
            history = list(_history)
            _subscribers.append(mailbox)
        try:
            self.wfile.write(f"event: history\ndata: {json.dumps([json.loads(h) for h in history])}\n\n".encode())
            self.wfile.flush()
            while True:
                try:
                    self.wfile.write(f"data: {mailbox.get(timeout=KEEPALIVE_SECONDS)}\n\n".encode())
                except queue.Empty:
                    self.wfile.write(b": keepalive\n\n")
                self.wfile.flush()
        except OSError:
            pass
        finally:
            with _lock:
                _subscribers.remove(mailbox)

    def log_message(self, format: str, *args: object) -> None:
        pass
