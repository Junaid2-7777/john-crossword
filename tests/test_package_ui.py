"""Build the offline dashboard archive with a tiny, local static export."""

import json
import tempfile
import unittest
import zipfile
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from web import package_ui


class DashboardPackageTests(unittest.TestCase):
    def test_metadata_order_does_not_change_the_packaged_dashboard(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        output, archive = root / "out", root / "dashboard.zip"
        fonts = output / "_next" / "static"
        fonts.mkdir(parents=True)
        (fonts / "font.woff2").write_bytes(b"font")
        (output / "john.svg").write_bytes(b"logo")
        self.enterContext(patch.multiple(package_ui, ROOT=root, OUTPUT=output, ARCHIVE=archive))
        self.enterContext(patch.object(package_ui, "notices", return_value=b"licenses"))
        self.enterContext(patch("builtins.print"))

        theme = b'<meta name="theme-color" content="#f8f7f2"/>'
        size = b'<meta name="next-size-adjust" content=""/>'
        body = b"</head><body>" + size + theme + b"</body>"

        def build(tags):
            (output / "index.html").write_bytes(b"<head>" + tags + body)
            package_ui.main()
            return archive.read_bytes()

        original = build(theme + size)
        self.assertEqual(build(size + theme), original)
        with zipfile.ZipFile(archive) as bundle:
            page = bundle.read("index.html")
            self.assertEqual(page, b"<head>" + theme + size + body)
            manifest = json.loads(bundle.read("assets.json"))
            self.assertEqual(manifest["index.html"], sha256(page).hexdigest())
