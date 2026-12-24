"""Keeps yt-dlp up to date (sites change often, old versions stop working), and the app itself."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

from . import __version__
from .paths import DATA_DIR, FROZEN, YTDLP_ZIP

UA = {"User-Agent": "Uniloader"}


def current_version():
    try:
        from .ytdlp_bridge import yt_dlp
        return yt_dlp.version.__version__
    except Exception:
        return "?"


def update():
    """Returns (changed, version). Raises on failure. Takes effect after a restart."""
    return _update_zip() if FROZEN else _update_pip()


def _pip_version():
    try:
        from importlib.metadata import version
        return version("yt-dlp")
    except Exception:
        return None


def _update_pip():
    before = _pip_version()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    r = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-U", "--disable-pip-version-check",
         "yt-dlp[default]"],
        capture_output=True, text=True, creationflags=flags, timeout=600)
    if r.returncode != 0:
        lines = (r.stderr or r.stdout).strip().splitlines()
        raise RuntimeError(lines[-1] if lines else "pip failed")
    after = _pip_version()
    return after != before, after or "?"


def _latest_release(repo):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={**UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def _update_zip():
    latest = _latest_release("yt-dlp/yt-dlp")["tag_name"]
    if latest == current_version():
        return False, latest
    tmp = YTDLP_ZIP.with_suffix(".part")
    req = urllib.request.Request(
        "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp", headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    if not zipfile.is_zipfile(tmp):
        tmp.unlink(missing_ok=True)
        raise RuntimeError("downloaded file is not valid")
    os.replace(tmp, YTDLP_ZIP)
    return True, latest


# ---------- the app itself ----------
def _numbers(version):
    return ([int(n) for n in re.findall(r"\d+", version)] + [0, 0, 0])[:3]


def app_update():
    """The newest Uniloader release if it's newer than this one, else None."""
    rel = _latest_release("straightupali/uniloader")
    if _numbers(rel["tag_name"]) <= _numbers(__version__):
        return None
    setup = next((a for a in rel["assets"] if a["name"] == "Uniloader-Setup.exe"), {})
    return {"version": rel["tag_name"].lstrip("v"), "page": rel["html_url"],
            "url": setup.get("browser_download_url"),
            "sha256": (setup.get("digest") or "").removeprefix("sha256:")}


def can_install(rel):
    """Only the Setup.exe version can replace itself, and only with a file it can verify."""
    return FROZEN and bool(rel["url"] and rel["sha256"])


def download_setup(rel):
    """Download the new installer and check it's the file GitHub lists. Returns its path."""
    path, sha = DATA_DIR / "Uniloader-Setup.exe", hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(rel["url"], headers=UA), timeout=60) as r, open(path, "wb") as f:
        while chunk := r.read(1 << 20):
            sha.update(chunk)
            f.write(chunk)
    if sha.hexdigest() != rel["sha256"].lower():
        path.unlink(missing_ok=True)
        raise RuntimeError("the downloaded installer is damaged")
    return path


def run_setup(path):
    """Start the installer; it reopens the app when done. Quit the app right after this."""
    subprocess.Popen([str(path), "/SILENT", "/CLOSEAPPLICATIONS"], close_fds=True)
