"""Real downloads from a small local server. Run: venv\\Scripts\\python tests\\test_engine.py"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="uniloader-test-"))
os.environ["APPDATA"] = str(TMP / "appdata")  # before the import: never touch the real settings
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from uniloader import channels, engine, settings, system, updater, ytdlp_loader  # noqa: E402

VIDEO, HITS = TMP / "video.mp4", Counter()


class Handler(BaseHTTPRequestHandler):
    """/<speed in KB/s>/<name>.mp4 with Range support; /slow/ answers after 3 s; /dead/ is a 404."""
    protocol_version = "HTTP/1.1"

    def do_GET(self, body=True):
        kind = self.path.split("/")[1]
        HITS[self.path] += 1
        if kind == "slow":
            time.sleep(3)
        if kind == "dead":
            self.send_error(404)
            return
        if kind == "feed":
            items = "".join(f"<item><title>Item {n}</title><link>{BASE}/9000/item{n}.mp4</link></item>" for n in (1, 2, 3))
            xml = f'<?xml version="1.0"?><rss version="2.0"><channel><title>Feed</title>{items}</channel></rss>'.encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/rss+xml")
            self.send_header("Content-Length", str(len(xml)))
            self.end_headers()
            self.wfile.write(xml if body else b"")
            return
        data = VIDEO.read_bytes()
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
        start, end = (int(m[1]), int(m[2] or len(data) - 1)) if m else (0, len(data) - 1)
        self.send_response(206 if m else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if m:
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
        self.end_headers()
        try:
            for i in range(start, end + 1 if body else start, 16384):
                self.wfile.write(data[i:min(i + 16384, end + 1)])
                if kind.isdigit():
                    time.sleep(16 / int(kind))
        except OSError:
            self.close_connection = True

    def do_HEAD(self):
        self.do_GET(body=False)

    def log_message(self, *a):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.daemon_threads = True
BASE = f"http://127.0.0.1:{server.server_port}"


def opts(name, fmt="MP4 (video)", **kw):
    o = settings.config.job_settings(fmt)
    o.update(folder=str(TMP / name), embed_thumbnail=False, skip_existing=False)
    o.update(kw)
    return o


def manager(parallel=1):
    return engine.DownloadManager(lambda: parallel, lambda *a: None, lambda *a: None)


def until(check, seconds=40, what=""):
    end = time.time() + seconds
    while not check():
        assert time.time() < end, f"timed out waiting for {what}"
        time.sleep(0.05)


def finish(job, status="Done"):
    until(lambda: job.finished, what=job.url)
    assert job.status == status, (job.status, job.error, job.errors)
    return Path(job.files[0]) if job.files else None


def probe(path, what):
    return subprocess.run([engine.shutil.which("ffprobe"), "-v", "error", "-show_entries", what, "-of", "csv=p=0",
                           str(path)], capture_output=True, text=True).stdout.strip()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_helpers():
    assert engine.to_ranges([5, 1, 2, 3]) == "1-3,5" and engine.to_ranges([]) == ""
    assert engine.find_links("x https://a.com/1\nhttps://b.com/2 https://a.com/1") == ["https://a.com/1", "https://b.com/2"]
    data = system._file_list([r"C:\a b.mp4", r"C:\ف.mp3"])
    assert data[0] == 20 and data[20:].decode("utf-16-le") == "C:\\a b.mp4\0C:\\ف.mp3\0\0"
    at = engine.parse_clock("10:30 pm")
    assert time.localtime(at)[3:5] == (22, 30) and 0 < at - time.time() <= 86400 and engine.parse_clock("") == 0
    for bad in ("25:00", "soon"):
        try:
            engine.parse_clock(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert updater._numbers("v2.10") > updater._numbers("2.9.9") and updater._numbers("2.4") == updater._numbers("2.4.0")
    for msg, fix in (("Sign in to confirm you're not a bot", "login"), ("Private video. Sign in if", "login"),
                     ("HTTP Error 403: Forbidden", "update"), ("Video unavailable", ""), ("something new", "")):
        assert engine.explain(msg)[1] == fix, msg
    assert engine.explain("something new")[0] == "something new"
    assert channels.CHANNEL.match("https://www.youtube.com/@some.one?si=x")[1].endswith("@some.one")
    assert not channels.CHANNEL.match("https://www.youtube.com/playlist?list=x")


def test_settings():
    c = settings.config
    c.update(playlist=True, folder="V", audio_folder="")  # an old config with the switch stuck on
    assert c.job_settings()["playlist"] is False
    assert c.job_settings("MP3 (audio)")["folder"] == "V"
    c["audio_folder"] = "M"
    assert (c.job_settings("MP3 (audio)")["folder"], c.job_settings("MKV (video)")["folder"]) == ("M", "V")


def test_channels():
    videos = [{"id": f"v{n}", "url": f"https://y/{n}"} for n in range(300, 0, -1)]  # newest first
    real, channels._entries = channels._entries, lambda url, cookies, newest: ({"title": "C"}, videos[:newest])
    try:
        ch = channels.follow("https://www.youtube.com/@c")
        assert ch["url"].endswith("/@c/videos") and channels.new_videos(ch) == []
        del videos[:5]  # deleted by the channel: older ones move up, but they aren't new
        assert channels.new_videos(ch) == []
        videos.insert(0, {"id": "new", "url": "https://y/new"})
        assert [v[0] for v in channels.new_videos(ch)] == ["new"]
    finally:
        channels._entries = real


def test_quality():
    def pick(**kw):
        f = [dict(format_id=i, height=h, width=h * 2, vcodec=v, acodec="none", ext=e, url=BASE + "/x", protocol="https")
             for i, h, v, e in (("h264", 1080, "avc1.640028", "mp4"), ("vp9", 2160, "vp9", "webm"))]
        f.append(dict(format_id="aac", vcodec="none", acodec="mp4a.40.2", ext="m4a", url=BASE + "/x", protocol="https"))
        with engine._y().yt_dlp.YoutubeDL(dict(engine.build_options(opts("q", **kw)), simulate=True)) as y:
            return y.process_ie_result(dict(id="x", title="t", extractor="e", extractor_key="E", webpage_url=BASE,
                                            formats=f), download=False)["format_id"]
    assert pick(video_quality="2160p") == "vp9+aac"  # asking for 4K gives 4K
    assert pick(video_quality="Best") == pick(video_quality="1080p") == "h264+aac"


def test_formats():
    m = manager(3)
    mp4 = m.add(BASE + "/9000/plain.mp4", opts("mp4"))
    mp3 = m.add(BASE + "/9000/song.mp4", opts("mp3", "MP3 (audio)"))
    clip = m.add(BASE + "/9000/clip.mp4", opts("clip", clip_start=2.0, clip_end=5.0, precise_cuts=True))
    assert float(probe(finish(mp4), "format=duration")) > 11
    assert probe(finish(mp3), "stream=codec_name") == "mp3"
    assert 2.5 < float(probe(finish(clip), "format=duration")) < 3.6
    assert not (TMP / "mp4" / ".partial").exists()


def pause_resume(name, connections):
    m, url = manager(), f"{BASE}/{800 // connections}/{name}.mp4"
    job = m.add(url, opts(name, connections=connections))
    until(lambda: job.status == "Downloading" and job.progress > 0.25, what="some progress")
    m.pause(job)
    until(lambda: job.status == "Paused", 10, "pause")
    saved = sum(f.stat().st_size for f in (TMP / name / ".partial").rglob("*.part"))
    assert saved > 100_000 and not job.files, saved
    again = m.add(**{**job.to_saved(), "paused": False})  # what a restart of the app does
    assert job.to_saved()["paused"]
    path = finish(again)
    ref = finish(m.add(f"{BASE}/90000/{name}-ref.mp4", opts(name + "-ref", connections=1)))
    assert sha_streams(path) == sha_streams(ref)


def sha_streams(path):
    return subprocess.run([engine.shutil.which("ffmpeg"), "-v", "error", "-i", str(path), "-map", "0", "-c", "copy",
                           "-f", "md5", "-"], capture_output=True, text=True).stdout


def test_ytdlp_choice():
    def newer(text):
        with zipfile.ZipFile(ytdlp_loader.YTDLP_ZIP, "w") as z:
            z.writestr("yt_dlp/version.py", text)
        return ytdlp_loader._zip_is_newer()
    have = ytdlp_loader.version("yt-dlp")
    assert not newer("__version__ = '2020.01.01'") and not newer(f"__version__ = '{have}'")
    assert newer("__version__ = '2099.01.01'") and newer(f"__version__ = '{have}.1'") and newer("odd")
    ytdlp_loader.YTDLP_ZIP.unlink()


def test_pause_normal():
    pause_resume("pause-normal", 1)


def test_pause_fast():
    assert engine.aria2c_path(), "aria2 is missing"
    pause_resume("pause-fast", 8)


def test_cancel():
    m = manager(2)
    info = m.add(BASE + "/slow/info.mp4", opts("cancel1"))      # while getting video info
    down = m.add(BASE + "/300/down.mp4", opts("cancel2"))       # while downloading
    until(lambda: down.status == "Downloading" and down.progress > 0, what="download")
    m.cancel(info), m.cancel(down)
    until(lambda: info.status == down.status == "Cancelled", 8, "cancel")
    assert not list((TMP / "cancel1").rglob("*")) and not list((TMP / "cancel2").rglob("*"))


def test_queue():
    m = manager()
    first = m.add(BASE + "/500/first.mp4", opts("queue"))
    until(lambda: first.status == "Downloading" and first.progress > 0, what="start")
    m.cancel(m.add(first.url, dict(first.opts)))  # the same link twice: the first one must survive
    dead, good = m.add(BASE + "/dead/x.mp4", opts("queue")), m.add(BASE + "/9000/good.mp4", opts("queue"))
    later = m.add(BASE + "/9000/later.mp4", opts("queue"), start_at=time.time() + 3600)
    until(lambda: good.detail == "Ready", 15, "prefetch behind a dead link")
    hits = HITS["/dead/x.mp4"]
    time.sleep(2.5)
    assert HITS["/dead/x.mp4"] == hits, "dead link asked again"
    m.move(good, -1)
    assert m.jobs.index(good) < m.jobs.index(dead)
    finish(good), finish(dead, "Failed")
    assert dead.error == "This video is gone or was removed.", dead.error
    assert later.scheduled and not HITS["/9000/later.mp4"]
    m.start_now(later)
    finish(later)


def test_chapters():
    url, o = BASE + "/9000/chap.mp4", opts("chap", split_chapters=True, connections=1)
    info = engine.extract_raw(url, o)
    info["chapters"] = [{"start_time": 0, "end_time": 6, "title": "One"}, {"start_time": 6, "end_time": 12, "title": "Two"}]
    engine.info_cache.put(url, o, info)
    finish(manager().add(url, o))
    names = sorted(p.relative_to(TMP / "chap").as_posix() for p in (TMP / "chap").rglob("*") if p.is_file())
    assert names == ["chap.mp4", "chap/001 - One.mp4", "chap/002 - Two.mp4"], names


def test_playlist():
    def names(folder):
        return sorted(p.relative_to(TMP / folder).as_posix() for p in (TMP / folder).rglob("*.mp4"))
    url, m = BASE + "/feed/x", manager()
    info = engine.fetch_preview(url)
    assert info["kind"] == "playlist" and [v[0] for v in info["videos"]] == [1, 2, 3], info
    finish(m.add(url, opts("pick", playlist=True, playlist_items="1,3")))
    assert names("pick") == ["Feed/001 - Item 1.mp4", "Feed/003 - Item 3.mp4"], names("pick")
    finish(m.add(url, opts("resume", playlist=True), done=["item1"]))  # paused after the first one
    assert names("resume") == ["Feed/002 - Item 2.mp4", "Feed/003 - Item 3.mp4"], names("resume")


def test_sponsors():
    engine._y()  # the app's way in: a direct import can deadlock with the other tests
    from yt_dlp.postprocessor import SponsorBlockPP
    SponsorBlockPP._get_sponsor_segments = lambda self, vid, service: [
        {"segment": [3, 7], "category": "sponsor", "actionType": "skip", "videoDuration": 12, "description": ""}]
    url, o = BASE + "/9000/sponsored.mp4", opts("sponsors", sponsorblock=True, connections=1)
    info = engine.extract_raw(url, o)
    info.update(extractor_key="Youtube", duration=12)  # SponsorBlock only knows YouTube videos
    engine.info_cache.put(url, o, info)
    secs = float(probe(finish(manager().add(url, o)), "format=duration"))
    assert 6.5 < secs < 9.5, secs


if __name__ == "__main__":
    subprocess.run([engine.shutil.which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=12",
                    "-f", "lavfi", "-i", "sine=d=12", "-vf", "noise=alls=40:allf=t", "-c:v", "libx264", "-b:v", "3M",
                    "-preset", "ultrafast", "-c:a", "aac", "-movflags", "+faststart", str(VIDEO)], check=True)
    sys.stdout.reconfigure(encoding="utf-8")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    test_helpers(), test_settings()  # quick ones first; the rest wait on downloads, so they run side by side
    tests = {n: f for n, f in globals().items() if n.startswith("test_") and n not in ("test_helpers", "test_settings")}
    failed = 0
    print()
    with ThreadPoolExecutor(10) as pool:
        for name, job in {n: pool.submit(f) for n, f in tests.items()}.items():
            error = job.exception()
            failed += bool(error)
            print(f"{'FAIL' if error else 'ok  '} {name}", repr(error)[:600] if error else "")
    engine.shutil.rmtree(TMP, ignore_errors=True)
    print("FAILED" if failed else "all passed", flush=True)
    os._exit(bool(failed))
