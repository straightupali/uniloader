"""Everything that needs yt-dlp itself. Importing it is slow, so the rest of the app
reaches it through engine._y(), after the window is on screen."""
import threading

from . import ytdlp_loader

ytdlp_loader.install()  # a newer yt-dlp from the updater wins over the bundled one

import yt_dlp
from yt_dlp.cookies import YoutubeDLCookieJar, extract_cookies_from_browser
from yt_dlp.downloader import external as _external
from yt_dlp.extractor import gen_extractor_classes
from yt_dlp.postprocessor.common import PostProcessor
from yt_dlp.utils import DownloadCancelled, download_range_func, parse_bytes, sanitize_filename, sanitize_path

# Remember the aria2c process each worker thread starts, so Cancel can stop it.
procs = {}


class _TrackedPopen(_external.Popen):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        procs[threading.get_ident()] = self


_external.Popen = _TrackedPopen


class VDCapturePP(PostProcessor):
    """Runs just before each video downloads: tells the watcher the expected size."""

    def __init__(self, watcher):
        super().__init__(None)
        self.watcher = watcher

    def run(self, info):
        self.watcher.begin(info)
        return [], info
