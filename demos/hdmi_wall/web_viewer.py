"""Read-only LAN preview. Only the viewer thread touches mutable FIFO buffers."""

from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import socket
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
                with wall.changed:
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
            elif self.path in wall.stream_routes:
                self.stream(wall, wall.stream_routes[self.path])
            else:
                self.reply(404)
        except (ConnectionError, TimeoutError):
            pass

    def stream(self, wall, device):
        # Keep handler slots available for status, snapshots and switching cards.
        if not wall.stream_slots.acquire(blocking=False):
            self.reply(503)
            return
        with wall.changed:
            wall.subscribers[device] += 1
        try:
            self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 128 * 1024)
            self.headers_for(200, "multipart/x-mixed-replace; boundary=epframe")
            self.end_headers()
            last = None
            while True:
                with wall.changed:
                    available = wall.changed.wait_for(
                        lambda: wall.closing or (device in wall.frames and wall.frames[device][0] != last),
                        timeout=5)
                    if not available or wall.closing:
                        break
                    last, jpeg = wall.frames[device]
                # No per-client queue. After a slow write, take the newest completed frame.
                self.wfile.write(b"--epframe\r\nContent-Type: image/jpeg\r\nContent-Length: " +
                                 str(len(jpeg)).encode() + b"\r\n\r\n")
                self.wfile.write(jpeg)
                self.wfile.write(b"\r\n")
            self.wfile.write(b"--epframe--\r\n")
        finally:
            with wall.changed:
                wall.subscribers[device] -= 1
            wall.stream_slots.release()

    def headers_for(self, code, content_type):
        self.send_response(code)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Type", content_type)

    def reply(self, code, content_type="text/plain", data=b"", tag=None):
        self.headers_for(code, content_type)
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
        self.stream_routes = {f"/device/{page.device}.mjpg": page.device for page in state.pages}
        self.changed = threading.Condition()
        self.subscribers = {page.device: 0 for page in state.pages}
        self.stream_slots = threading.BoundedSemaphore(8)
        self.closing = False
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

    def encode_and_publish(self, device, tag, pixels):
        jpeg = encode_frame(self.size, pixels)
        with self.changed:
            self.frames[device] = tag, jpeg
            self.changed.notify_all()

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
                job.result()
                del self.pending[device]
            with self.changed:
                if not page.buffer.frames or (not self.subscribers[device] and now - self.requested.get(device, -10) > 2):
                    self.frames.pop(device, None)
                    continue
                tag = f'"{device}-{page.buffer.latest_unix_ms}-{page.buffer.frames}"'
                if device in self.frames and self.frames[device][0] == tag:
                    continue
            pixels = bytes(page.buffer.latest)
            self.pending[device] = tag, self.encoder.submit(self.encode_and_publish, device, tag, pixels)
        self.status = json.dumps(dict(devices=devices, fps=self.fps)).encode()

    def close(self):
        with self.changed:
            self.closing = True
            self.changed.notify_all()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.encoder.shutdown(wait=True)
