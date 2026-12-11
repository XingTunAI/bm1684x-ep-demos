import contextlib
from http.client import HTTPConnection
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path]):
    import showcase
    import viewer
    from web_viewer import WebViewer


class WebTests(unittest.TestCase):
    def test_showcase_to_supervisor(self):
        args = showcase.arguments(["--root", "/board", "--devices", "1,3", "--web", "192.168.1.2:8080"])
        with patch.object(showcase.sys, "platform", "win32"):
            plan = showcase.build_plan(args)
        command = plan["run_command"][2:]
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "config.json"
            config.write_text(json.dumps(plan["device_configuration"]))
            command[command.index("--device-config") + 1] = str(config)
            runner = showcase.multi_run
            multi = runner.build_plan(runner.arguments(command))
        self.assertEqual(multi["viewer_command"][-2:], ["--web", args.web])
        self.assertNotIn("DISPLAY", multi["viewer_environment"])
        self.assertEqual(multi["viewer_manifest"]["fps"], 8)
        self.assertEqual(multi["selected_devices"], [1, 3])
        for worker in multi["workers"]:
            self.assertNotIn("--web", worker["worker_command"])
            self.assertEqual(worker["preview_fps"], 8)
            self.assertEqual(worker["infer_fps"], 0)

    def test_invalid_binding(self):
        for address in ("8080", "example:80", "127.0.0.1:0", "0.0.0.0:65536", "999.0.0.1:1"):
            with self.subTest(address=address), contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                showcase.arguments(["--root", "/board", "--web", address])

    def test_http_preview_is_read_only_and_encodes_only_requested_cards(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Optional web viewer dependency Pillow unavailable")
        pages = [viewer.DevicePage(i, Path("unused"), Path("private"), 12, 4) for i in (1, 3)]
        state = viewer.ViewerState(pages)
        wall = WebViewer("127.0.0.1:0", 2, 2, 8, state)
        self.addCleanup(wall.close)
        with self.assertRaises(OSError):
            WebViewer("127.0.0.1:" + str(wall.server.server_port), 2, 2, 8, state)

        def request(path, headers=None):
            conn = HTTPConnection(*wall.server.server_address, timeout=3)
            try:
                conn.request("GET", path, headers=headers or {})
                response = conn.getresponse()
                return response.status, response.getheader("ETag"), response.read()
            finally:
                conn.close()

        self.assertIn(b"BM1684X", request("/")[2])
        self.assertEqual(request("/run.json")[0], 404)
        self.assertEqual(request("/device/0.jpg")[0], 404)
        self.assertEqual(request("/device/3.jpg")[0], 204)
        for page in pages:
            page.buffer.feed(bytes([0, 0, 255]) * 4, time.monotonic(), 1)
        wall.render(state, time.monotonic())
        self.assertEqual(list(wall.pending), [3])
        wall.pending[3][1].result(timeout=3)
        wall.render(state, time.monotonic())
        status, tag, jpeg = request("/device/3.jpg")
        self.assertEqual(status, 200)
        self.assertGreater(Image.open(BytesIO(jpeg)).getpixel((0, 0))[0], 240)
        self.assertEqual(request("/device/3.jpg", {"If-None-Match": tag})[0], 304)
        data = json.loads(request("/status.json")[2])
        self.assertEqual([item["device"] for item in data["devices"]], [1, 3])
        self.assertNotIn("private", str(data))
        wall.render(state, time.monotonic() + 3)
        self.assertEqual(request("/device/3.jpg")[0], 204)

    def test_stream_sends_frames_and_closes_idle_connection(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Optional web viewer dependency Pillow unavailable")
        page = viewer.DevicePage(1, Path("unused"), Path("private"), 12, 1)
        state = viewer.ViewerState([page])
        wall = WebViewer("127.0.0.1:0", 2, 2, 24, state)
        self.addCleanup(wall.close)
        conn = HTTPConnection(*wall.server.server_address, timeout=3)
        self.addCleanup(conn.close)
        conn.request("GET", "/device/1.mjpg")
        res = conn.getresponse()
        self.addCleanup(res.close)
        self.assertEqual(res.status, 200)
        self.assertIn("boundary=epframe", res.getheader("Content-Type"))
        for i, channel in enumerate((2, 1)):
            pixel = bytearray(3)
            pixel[channel] = 255
            page.buffer.feed(bytes(pixel) * 4, time.monotonic(), i)
            wall.render(state, time.monotonic())
            wall.pending[1][1].result(timeout=3)
            wall.render(state, time.monotonic())
            self.assertEqual(res.readline(), b"--epframe\r\n")
            self.assertEqual(res.readline(), b"Content-Type: image/jpeg\r\n")
            size = int(res.readline().split(b":")[1])
            self.assertEqual(res.readline(), b"\r\n")
            jpeg = res.read(size)
            self.assertGreater(Image.open(BytesIO(jpeg)).getpixel((0, 0))[2-channel], 240)
            self.assertEqual(res.readline(), b"\r\n")
        wall.close()
        self.assertEqual(res.read(), b"--epframe--\r\n")
        self.assertEqual(wall.subscribers[1], 0)

    def test_full_stream_capacity_preserves_status_and_snapshot_access(self):
        try:
            import PIL
        except ImportError:
            self.skipTest("Optional web viewer dependency Pillow unavailable")
        page = viewer.DevicePage(1, Path("unused"), Path("private"), 12, 1)
        wall = WebViewer("127.0.0.1:0", 2, 2, 24, viewer.ViewerState([page]))
        self.addCleanup(wall.close)

        def open_request(path):
            conn = HTTPConnection(*wall.server.server_address, timeout=3)
            self.addCleanup(conn.close)
            conn.request("GET", path)
            response = conn.getresponse()
            self.addCleanup(response.close)
            return response

        clients = [open_request("/device/1.mjpg") for _ in range(8)]
        self.assertTrue(all(client.status == 200 for client in clients))
        self.assertEqual(open_request("/device/1.mjpg").status, 503)
        self.assertEqual(open_request("/status.json").status, 200)
        self.assertEqual(open_request("/device/1.jpg").status, 204)
        self.assertEqual(open_request("/device/99.mjpg").status, 404)
