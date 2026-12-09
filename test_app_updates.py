"""Test release selection, integrity verification, and the background update UI."""

import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import app_updates
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication


TAG = "v3.10.0"
NAME = f"PDF-Master-Pro-{TAG}-Windows-x64-Setup.exe"
URL = f"{app_updates.RELEASE_DOWNLOADS}/{TAG}/{NAME}"
PAYLOAD = b"test installer payload"
ASSET = {"name": NAME, "state": "uploaded", "size": len(PAYLOAD),
         "digest": "sha256:" + hashlib.sha256(PAYLOAD).hexdigest(), "browser_download_url": URL}
RELEASE = {"tag_name": TAG, "body": "Update notes", "assets": [ASSET]}


def check_release(release, version="3.5.0"):
    with patch.object(app_updates, "urlopen", return_value=BytesIO(json.dumps(release).encode())):
        return app_updates.check_for_update(version)


def main():
    update = check_release(RELEASE)
    assert update.version == "3.10.0"
    assert check_release(RELEASE, "3.10.0") is None
    assert check_release(RELEASE, "3.11.0") is None
    assert check_release(dict(RELEASE, prerelease=True)) is None
    for asset in (dict(ASSET, digest=None), dict(ASSET, browser_download_url="https://example.com/setup.exe")):
        try:
            check_release(dict(RELEASE, assets=[asset]))
        except ValueError:
            pass
        else:
            raise AssertionError("Unverifiable release accepted")

    class Response(BytesIO):
        def geturl(self):
            return URL

    with TemporaryDirectory() as folder, patch.object(app_updates.tempfile, "tempdir", folder):
        with patch.object(app_updates, "urlopen", return_value=Response(PAYLOAD)):
            installer = app_updates.download_update(update)
        assert installer.name == NAME and installer.read_bytes() == PAYLOAD
        installer.unlink()
        installer.parent.rmdir()
        for body in (b"short", b"x" * len(PAYLOAD), PAYLOAD + b"extra"):
            with patch.object(app_updates, "urlopen", return_value=Response(body)):
                try:
                    app_updates.download_update(update)
                except ValueError:
                    assert not list(Path(folder).iterdir())
                else:
                    raise AssertionError("Damaged download accepted")

    app = QApplication([])
    module = runpy.run_path(str(Path(__file__).with_name("PDF editor tool.py")))
    with TemporaryDirectory() as folder:
        settings = module["QSettings"](str(Path(folder) / "settings.ini"), module["QSettings"].Format.IniFormat)
        with patch.dict(module["ModernUI"].check_app_updates.__globals__,
                        {"QSettings": lambda *_: settings}):
            window = module["ModernUI"]()
            window.offer_app_update = lambda result: received.append(result)
            received = []
            with patch.object(app_updates, "check_for_update", return_value=update) as check:
                window.check_app_updates()
                for _ in range(12):
                    if received:
                        break
                    QTest.qWait(50)
                assert received == [update] and window.btn_update.isEnabled()
                window.check_app_updates()
                assert check.call_count == 1
            window.close()
    print("PASS: version checks, trusted installer metadata, SHA-256, failed download cleanup, daily asynchronous check")


if __name__ == "__main__":
    main()
