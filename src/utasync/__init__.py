import os
from typing import Any
from datetime import datetime
from pathlib import Path
from argparse import ArgumentParser, Namespace
from tempfile import TemporaryDirectory
from time import perf_counter
import demucs.separate
import json

from yt_dlp import YoutubeDL
from whisper import Whisper, available_models, load_model

ROOT = Path(__file__).resolve().parent.parent.parent
DOWNLOADS = ROOT / "downloads"
VOCALS = ROOT / "vocals"
TRANSCRIBES = ROOT / "transcribes"

def parse_args() -> Namespace:
    parser: ArgumentParser = ArgumentParser()

    parser.add_argument("--url", required=True, help="youtube url for japanese music")
    parser.add_argument("--output", type=Path, default=Path(DOWNLOADS), help="output directory")
    parser.add_argument(
        "--browser",
        choices=("brave", "chrome", "chromium", "edge", "firefox", "opera", "safari", "vivaldi", "whale"),
        default="brave",
        help="browser to read cookies from (used only with --cookies)",
    )

    parser.add_argument("--cookies", action="store_true", help="use cookies from a browser")
    parser.add_argument("--playlist", action="store_true", help="download the entire playlist")
    parser.add_argument("--whisper", action="store_true", help="use whisper to transcribe lyrics")
    
    #TODO: implement --persist arg
    # parser.add_argument("--persist", action="store_true", help="persist downloaded audio to disk")

    return parser.parse_args()

def get_ydl_options(output: Path, timestamp: datetime, browser: str, cookies: bool, playlist: bool) -> Any:
    options = {
        "format": "bestaudio/best",
        "outtmpl": {
            "default": str(output / "musics" / "%(id)s" / f"{timestamp.strftime("%d_%m_%Y_%H_%M_%S")}.%(title)s.%(ext)s"),
            "pl_infojson": str(output / "playlists" / "%(id)s" / f"{timestamp.strftime("%d_%m_%Y_%H_%M_%S")}.%(ext)s")
        },
        "noplaylist": not playlist,
        "sleep_interval_requests": 1,
        "sleep_interval": 2,
        "max_sleep_interval": 4,
        "download_archive": str(output / "downloaded.txt"),
        "writeinfojson": True,
        "lazy_playlist": True,
        "js_runtimes": {
            "node": {},
        },
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ],
    }

    if cookies:
        options["cookiesfrombrowser"] = (browser,)

    return options

def get_model() -> Whisper:
    return load_model("small", device="cpu")

def separate_vocals(path: Path, id: str):
    demucs.separate.main([
        "-d", "cpu",
        "-n", "htdemucs",
        "--two-stems", "vocals",
        "--out", str(VOCALS / id),
        str(path)
    ])

    return VOCALS / id / "htdemucs" / path.stem / "vocals.wav"

def transcribe_music(path: Path, model: Whisper, id: str):
    result = model.transcribe(
        str(path),
        task="transcribe",
        language="ja",
        fp16=False,
        verbose=True
    )

    lyrics_path = Path(TRANSCRIBES / id)
    lyrics_path.mkdir(parents=True, exist_ok=True)

    lyrics = lyrics_path / "lyrics.json"
    lyrics.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    return lyrics

def process_music(output_path: Path, info: Any, model: Whisper) -> None:
    music_path: Path = output_path / "musics" / info["id"]
    music = next(music_path.glob("*.wav"))
    if not music:
        raise FileNotFoundError(f"No downloaded WAV file found for video {info['id']} in {music_path}")

    id = info["id"]

    vocal_path = separate_vocals(music, id)
    transcribe_music(vocal_path, model, id)

def process_playlist(info: Any) -> None:
    pass

def main() -> None:
    VOCALS.mkdir(parents=True, exist_ok=True)
    TRANSCRIBES.mkdir(parents=True, exist_ok=True)

    args = parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    now = datetime.now()
    options = get_ydl_options(output=args.output, timestamp=now, playlist=args.playlist, cookies=args.cookies, browser=args.browser)

    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(args.url, download=True)
        if info is None:
            ydl.archive.clear()
            info = ydl.extract_info(args.url, download=False)
        if info is None:
            raise RuntimeError("yt-dlp did not return video information")

    model = get_model()
    if not args.playlist:
        process_music(args.output, info, model)
    else:
        process_playlist(info)
