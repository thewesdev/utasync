import os
from typing import Any
from datetime import datetime
from pathlib import Path
from argparse import ArgumentParser, Namespace
from tempfile import TemporaryDirectory
from time import perf_counter
import json

from yt_dlp import YoutubeDL
from demucs.api import Separator
from demucs.audio import save_audio
from whisper import Whisper, available_models, load_model

ROOT = Path(__file__).resolve().parent.parent.parent
DEBUG = ROOT / "debug"
DOWNLOADS = ROOT / "downloads"
VOCALS = ROOT / "vocals"
TRANSCRIBES = ROOT / "transcribes"

def parse_args() -> Namespace:
    parser: ArgumentParser = ArgumentParser()

    parser.add_argument("--url", type=str, required=True, help="youtube url for japanese music")
    parser.add_argument("--output", type=Path, default=Path(DOWNLOADS), help="output directory")
    parser.add_argument("--device", type=str, choices=("cuda", "cpu"), default="cuda", help="device used for model inference")
    parser.add_argument(
        "--browser",
        type=str,
        choices=("brave", "chrome", "chromium", "edge", "firefox", "opera", "safari", "vivaldi", "whale"),
        default="brave",
        help="browser to read cookies from (used only with --cookies)",
    )
    parser.add_argument(
        "--model",
        type=str,
        choices=(
            "tiny.en", "tiny",
            "base.en", "base",
            "small.en", "small",
            "medium.en", "medium",
            "large-v1", "large-v2",
            "large-v3", "large",
            "large-v3-turbo", "turbo"
        ),
        default="large",
        help="set model of whisper"
    )

    parser.add_argument("--cookies", action="store_true", default=False, help="use cookies from a browser")
    parser.add_argument("--playlist", action="store_true", default=False, help="download the entire playlist")
    parser.add_argument("--demucs", action="store_true", default=False, help="use demucs to separe vocals of music")
    # parser.add_argument("--whisper", action="store_true", default=False, help="use whisper to transcribe lyrics")
    # parser.add_argument("--romaji-asr", action="store_true", default=True, help="use romajiasr to transcribe lyrics")
    parser.add_argument("--debug", action="store_true", default=False, help="run diagnostic routines and save their results for inspection")

    #TODO: implement --persist arg
    # parser.add_argument("--persist", action="store_true", help="persist downloaded audio to disk")

    return parser.parse_args()

def get_ydl_options(output: Path, timestamp: datetime, browser: str, cookies: bool, playlist: bool, debug: bool) -> Any:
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
        "quiet": not debug,
        "no_warnings": not debug,
        "noprogress": not debug,
        "verbose": debug,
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

def get_model(model: str, device: str) -> Whisper:
    return load_model(model, device)

def separate_vocals(path: Path, id: str, debug: bool):
    separator = Separator(model="htdemucs", device="cpu", progress=debug)
    _, stems = separator.separate_audio_file(path)

    if debug:
        output = DEBUG / id / "htdemucs" / path.stem
    else:
        output = VOCALS / id / "htdemucs" / path.stem
    output.mkdir(parents=True, exist_ok=True)

    no_vocals = stems["drums"] + stems["bass"] + stems["other"]

    save_audio(stems["vocals"], output / "vocals.wav", separator.samplerate)
    save_audio(no_vocals, output / "no_vocals.wav", separator.samplerate)

    return output / "vocals.wav"

def transcribe_music(path: Path, model: Whisper, output_file: Path, debug: bool):
    result = model.transcribe(
        str(path),
        task="transcribe",
        language="ja",
        fp16=False,
        verbose=True if debug else None
    )

    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    return output_file

def process_music(output_path: Path, id: str, model: Whisper, debug: bool, demucs: bool) -> None:
    music_path: Path = output_path / "musics" / id
    music_files = list(music_path.glob("*.wav"))

    if len(music_files) > 1:
        raise RuntimeError(f"Expected one WAV for music {id}, found {len(music_files)} in {music_path}")
    if not music_files:
        raise FileNotFoundError(f"No downloaded WAV file found in {music_path}")

    music = music_files[0]

    vocal_path = Path()
    if demucs:
        vocal_path = separate_vocals(music, id, debug)

    if debug:
        debug_dir = DEBUG / id
        debug_dir.mkdir(parents=True, exist_ok=True)

        if demucs:
            transcribe_music(vocal_path, model, debug_dir / "vocals.json", debug)
        transcribe_music(music, model, debug_dir / "original.json", debug)
    else:
        if demucs:
            transcribe_music(vocal_path, model, TRANSCRIBES / id / "lyrics.json" , debug)
        else:
            transcribe_music(music, model, TRANSCRIBES / id / "lyrics.json", debug)

# def process_playlist(info: Any) -> None:
#     pass

def main() -> None:
    TRANSCRIBES.mkdir(parents=True, exist_ok=True)

    args = parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    if args.demucs:
        VOCALS.mkdir(parents=True, exist_ok=True)
    if args.debug:
        DEBUG.mkdir(parents=True, exist_ok=True)

    now = datetime.now()
    options = get_ydl_options(
        output=args.output,
        timestamp=now,
        playlist=args.playlist,
        cookies=args.cookies,
        browser=args.browser,
        debug=args.debug
    )

    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(args.url, download=True)
        if info is None:
            ydl.archive.clear()
            info = ydl.extract_info(args.url, download=False)
        if info is None:
            raise RuntimeError("yt-dlp did not return video information")

    model = get_model(args.model, args.device)
    if not args.playlist:
        process_music(args.output, info["id"], model, args.debug, args.demucs)
    # else:
    #     process_playlist(info)
