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
PLAYLISTS = DOWNLOADS / "playlists"
VOCALS = ROOT / "vocals"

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
        "outtmpl": str(output / "%(id)s" / f"{timestamp.strftime("%d_%m_%Y_%H_%M_%S")}.%(title)s.%(ext)s"),
        "noplaylist": not playlist,
        "sleep_interval_requests": 1,
        "sleep_interval": 2,
        "max_sleep_interval": 4,
        "download_archive": str(output / "downloaded.txt"),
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

def process_music(info: Any) -> None:
    Path(DOWNLOADS / info["id"] / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

def process_playlist(info: Any) -> None:
    Path(PLAYLISTS / f"{info["id"]}.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

def main() -> None:
    args = parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    now = datetime.now()
    options = get_ydl_options(output=args.output, timestamp=now, playlist=args.playlist, cookies=args.cookies, browser=args.browser)

    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(args.url, download=True)

    if not args.playlist:
        process_music(info)
    else:
        process_playlist(info)

    #TODO: implement search in .wav's with id
    files = list(args.output.glob("*.wav"))

    #TODO: modify function for delete old musics only
    for file in files:
        splits = file.name.split(".")
        id = splits[1]

        audios = list(args.output.glob(f"*.{id}.*"))
        audios.sort(key=lambda audio: datetime.strptime(audio.name.split(".")[0], "%d_%m_%Y_%H_%M_%S"), reverse=True)

        # audio: Path = audios[0]

        # demucs.separate.main([
        #     "-d", "cpu",
        #     "-n", "htdemucs",
        #     "--two-stems", "vocals",
        #     "--out", str(VOCALS),
        #     str(audio)
        # ])

        # vocals_path = (VOCALS / "htdemucs" / audio.stem / "vocals.wav")

        # start = perf_counter()

        # result = model.transcribe(
        #     str(vocals_path),
        #     task="transcribe",
        #     language="ja",
        #     fp16=False,
        #     verbose=True
        # )

        # elapsed = perf_counter() - start

        # print("\n---- TRANSCRIPTION ----")
        # print(result["text"])
        # print("\n---- TRANSCRIPTION ----")
        # print(f"time: {elapsed}")

        # output_path = Path(ROOT / "lyrics.json")
        # output_path.write_text(json.dumps(result), encoding="utf-8")
    