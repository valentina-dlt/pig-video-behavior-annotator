# Pig Video Behavior Annotator

Local browser tool for **Mode 1: Seizure Detection**. Classification/severity scoring is for a later mode.

## Use

1. Double-click `Open Pig Annotator.command`.
2. Select **Videos up to 10th March** once. On reconnect, choose **Allow on every visit**.
3. Only March 2-9 filenames are queued; one video opens at a time.
4. Set clip start/end, choose `Yes`, `No`, or `Possible`, add pig/zone and notes.
5. Export CSV.

Videos are newest-first. Repeated timestamps are collapsed. Finishing a video removes it from the active list and loads the next unfinished file. Use **Show finished** to review completed files.
The worklist is the single place to load, finish, and review video status.

Playback speed ranges from `0.25x` to `16x` and carries across videos.
Playback zoom and drag position also carry across videos.
Audio controls are below the video. **Audio mode** returns playback to `4x` and unmutes it.

Use `x,y,width,height` for crop rectangles. The network path is already preset.

## Viewing Tracker

The fixed window is `2023-03-02 05:59:58` through `2023-03-09 05:59:58`. The tracker builds automatically. Only UI **finished** marks count.

Coverage turns green only if queued files reach the required start timestamp and have no >45 minute gaps.

## Clips

Browsers cannot directly write cropped MP4s. Use:

- **Copy clip command** for one clip.
- `Export Clips From CSV.command` for batch export from a CSV.

Batch clips go to `exported_clips/`.

## Shortcuts

- `[` start, `]` end
- `Y` yes, `N` no, `?` possible
- `C` copy clip command
- `Space` play/pause
- `Left` / `Right` scrub 5s
- `Z` undo, `B` hide/show buttons, `P` print key

## Autosave

The local Python server now automatically saves **session_data/session.json** and **session_data/seizure_details.csv** after changes. Each file has a **.bak** previous-version backup. Chrome also retains a fallback draft. The status bar confirms durable saves or reports errors. On a new Mac, choose the mounted video folder again; session data is local and is intentionally not committed to GitHub. Copy your session_data directory from the old Mac to retain your actual session. The launcher locates the project directory automatically.
