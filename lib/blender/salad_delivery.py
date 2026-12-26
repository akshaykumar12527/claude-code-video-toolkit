"""One loopback trigger for an isolated Salad queue worker. No public ingress."""

import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import time


class _Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, *args):
        # Even rejected requests can contain private values.
        pass

    def send_error(self, code, message=None, explain=None):
        self._reply(503)

    def _reply(self, status):
        body = b'{"ok":true}' if status == 200 else b'{"ok":false}'
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply(200 if self.path == "/ready" and self.server.remaining() > 0 else 503)

    def do_POST(self):
        # The SDK treats most 4xx responses as successful job output.
        jobs = self.headers.get_all("Salad-Job-Id", [])
        if len(jobs) != 1 or not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", jobs[0]):
            return self._reply(503)
        lengths = self.headers.get_all("Content-Length", [])
        if (self.path != "/render" or "Transfer-Encoding" in self.headers
                or len(lengths) != 1 or not re.fullmatch(r"[1-9][0-9]{0,2}", lengths[0])
                or self.headers.get_content_type() != "application/json"):
            return self._reply(503)
        size = int(lengths[0])
        body = self.rfile.read(size)
        try:
            pairs = json.loads(body.decode("utf-8"), object_pairs_hook=lambda items: tuple(items))
            if len(body) != size or not isinstance(pairs, tuple) or len(pairs) != 1:
                return self._reply(503)
            key, marker = pairs[0]
            if key != "toolkit_probe" or not isinstance(marker, str):
                return self._reply(503)
            digest = hashlib.sha256(marker.encode("ascii")).hexdigest()
        except (ValueError, TypeError, RecursionError):
            return self._reply(503)
        if not hmac.compare_digest(self.server.expected, digest):
            return self._reply(503)
        self._reply(self.server.deliver(jobs[0]))


class DeliveryServer(HTTPServer):
    """Serialise redeliveries and remember uncertain results until this process exits."""

    def __init__(self, expected, seconds, *, port=8080, clock=time.monotonic):
        if (not isinstance(expected, str) or not re.fullmatch("[a-f0-9]{64}", expected)
                or type(seconds) is not int or not 1 <= seconds <= 600):
            raise ValueError("Invalid delivery scope")
        self.expected = expected
        self.clock = clock
        self.deadline = clock() + seconds
        self.job = None
        self.result = None
        super().__init__(("127.0.0.1", port), _Handler)

    def remaining(self):
        return self.deadline - self.clock()

    def handle_error(self, request, client_address):
        # A disconnected SDK must not leak the payload or reset the result.
        pass

    def deliver(self, job):
        if self.remaining() <= 0 or self.job not in (None, job):
            return 503
        self.job = job
        if self.result is None:
            self.result = 500
            try:
                import market_worker

                market_worker.run(single_deadline=self.deadline)
                if self.remaining() > 0:
                    self.result = 200
            except Exception:
                # The controller must reconcile a possibly committed PUT before retry.
                pass
        return self.result

    def run(self):
        while self.remaining() > 0:
            self.timeout = max(0, min(1, self.remaining()))
            self.handle_request()


def run():
    import os

    with DeliveryServer(os.environ["CR_DELIVERY_SHA"], int(os.environ["CR_SECONDS"])) as server:
        server.run()


if __name__ == "__main__":
    run()
