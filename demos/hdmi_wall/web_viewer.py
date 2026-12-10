"""Read-only LAN preview. Only the viewer thread touches mutable FIFO buffers."""

from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import threading
import time


def encode_frame(size, pixels):
    from PIL import Image
    image = Image.frombytes("RGB", size, pixels, "raw", "BGR")
    output = BytesIO()
    image.save(output, "JPEG", quality=78)
    return output.getvalue()


class PreviewServer(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # Windows SO_REUSEADDR can take over an active listener.
    slots = threading.BoundedSemaphore(16)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        request.settimeout(4)
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class PreviewRequest(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Per-frame access logging would grow continuously.

    def do_GET(self):
        wall = self.server.wall
        try:
            if self.path == "/":
                self.reply(200, "text/html; charset=utf-8", wall.html)
            elif self.path == "/status.json":
                self.reply(200, "application/json", wall.status)
            elif self.path in wall.routes:
                device = wall.routes[self.path]
                wall.requested[device] = time.monotonic()
                frame = wall.frames.get(device)
                if frame is None:
                    self.reply(204)
                else:
                    tag, jpeg = frame
                    if self.headers.get("If-None-Match") == tag:
                        self.reply(304)
                    else:
                        self.reply(200, "image/jpeg", jpeg, tag)
            else:
                self.reply(404)
        except (ConnectionError, TimeoutError):
            pass

    def reply(self, code, content_type="text/plain", data=b"", tag=None):
        self.send_response(code)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Type", content_type)
        if code not in (204, 304):
            self.send_header("Content-Length", str(len(data)))
        if tag:
            self.send_header("ETag", tag)
        self.end_headers()
        if data:
            self.wfile.write(data)


class WebViewer:
    def __init__(self, address, width, height, fps, state):
        try:
            encode_frame((1, 1), bytes(3))
        except ImportError as exc:
            raise RuntimeError("Web preview requires Pillow. Install python3-pil on the board.") from exc
        self.size = width, height
        self.fps = fps
        self.html = Path(__file__).with_name("wall.html").read_bytes()
        self.routes = {f"/device/{page.device}.jpg": page.device for page in state.pages}
        self.requested = {}
        self.pending = {}
        self.frames = {}
        self.status = b"{}"
        host, port = address.split(":")
        self.server = PreviewServer((host, int(port)), PreviewRequest)
        self.server.wall = self
        self.encoder = ThreadPoolExecutor(max_workers=1)
        self.render(state, time.monotonic())
        self.thread = threading.Thread(target=self.server.serve_forever, args=(.1,), daemon=True)
        self.thread.start()

    def events(self, state):
        return False, False

    def render(self, state, now):
        devices = []
        for page in state.pages:
            device = page.device
            devices.append(dict(device=device, state=page.state(now), streams=page.streams,
                                link=page.pcie_link_label, tpu=page.tpu_label(now)))
            # One job per card at most. Drop intermediate frames while JPEG is busy.
            if device in self.pending:
                tag, job = self.pending[device]
                if not job.done():
                    continue
                self.frames[device] = tag, job.result()
                del self.pending[device]
            if not page.buffer.frames or now - self.requested.get(device, -10) > 2:
                self.frames.pop(device, None)
                continue
            tag = f'"{device}-{page.buffer.latest_unix_ms}-{page.buffer.frames}"'
            if device not in self.frames or self.frames[device][0] != tag:
                pixels = bytes(page.buffer.latest)
                self.pending[device] = tag, self.encoder.submit(encode_frame, self.size, pixels)
        self.status = json.dumps(dict(devices=devices, fps=self.fps)).encode()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.encoder.shutdown(wait=True)
