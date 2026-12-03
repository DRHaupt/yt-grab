#!/usr/bin/env python3
"""yt-grab: a small web app for downloading YouTube videos as MP3 or MP4."""
import os
import shutil
import threading
import time
import uuid
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, send_from_directory
import yt_dlp

BASE = Path(__file__).resolve().parent
DOWNLOAD_DIR = Path(os.environ.get("YTGRAB_DOWNLOAD_DIR", BASE / "downloads"))
KEEP_SECONDS = int(os.environ.get("YTGRAB_KEEP_SECONDS", 3600))  # delete files after 1h
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__, static_folder=str(BASE / "static"))
jobs: dict[str, dict] = {}
lock = threading.Lock()


def build_opts(job_id: str, fmt: str, quality: str, max_height: str) -> dict:
    outdir = DOWNLOAD_DIR / job_id
    opts = {
        "outtmpl": str(outdir / "%(title)s.%(ext)s"),
        "windowsfilenames": True,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [lambda d: on_progress(job_id, d)],
        "postprocessor_hooks": [lambda d: on_postprocess(job_id, d)],
    }
    if fmt == "mp3":
        opts.update({
            "format": "bestaudio/best",
            "writethumbnail": True,
            "postprocessors": [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": quality},
                {"key": "FFmpegMetadata"},
                {"key": "EmbedThumbnail"},
            ],
        })
    else:
        h = f"[height<={max_height}]" if max_height.isdigit() else ""
        opts.update({
            "format": f"bv*{h}[vcodec^=avc1]+ba[acodec^=mp4a]/bv*{h}+ba/b{h}/b",
            "merge_output_format": "mp4",
            "postprocessors": [
                {"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"},
                {"key": "FFmpegMetadata"},
            ],
        })
    return opts


def update(job_id: str, **kw) -> None:
    with lock:
        jobs[job_id].update(kw)


def on_progress(job_id: str, d: dict) -> None:
    if d["status"] == "downloading":
        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
        pct = (d.get("downloaded_bytes", 0) / total * 100) if total else 0
        update(job_id, status="downloading", progress=round(pct, 1),
               speed=d.get("_speed_str", "").strip(), eta=d.get("_eta_str", "").strip())
    elif d["status"] == "finished":
        update(job_id, status="processing", progress=100)


def on_postprocess(job_id: str, d: dict) -> None:
    if d["status"] == "started":
        update(job_id, status="processing")


def worker(job_id: str, url: str, fmt: str, quality: str, max_height: str) -> None:
    try:
        with yt_dlp.YoutubeDL(build_opts(job_id, fmt, quality, max_height)) as ydl:
            info = ydl.extract_info(url, download=True)
            update(job_id, title=info.get("title", ""))
        files = [p for p in (DOWNLOAD_DIR / job_id).iterdir() if p.suffix == f".{fmt}"]
        if not files:
            raise RuntimeError("Conversion finished but no output file was found.")
        update(job_id, status="done", file=str(files[0]), filename=files[0].name, progress=100)
    except Exception as e:  # noqa: BLE001
        msg = str(e).replace("ERROR: ", "")
        update(job_id, status="error", error=msg[:500])


def janitor() -> None:
    """Delete old jobs and their files."""
    while True:
        time.sleep(300)
        cutoff = time.time() - KEEP_SECONDS
        with lock:
            old = [j for j, v in jobs.items() if v["created"] < cutoff]
            for j in old:
                jobs.pop(j, None)
        for j in old:
            shutil.rmtree(DOWNLOAD_DIR / j, ignore_errors=True)


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/api/download")
def start_download():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    fmt = data.get("format", "mp4")
    quality = str(data.get("quality", "192"))
    max_height = str(data.get("max_height", ""))
    if not url.startswith(("http://", "https://")):
        return jsonify(error="Please enter a valid URL."), 400
    if fmt not in ("mp3", "mp4"):
        return jsonify(error="Format must be mp3 or mp4."), 400
    if quality not in ("128", "192", "256", "320"):
        quality = "192"

    job_id = uuid.uuid4().hex
    with lock:
        jobs[job_id] = {"status": "queued", "progress": 0, "format": fmt, "created": time.time()}
    threading.Thread(target=worker, args=(job_id, url, fmt, quality, max_height), daemon=True).start()
    return jsonify(id=job_id)


@app.get("/api/status/<job_id>")
def status(job_id: str):
    with lock:
        job = jobs.get(job_id)
        if not job:
            abort(404)
        return jsonify({k: v for k, v in job.items() if k != "file"})


@app.get("/api/file/<job_id>")
def get_file(job_id: str):
    with lock:
        job = jobs.get(job_id)
    if not job or job.get("status") != "done":
        abort(404)
    return send_file(job["file"], as_attachment=True, download_name=job["filename"])


def main() -> None:
    import argparse
    p = argparse.ArgumentParser(description="Run the yt-grab web app.")
    p.add_argument("--host", default=os.environ.get("YTGRAB_HOST", "0.0.0.0"))
    p.add_argument("--port", type=int, default=int(os.environ.get("YTGRAB_PORT", 8080)))
    args = p.parse_args()

    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found on PATH. Run setup.sh or install ffmpeg.")

    threading.Thread(target=janitor, daemon=True).start()
    try:
        from waitress import serve
        print(f"yt-grab running on http://{args.host}:{args.port}")
        serve(app, host=args.host, port=args.port, threads=8)
    except ImportError:
        app.run(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
