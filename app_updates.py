"""Check and verify updates distributed through the official GitHub repository."""

from dataclasses import dataclass
import hashlib
import hmac
import json
from pathlib import Path
import re
import tempfile
from urllib.request import Request, urlopen


APP_VERSION = "3.5.0"
REPOSITORY = "music-dj/pdf-tools"
LATEST_RELEASE = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASE_DOWNLOADS = f"https://github.com/{REPOSITORY}/releases/download"


@dataclass(frozen=True)
class Update:
    version: str
    notes: str
    url: str
    name: str
    size: int
    digest: str


def version_parts(version):
    if not isinstance(version, str) or not re.fullmatch(r"\d{1,6}\.\d{1,6}\.\d{1,6}", version):
        raise ValueError("Unexpected release version.")
    return tuple(map(int, version.split(".")))


def check_for_update(current=APP_VERSION):
    request = Request(LATEST_RELEASE, headers={
        "User-Agent": "PDF-Master-Pro",
        "Accept": "application/vnd.github+json",
    })
    with urlopen(request, timeout=8) as response:
        release = json.loads(response.read(2 * 1024 * 1024))
    if release.get("draft") or release.get("prerelease"):
        return None
    tag = release["tag_name"]
    version = tag.removeprefix("v")
    if version_parts(version) <= version_parts(current):
        return None
    name = f"PDF-Master-Pro-v{version}-Windows-x64-Setup.exe"
    url = f"{RELEASE_DOWNLOADS}/{tag}/{name}"
    for asset in release["assets"]:
        if asset["name"] != name or asset.get("state") != "uploaded":
            continue
        size = asset.get("size")
        digest = asset.get("digest")
        if (asset.get("browser_download_url") != url or not isinstance(size, int)
                or not 0 < size < 2 * 1024**3 or not isinstance(digest, str)
                or not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest)):
            raise ValueError("The published installer is missing valid verification information.")
        return Update(version, (release.get("body") or "")[:1800], url, name, size,
                      digest.removeprefix("sha256:").lower())
    raise ValueError("The release does not contain a Windows x64 installer.")


def download_update(update):
    folder = Path(tempfile.mkdtemp(prefix="pdf-master-pro-update-"))
    partial = folder / "download.part"
    installer = folder / update.name
    digest = hashlib.sha256()
    size = 0
    try:
        request = Request(update.url, headers={"User-Agent": "PDF-Master-Pro"})
        with urlopen(request, timeout=20) as response, partial.open("wb") as target:
            if not response.geturl().startswith("https://"):
                raise ValueError("The update download must use HTTPS.")
            while chunk := response.read(256 * 1024):
                size += len(chunk)
                if size > update.size:
                    raise ValueError("The update download is larger than expected.")
                target.write(chunk)
                digest.update(chunk)
        if size != update.size or not hmac.compare_digest(digest.hexdigest(), update.digest):
            raise ValueError("The installer failed the download integrity check.")
        partial.rename(installer)
        return installer
    except Exception:
        partial.unlink(missing_ok=True)
        folder.rmdir()
        raise
