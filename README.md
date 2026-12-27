# Uniloader 2.5.0

A Windows app for downloading video and audio from YouTube and 1,000+ other sites, built on yt-dlp.

## Install (pick one)

**Quick install:** double-click `install.bat`. It installs Python if needed, the app, FFmpeg, Deno (YouTube needs it) and aria2 (fast mode), plus Desktop/Start-menu shortcuts and the `ytdl://` link used by the Chrome button. Run it again any time to repair or upgrade.

**Real Setup.exe:** double-click `build_setup.bat` once. It builds `Output\Uniloader-Setup.exe`, a normal installer you can copy to any Windows PC (no Python needed there). It installs PyInstaller and Inno Setup for the build.

To remove: `uninstall.bat` for the quick install, or *Apps & features* for the Setup.exe install. Your downloaded files are never deleted.

## Chrome button

1. Open `chrome://extensions` and turn on **Developer mode**
2. **Load unpacked**, then choose the `chrome_extension` folder (Settings > Chrome button > *Set up…* opens it)
3. Click the toolbar button, or right-click a page/link > **Uniloader** > Download video / Download audio (MP3) / Download with options...

The first time, Chrome asks "Open Uniloader?". Tick **Always allow**.

**No extension?** Settings > Chrome button > Bookmarklet > *Copy*, then make a new bookmark and paste it as the URL. Clicking that bookmark on a video page does the same as the toolbar button.

**Chrome Web Store:** the extension is store-ready (icons, minimal permissions, no data collected), but Google's store policy doesn't allow extensions that download from YouTube, so expect a rejection. Developer mode or the bookmarklet is the practical route. It also works in Edge, Brave and other Chromium browsers.

## What it can do

- **Several links at once:** paste them together, separated by spaces or new lines.
- **Presets:** *Best video* (4K MKV), *Small file* (480p MP4), *Music* (320 kbps MP3).
- **Playlists:** paste the link, then *Choose videos…* to pick only some of them.
- **Queue:** pause, resume, reorder, start at a set time, and shut down the PC when everything is done.
- **Copy:** puts the finished file itself on the clipboard, ready to paste into WhatsApp, Discord, an email or a folder.
- **Channels:** follow a channel or playlist and its new videos download by themselves while the app is running.
- **More options:** cut out sponsor messages (uses [SponsorBlock](https://sponsor.ajay.app)), save each chapter as its own file, subtitles, clips.
- **Music folder:** Settings > Folders keeps MP3 and M4A files apart from videos.

## Tips

- **Login from:** for private, age-restricted, Instagram or Facebook videos. **Firefox** is the most reliable choice; Chrome on Windows encrypts its cookies in a way yt-dlp often can't read.
- **Downloads failing suddenly?** Settings > *Check for updates*. Sites change and yt-dlp catches up within days. Auto-update does this daily, and tells you when there is a new Uniloader.
- **Speed:** fast mode downloads each file over several connections (Settings > Advanced > *Connections per download*, default 8). If a site doesn't like it, the app retries that download in normal mode automatically. Also try *Downloads at once* = 2–3 for queues, and leave *Precise clip cuts* off for instant clips.
- **Faster start:** press Preview (or just Ctrl+V into the link box): the download then skips the "getting video info" step. Links waiting in the queue get their info in advance.
- **4K in MP4:** pick 1440p or 2160p as the quality. *Best* stops at 1080p on YouTube while *MP4: prefer H.264* is on (Settings > Advanced).
- **Problems:** Settings > Advanced > *Log file*.

Files: settings, history, queue and followed channels live in `%APPDATA%\Uniloader`.

Tests: `venv\Scripts\python tests\test_engine.py` (real downloads from a local test server, about 20 seconds).
