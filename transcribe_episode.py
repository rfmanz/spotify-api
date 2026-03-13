"""Download and transcribe a podcast episode from RSS feed using faster-whisper."""

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
from faster_whisper import WhisperModel

RSS_FEED_URL = "https://feeds.captivate.fm/top-traders-unplugged/"
EPISODE_MATCH = "ALO33"
MP3_PATH = Path("episode.mp3")


def find_episode_url(rss_url: str, match: str) -> tuple[str, str]:
    """Fetch RSS feed and return (title, mp3_url) for the matching episode."""
    print(f"Fetching RSS feed: {rss_url}")
    resp = requests.get(rss_url, timeout=30)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    for item in root.iter("item"):
        title_el = item.find("title")
        if title_el is None or title_el.text is None:
            continue
        title = title_el.text
        if match.lower() in title.lower():
            enclosure = item.find("enclosure")
            if enclosure is not None:
                url = enclosure.get("url", "")
                if url:
                    print(f"Found episode: {title}")
                    return title, url
    sys.exit(f"Episode matching '{match}' not found in feed.")


def download_mp3(url: str, dest: Path) -> None:
    """Stream-download MP3 to disk."""
    if dest.exists():
        print(f"MP3 already exists at {dest}, skipping download.")
        return
    print(f"Downloading MP3 to {dest}...")
    resp = requests.get(url, stream=True, timeout=30)
    resp.raise_for_status()
    total = int(resp.headers.get("content-length", 0))
    downloaded = 0
    with open(dest, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1024 * 1024):
            f.write(chunk)
            downloaded += len(chunk)
            if total:
                pct = downloaded / total * 100
                print(f"\r  {downloaded / 1e6:.1f} / {total / 1e6:.1f} MB ({pct:.0f}%)", end="", flush=True)
    print()


def transcribe(audio_path: Path) -> list[tuple[float, float, str]]:
    """Transcribe audio file and return list of (start, end, text) segments."""
    print("Loading Whisper large-v3 model (CUDA float16)...")
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")

    print("Transcribing (this may take a few minutes)...")
    segments, info = model.transcribe(
        str(audio_path),
        beam_size=5,
        vad_filter=True,
        word_timestamps=True,
        language="en",
    )
    print(f"Detected language: {info.language} (probability {info.language_probability:.2f})")

    results = []
    for seg in segments:
        results.append((seg.start, seg.end, seg.text.strip()))
        # Print progress as segments come in
        start_ts = format_timestamp(seg.start)
        print(f"  [{start_ts}] {seg.text.strip()[:80]}")
    return results


def format_timestamp(seconds: float) -> str:
    """Convert seconds to HH:MM:SS format."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def save_transcripts(segments: list[tuple[float, float, str]], prefix: str) -> None:
    """Save timestamped and plain text transcripts."""
    timestamped_path = Path(f"transcript_{prefix}.txt")
    plain_path = Path(f"transcript_{prefix}_plain.txt")

    with open(timestamped_path, "w") as f:
        for start, end, text in segments:
            f.write(f"[{format_timestamp(start)} --> {format_timestamp(end)}] {text}\n")
    print(f"Saved timestamped transcript: {timestamped_path}")

    with open(plain_path, "w") as f:
        for _, _, text in segments:
            f.write(text + " ")
    print(f"Saved plain transcript: {plain_path}")


def main():
    title, mp3_url = find_episode_url(RSS_FEED_URL, EPISODE_MATCH)
    download_mp3(mp3_url, MP3_PATH)
    segments = transcribe(MP3_PATH)
    # Extract episode code from title for filename
    match = re.search(r"(ALO\d+)", title)
    prefix = match.group(1) if match else "episode"
    save_transcripts(segments, prefix)
    print("Done!")


if __name__ == "__main__":
    main()
