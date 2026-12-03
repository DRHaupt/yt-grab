# yt-grab

A small self-hosted web app for downloading YouTube videos as **MP4** (video) or **MP3** (audio).
Built with Flask + [yt-dlp](https://github.com/yt-dlp/yt-dlp) + ffmpeg.

## Quick start

```bash
git clone https://github.com/DRHaupt/yt-grab.git
cd yt-grab
./setup.sh 5050
```

Then open http://localhost:5050.

`setup.sh` installs Python 3.10+ and ffmpeg if they're missing (apt, dnf, yum, pacman, zypper, apk or Homebrew),
creates a virtualenv in `.venv`, installs the Python packages, and starts the server.

## setup.sh options

| Command | What it does |
|---|---|
| `./setup.sh` | install and run on port 8080 |
| `./setup.sh 5050` / `./setup.sh --port 5050` | install and run on port 5050 |
| `./setup.sh --host 127.0.0.1 5050` | listen on localhost only |
| `./setup.sh --install-only` | install without starting |
| `./setup.sh --service 5050` | install as a systemd service that starts on boot (Linux) |

Running `./setup.sh` again is safe; it just updates packages and starts the app.

## Configuration (environment variables)

| Variable | Default | |
|---|---|---|
| `YTGRAB_PORT` | `8080` | port |
| `YTGRAB_HOST` | `0.0.0.0` | bind address |
| `YTGRAB_DOWNLOAD_DIR` | `./downloads` | where files are stored |
| `YTGRAB_KEEP_SECONDS` | `3600` | finished files are deleted after this long |

## Command-line version

`ytdl.py` does the same from the terminal:

```bash
.venv/bin/python ytdl.py "URL" --mp3 -q 320
.venv/bin/python ytdl.py "URL" --both --max-height 1080
```

## Notes

- The app has no login. If you expose it beyond your own network, put it behind a reverse proxy with auth.
- If downloads start failing, update yt-dlp: `.venv/bin/pip install -U yt-dlp`.
- Only download content you have the right to.
