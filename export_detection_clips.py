#!/usr/bin/env python3
import argparse
import csv
import shlex
import subprocess
from pathlib import Path


def shell_quote(value):
    return shlex.quote(str(value))


def build_command(row, output_dir):
    source = row.get("source_path", "").strip()
    start = row.get("clip_start_seconds", "").strip()
    duration = row.get("clip_duration_seconds", "").strip()
    crop = row.get("crop_rect_xywh", "").strip()
    output_name = row.get("output_clip_file", "").strip() or f"clip_{row.get('event_index', 'row')}.mp4"

    if not source or not start or not duration:
        raise ValueError("missing source_path, clip_start_seconds, or clip_duration_seconds")

    output_path = output_dir / Path(output_name).name
    command = [
        "ffmpeg",
        "-y",
        "-ss",
        start,
        "-i",
        source,
        "-t",
        duration,
    ]
    if crop:
        command.extend(["-vf", f"crop={crop}"])
    command.extend(["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-c:a", "copy", str(output_path)])
    return command


def main():
    parser = argparse.ArgumentParser(description="Export seizure-detection clips from an annotation CSV.")
    parser.add_argument("csv_file", help="CSV exported from the Pig Video Behavior Annotator")
    parser.add_argument("--output-dir", default="exported_clips", help="Folder for cropped MP4 clips")
    parser.add_argument("--include-no", action="store_true", help="Also export rows marked seizure_detected=No")
    parser.add_argument("--dry-run", action="store_true", help="Print commands without running ffmpeg")
    args = parser.parse_args()

    csv_path = Path(args.csv_file).expanduser()
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)

    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))

    exported = 0
    for row in rows:
        detected = (row.get("seizure_detected") or "").strip().lower()
        if detected == "no" and not args.include_no:
            continue
        if detected not in {"yes", "possible"} and not args.include_no:
            continue

        try:
            command = build_command(row, output_dir)
        except ValueError as exc:
            print(f"Skipping row {row.get('event_index', '?')}: {exc}")
            continue

        print(" ".join(shell_quote(part) for part in command))
        if not args.dry_run:
            subprocess.run(command, check=True)
        exported += 1

    print(f"Prepared {exported} clip(s) in {output_dir}")


if __name__ == "__main__":
    main()
