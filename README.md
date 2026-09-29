# Pig Video Behavior Annotator

Local browser tool for **Mode 1: Seizure Detection**. Classification/severity scoring is for a later mode.

## Use

1. Open `index.html`, or double-click `Open Pig Annotator.command`.
2. Click **Open network folder**, then **Choose folder** and select the preset `Jan 23 onwards` folder.
3. Set clip start/end, choose `Yes`, `No`, or `Possible`, add pig/zone and notes.
4. Export CSV.

Use `x,y,width,height` for crop rectangles. The network path is already preset.

## Viewing Tracker

Queue the preset parent folder, then **Build tracker from queued files**. The fixed window is `2023-03-02 05:59:58` through `2023-03-09 05:59:58`. Only UI **finished** marks count.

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
