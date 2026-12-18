# utasync

A tool for downloading Japanese music from YouTube, separating vocals using Demucs, and transcribing lyrics with Whisper.

## Features

- Download music from YouTube (single tracks or playlists)
- Separate vocals and instrumentals using Demucs
- Transcribe Japanese lyrics using OpenAI Whisper
- CLI options for model selection, device, and debug mode

## Requirements

- Python 3.14+
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [Demucs](https://github.com/facebookresearch/demucs)
- [OpenAI Whisper](https://github.com/openai/whisper)
- ffmpeg

Install dependencies:

```sh
pip install -r requirements.txt
```

## Usage

```sh
python -m utasync \
  --url "https://www.youtube.com/watch?v=..." \
  --output ./downloads \
  --model large \
  --device cuda \
  --demucs \
  --debug
```

### CLI Arguments

- `--url`: YouTube URL for Japanese music (required)
- `--output`: Output directory (default: `./downloads`)
- `--model`: Whisper model to use (`tiny`, `base`, `small`, `medium`, `large`, etc.)
- `--device`: Device for inference (`cuda` or `cpu`)
- `--demucs`: Use Demucs to separate vocals
- `--debug`: Enable debug mode (extra outputs)
- `--playlist`: (Not yet implemented) Intended to download entire playlist, but currently only processes a single track.
- `--cookies`: Use browser cookies for authentication

## Example

Download and transcribe a single track:

```sh
python -m utasync --url "https://www.youtube.com/watch?v=..." --demucs --model medium --device cpu
```

## Project Structure

```
src/utasync/         # Main source code
requirements.txt     # Python dependencies
```

## License

MIT
