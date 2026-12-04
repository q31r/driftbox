# tests/test_server.py
import hashlib
import http.client
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import quote

from driftbox.config import Settings
from driftbox.server import create_server, parse_range


def start(pin=None, max_mb=64):
    tmp = tempfile.TemporaryDirectory()
    settings = Settings(
        host="127.0.0.1", port=0, storage_dir=Path(tmp.name),
        max_upload_bytes=max_mb * 1024 * 1024, pin=pin, open_browser=False
    )
    httpd = create_server(settings)
    httpd.on_log = lambda ip, msg: None
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, tmp


class Client:
    def __init__(self, httpd):
        self.port = httpd.server_address[1]
        self.cookie = ""

    def call(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = dict(headers or {})
        if self.cookie:
            h["Cookie"] = self.cookie
        conn.request(method, path, body=body, headers=h)
        res = conn.getresponse()
        data = res.read()
        conn.close()
        return res, data

    def json(self, *args, **kw):
        res, data = self.call(*args, **kw)
        return res.status, json.loads(data or b"{}")


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.httpd, self.tmp = start()
        self.c = Client(self.httpd)

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def upload(self, name, data):
        return self.c.json("POST", "/api/upload?name=" + quote(name), body=data)

    def test_page_and_assets_are_served(self):
        for path in ("/", "/assets/style.css", "/assets/app.js"):
            self.assertEqual(self.c.call("GET", path)[0].status, 200, path)

    def test_upload_list_download_delete(self):
        status, info = self.upload("IMG_1.HEIC", b"heic-bytes")
        self.assertEqual((status, info["name"]), (201, "IMG_1.HEIC"))
        self.assertEqual(self.upload("IMG_1.HEIC", b"x")[1]["name"], "IMG_1 (1).HEIC")
        _, listing = self.c.json("GET", "/api/files")
        self.assertEqual(listing["stats"]["count"], 2)
        res, data = self.c.call("GET", "/files/IMG_1.HEIC?dl=1")
        self.assertEqual(data, b"heic-bytes")
        self.assertTrue(res.getheader("Content-Disposition").startswith("attachment"))
        self.assertEqual(self.c.json("DELETE", "/api/files/" + quote("IMG_1.HEIC"))[0], 200)
        self.assertEqual(self.c.json("DELETE", "/api/files/" + quote("IMG_1.HEIC"))[0], 404)

    def test_every_file_is_stored_byte_for_byte_with_its_own_name(self):
        samples = {
            "IMG_1.HEIC": os.urandom(5000), "clip.MOV": os.urandom(70000), "raw.DNG": os.urandom(9000),
            "a.webp": os.urandom(300), "doc.docx": b"PK\x03\x04" + os.urandom(900),
            "noext": b"\x00\xff\x00", "text.TXT": b"a\r\nb\r\n"
        }
        for name, data in samples.items():
            self.assertEqual(self.upload(name, data)[1]["name"], name)
            self.assertEqual(self.c.call("GET", "/files/" + quote(name) + "?dl=1")[1], data, name)

    def test_unicode_names_download(self):
        self.upload("سلام.txt", b"hi")
        res, data = self.c.call("GET", "/files/" + quote("سلام.txt"))
        self.assertEqual((res.status, data), (200, b"hi"))

    def test_range_requests(self):
        self.upload("r.bin", bytes(range(100)))
        res, data = self.c.call("GET", "/files/r.bin", headers={"Range": "bytes=10-19"})
        self.assertEqual((res.status, data), (206, bytes(range(10, 20))))
        self.assertEqual(res.getheader("Content-Range"), "bytes 10-19/100")
        self.assertEqual(self.c.call("GET", "/files/r.bin", headers={"Range": "bytes=500-"})[0].status, 416)

    def test_etag_gives_304(self):
        self.upload("e.txt", b"abc")
        res, _ = self.c.call("GET", "/files/e.txt")
        res2, _ = self.c.call("GET", "/files/e.txt", headers={"If-None-Match": res.getheader("ETag")})
        self.assertEqual(res2.status, 304)

    def test_path_traversal_is_blocked(self):
        for path in ("/files/..%2Frun.py", "/files/../run.py", "/run.py", "/driftbox/server.py"):
            self.assertEqual(self.c.call("GET", path)[0].status, 404, path)

    def test_uploaded_files_cannot_run_scripts(self):
        self.upload("x.html", b"<script>alert(1)</script>")
        res, _ = self.c.call("GET", "/files/x.html")
        self.assertTrue(res.getheader("Content-Type").startswith("text/plain"))
        self.assertEqual(res.getheader("Content-Security-Policy"), "sandbox")

    def test_share_url_follows_the_host_the_page_was_opened_with(self):
        _, info = self.c.json("GET", "/api/info", headers={"Host": "172.20.10.2:8000"})
        self.assertEqual(info["url"], "http://172.20.10.2:8000")
        _, info = self.c.json("GET", "/api/info", headers={"Host": "evil.example/<x>"})
        self.assertNotIn("evil", info["url"])

    def test_parse_range(self):
        self.assertEqual(parse_range("bytes=-5", 100), (95, 99))
        self.assertEqual(parse_range("bytes=90-", 100), (90, 99))
        self.assertIsNone(parse_range("garbage", 100))
        with self.assertRaises(ValueError):
            parse_range("bytes=100-", 100)


class OriginalBytesTests(unittest.TestCase):
    CASES = {
        "IMG_0001.HEIC": 3_000_001,
        "clip.MOV": 2_097_152,
        "photo.DNG": 1_048_577,
        "image.webp": 4096,
        "archive.tar.gz": 777,
        "no-extension": 123,
        "empty.bin": 0,
    }

    def setUp(self):
        self.httpd, self.tmp = start()
        self.c = Client(self.httpd)

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def test_upload_download_and_disk_are_byte_identical(self):
        for name, size in self.CASES.items():
            data = os.urandom(size)
            status, info = self.c.json(
                "POST", "/api/upload?name=" + quote(name), body=data,
                headers={"Content-Type": "image/jpeg"}
            )
            self.assertEqual((status, info["name"]), (201, name), name)
            on_disk = (Path(self.tmp.name) / name).read_bytes()
            self.assertEqual(hashlib.sha256(on_disk).digest(), hashlib.sha256(data).digest(), f"disk: {name}")
            _, served = self.c.call("GET", "/files/" + quote(name) + "?dl=1")
            self.assertEqual(served, data, f"download: {name}")

    def test_range_chunks_reassemble_to_the_original(self):
        data = os.urandom(1_500_000)
        self.c.json("POST", "/api/upload?name=movie.MOV", body=data)
        parts, pos = [], 0
        while pos < len(data):
            end = min(pos + 400_000, len(data)) - 1
            res, chunk = self.c.call("GET", "/files/movie.MOV", headers={"Range": f"bytes={pos}-{end}"})
            self.assertEqual(res.status, 206)
            parts.append(chunk)
            pos = end + 1
        self.assertEqual(b"".join(parts), data)


class LimitTests(unittest.TestCase):
    def test_oversized_upload_is_rejected(self):
        httpd, tmp = start(max_mb=0)
        try:
            status, body = Client(httpd).json("POST", "/api/upload?name=a.bin", body=b"123")
            self.assertEqual(status, 413)
            self.assertIn("error", body)
        finally:
            httpd.shutdown()
            httpd.server_close()
            tmp.cleanup()


class PinTests(unittest.TestCase):
    def test_pin_protects_everything_but_the_page(self):
        httpd, tmp = start(pin="4321")
        c = Client(httpd)
        try:
            self.assertEqual(c.call("GET", "/")[0].status, 200)
            self.assertEqual(c.call("GET", "/api/files")[0].status, 401)
            self.assertEqual(c.json("POST", "/api/login", body=b'{"pin":"0000"}')[0], 403)
            res, _ = c.call("POST", "/api/login", body=b'{"pin":"4321"}')
            self.assertEqual(res.status, 200)
            c.cookie = res.getheader("Set-Cookie").split(";")[0]
            self.assertEqual(c.call("GET", "/api/files")[0].status, 200)
        finally:
            httpd.shutdown()
            httpd.server_close()
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()