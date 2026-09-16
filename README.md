# Pig Video Behavior Annotator

Local browser tool for **Mode 1: Seizure Detection**. Classification/severity scoring is for a later mode.

## Use

1. Open `index.html`, or double-click `Open Pig Annotator.command`.
2. Drag MP4s in, choose files, or choose a folder from the external drive.
3. Set clip start/end, choose `Yes`, `No`, or `Possible`, add pig/zone and notes.
4. Export CSV.

Use `x,y,width,height` for crop rectangles. Paste the external-drive folder into **Common video folder** when you want `/Volumes/...` paths preserved.

## Viewing Tracker

Queue a folder, then **Build tracker from queued files**. It tracks the selected start file back 1 week. Filename text like `watched` is ignored; only UI **finished** marks count.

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

Drafts autosave in this browser and restore on reopen. Export CSV for the durable record. After restore, re-select the video file.
