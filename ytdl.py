#!/usr/bin/env python3
"""ytdl - download YouTube videos as MP3 (audio) or MP4 (video).

Requires: yt-dlp (pip install yt-dlp) and ffmpeg on PATH.

Examples:
  python ytdl.py URL                      # MP4, best quality
  python ytdl.py URL --mp3                # MP3, 192 kbps
  python ytdl.py URL --both               # MP4 and MP3
  python ytdl.py URL1 URL2 --mp3 -q 320   # several URLs, 320 kbps
  python ytdl.py URL --max-height 720     # cap video at 720p
  python ytdl.py PLAYLIST_URL --mp3       # whole playlist
"""
import argparse
import shutil
import sys

try:
    import yt_dlp
except ImportError:
    sys.exit("yt-dlp is not installed. Run: pip install yt-dlp")


def base_opts(outdir: str) -> dict:
    return {
        "outtmpl": f"{outdir}/%(title)s [%(id)s].%(ext)s",
        "restrictfilenames": False,
        "windowsfilenames": True,
        "ignoreerrors": True,  # keep going on playlist errors
        "noprogress": False,
    }


def mp3_opts(outdir: str, kbps: str) -> dict:
    opts = base_opts(outdir)
    opts.update({
        "format": "bestaudio/best",
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": kbps},
            {"key": "FFmpegMetadata"},
            {"key": "EmbedThumbnail"},
        ],
        "writethumbnail": True,
    })
    return opts


def mp4_opts(outdir: str, max_height: int | None) -> dict:
    h = f"[height<={max_height}]" if max_height else ""
    opts = base_opts(outdir)
    opts.update({
        # Prefer H.264/AAC so the MP4 plays everywhere; fall back to anything.
        "format": (
            f"bv*{h}[vcodec^=avc1]+ba[acodec^=mp4a]/"
            f"bv*{h}+ba/b{h}/b"
        ),
        "merge_output_format": "mp4",
        "postprocessors": [
            {"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"},
            {"key": "FFmpegMetadata"},
        ],
    })
    return opts


def run(urls: list[str], opts: dict) -> int:
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.download(urls)


def main() -> None:
    p = argparse.ArgumentParser(description="Download YouTube videos as MP3 or MP4.")
    p.add_argument("urls", nargs="+", help="video or playlist URL(s)")
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument("--mp3", action="store_true", help="audio only (MP3)")
    fmt.add_argument("--mp4", action="store_true", help="video (MP4) [default]")
    fmt.add_argument("--both", action="store_true", help="save MP4 and MP3")
    p.add_argument("-o", "--outdir", default="downloads", help="output folder (default: downloads)")
    p.add_argument("-q", "--quality", default="192", choices=["128", "192", "256", "320"],
                   help="MP3 bitrate in kbps (default: 192)")
    p.add_argument("--max-height", type=int, help="max video height, e.g. 1080 or 720")
    args = p.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH. Install it (e.g. apt install ffmpeg / brew install ffmpeg).")

    rc = 0
    if args.mp3 or args.both:
        print("==> MP3")
        rc |= run(args.urls, mp3_opts(args.outdir, args.quality))
    if not args.mp3:
        print("==> MP4")
        rc |= run(args.urls, mp4_opts(args.outdir, args.max_height))

    print(f"\nDone. Files are in ./{args.outdir}/" if rc == 0 else "\nFinished with some errors.")
    sys.exit(rc)


if __name__ == "__main__":
    main()
