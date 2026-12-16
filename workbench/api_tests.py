"""Run separately with the workbench environment."""

import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image

from workbench.server import app, worker


def png():
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), "orange").save(buf, "PNG")
    return buf.getvalue()


def page(name):
    return (
        name
        + "\nsize: 8,8\nformat: RGBA8888\nfilter: Linear,Linear\nrepeat: none\n"
        + name[:-4]
        + "\n  rotate: false\n  xy: 1,1\n  size: 6,6\n  orig: 6,6\n  offset: 0,0\n  index: -1\n"
    )


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Workbench": "1"})
        self.data = {"skeleton": {"spine": "3.8.99", "width": 8}, "bones": [{"name": "root"}]}
        self.files = {
            "rig.json": json.dumps(self.data),
            "custom.atlas": page("one.png") + "\n" + page("two.png"),
            "one.png": png(),
            "two.png": png(),
        }

    def post(self, **recipe):
        return self.client.post(
            "/api/process",
            files=[("files", (name, b)) for name, b in self.files.items()],
            data={"recipe": json.dumps(recipe)},
        )

    def test_isolated_multipage(self):
        for flags in ({}, {"resize": True}, {"pixel": True}, {"resize": True, "pixel": True}):
            r = self.post(**flags)
            self.assertEqual(r.status_code, 200, r.content[:140])
            with ZipFile(io.BytesIO(r.content)) as z:
                stats = json.loads(z.read("_manifest"))["stats"]
                self.assertEqual(stats["bounds"]["width"], 4 if flags.get("resize") else 8)
                self.assertEqual(stats["counts"]["pages"], 2)
                self.assertEqual(
                    stats["bytes"]["total"],
                    sum(len(z.read(n)) for n in z.namelist() if n != "_manifest"),
                )
                if flags.get("pixel"):
                    self.assertIn(b"Nearest,Nearest", z.read("rig.atlas"))
                if not flags.get("resize"):
                    self.assertEqual(z.read("rig.json"), self.files["rig.json"].encode())

    def test_guards(self):
        for params in (
            {"percent": 201},
            {"block": 0},
            {"colors": 500},
            {"folder": "outside"},
            {"threshold": -1},
        ):
            self.assertEqual(self.post(**params).status_code, 422)
        self.assertEqual(
            self.client.post("/api/sample", headers={"Origin": "https://example.org"}).status_code, 403
        )
        self.assertEqual(
            self.client.post("/api/sample", headers={"Host": "example.org"}).status_code, 400
        )
        self.assertEqual(
            self.client.post("/api/process", headers={"Content-Length": "50000000"}).status_code, 413
        )
        for name in ("../hidden.png", "C:/secret.png", "NUL.png", "file:stream.png"):
            self.files["custom.atlas"] = page(name)
            self.assertEqual(self.post().status_code, 400)
        self.files["custom.atlas"] = page("one.png").replace("orig: 6,6", "orig: 65536,65536")
        self.assertEqual(self.post().status_code, 400)

    def test_reject_external_page_and_filename(self):
        self.files["../extra.png"] = png()
        self.assertEqual(self.post().status_code, 400)
        self.files.pop("../extra.png")
        self.files["custom.atlas"] = page("../one.png")
        self.assertEqual(self.post().status_code, 400)

    def test_shutdown_guards(self):
        url = "http://127.0.0.1:8765"
        client = TestClient(
            app, base_url=url, client=("127.0.0.1", 50000), headers={"X-Workbench": "1"}
        )
        browser = {"Origin": url, "Sec-Fetch-Site": "same-origin"}
        server = SimpleNamespace(should_exit=False)
        with (
            patch.object(app.state, "server", server, create=True),
            patch.object(app.state, "instance", {"key": "private"}, create=True),
        ):
            for headers in (
                {},
                {"X-Workbench-Key": "wrong"},
                {**browser, "Origin": "https://example.org"},
            ):
                self.assertEqual(client.post("/api/shutdown", headers=headers).status_code, 403)
            with worker:
                self.assertEqual(client.post("/api/shutdown", headers=browser).status_code, 409)
            self.assertFalse(server.should_exit)
            self.assertEqual(client.post("/api/shutdown", headers=browser).status_code, 200)
            self.assertTrue(server.should_exit)
            self.assertEqual(client.post("/api/sample").status_code, 409)

    def test_bad_asset(self):
        self.files["rig.json"] = self.files["rig.json"].replace("3.8.99", "4.2.0")
        self.assertIn("3.8", self.post().json()["error"])
        self.files.pop("one.png")
        self.assertIn("one.png", self.post().json()["error"])
