"""Followed channels and playlists: finds videos that appeared since the last check."""
import re

from . import engine
from .settings import JsonFile

saved = JsonFile("channels.json", list)  # [{"url", "title", "seen": [ids]}]
CHANNEL = re.compile(r"(https?://(?:www\.|m\.)?youtube\.com/(?:@[^/?#]+|(?:channel|c|user)/[^/?#]+))/?(?:[?#].*)?$", re.I)


def _entries(url, cookies, newest):
    opts = dict(engine.base_options(), extract_flat="in_playlist", skip_download=True,
                logger=engine._Logger(engine.Job(url, {})))
    if url.endswith("/videos"):  # newest first, so the top of the list is enough
        opts["playlistend"] = newest
    with engine.open_ydl(opts, cookies) as ydl:
        info = ydl.extract_info(url, download=False) or {}
        # upcoming and live videos count as new once they can be downloaded
        ready = [e for e in info.get("entries") or [] if e and e.get("id") and e.get("url")
                 and e.get("live_status") not in ("is_upcoming", "is_live", "post_live")]
    return info, ready


def follow(url, cookies=None):
    """A new entry for the list. Everything already on the channel counts as seen."""
    m = CHANNEL.match(url)
    url = m.group(1) + "/videos" if m else url
    # remember more than a check looks at: when a video is deleted, older ones move up the list
    info, entries = _entries(url, cookies, newest=150)
    if not entries:
        raise ValueError("That link isn't a channel or playlist with videos.")
    return {"url": url, "title": info.get("channel") or info.get("title") or url, "seen": [e["id"] for e in entries]}


def new_videos(channel, cookies=None):
    """[(id, url, title)] not seen before, oldest first."""
    seen = set(channel["seen"])
    return [(e["id"], e["url"], e.get("title") or "") for e in reversed(_entries(channel["url"], cookies, newest=30)[1])
            if e["id"] not in seen]
