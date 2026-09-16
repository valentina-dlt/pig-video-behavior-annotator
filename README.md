# Pig Video Behavior Annotator

A small browser-based tool for reviewing local MP4 videos, logging seizure-detection decisions, documenting pig/zone crops, and exporting timestamped CSV rows that can be used to generate cropped MP4 clips.

## Use

Open `index.html` in a browser, choose or drag in an MP4, fill in any useful metadata, and use **Mode 1: Seizure Detection**. Classification/severity scoring is intentionally not part of this mode.

For each reviewed section, set clip start/end, choose whether a seizure is detected (`Yes`, `No`, or `Possible`), document the pig or pen zone, add optional detection tags/notes, and export the CSV. Crop coordinates are stored as `x,y,width,height` pixels.

On this Mac, double-click `Open Pig Annotator.command` to open the tool in Chrome.

## External Drive Videos

Chrome will not let a webpage directly browse arbitrary `/Volumes/...` paths unless you choose files yourself. The supported workflows are:

- Drag one or more MP4 files from Finder onto the drop zone.
- Use the single-video picker for a few files.
- Use the folder picker to select a whole folder from the external drive and create a review queue.
- Paste the drive folder into **Common video folder** so exported rows keep a readable `/Volumes/...` source path.

The example folder hint is:

`/Volumes/INCR-SFARI_behaviour/Projects/CDKL5_Pigs/Pigs/Pig Videos/Videos up to 10th March/All up to Jan 23/Litter 1- June- Nov 22/220711-220712/`

## Clip Export

The browser records the exact clip/crop information but cannot directly write cropped MP4 files to disk. Use either:

- **Copy clip command** in the app for a single row.
- `Export Clips From CSV.command` to batch-export `Yes` and `Possible` rows from an exported CSV.

The batch helper runs `export_detection_clips.py`, which uses `ffmpeg`. Generated clips go into `exported_clips/` by default.

## Shortcuts

- `[` Set clip start
- `]` Set clip end
- `Y` Log seizure: Yes
- `N` Log seizure: No
- `?` Log seizure: Possible
- `C` Copy clip export command

Other shortcuts:

- `Space` Play / pause
- `Left Arrow` Back 5 seconds
- `Right Arrow` Forward 5 seconds
- `Z` Undo last event
- `B` Show / hide behavior buttons
- `P` Print the shortcut key

The behavior buttons can be hidden while shortcuts continue to work. Use **Print shortcut key** in the app, or open `shortcut-key.html`.

## CSV Fields

The exported CSV includes:

- `event_index`
- `logged_at_iso`
- `video_time_seconds`
- `video_time_hms`
- `mode`
- `seizure_detected`
- `clip_start_seconds`
- `clip_end_seconds`
- `clip_duration_seconds`
- `clip_start_hms`
- `clip_end_hms`
- `asleep_awake`
- `pig_zone_label`
- `crop_rect_xywh`
- `detection_tags`
- `detection_notes`
- `output_clip_file`
- `ffmpeg_command`
- `source_path`
- `common_video_folder`
- `video_file`
- `video_size_bytes`
- `video_duration_seconds`
- `reviewer`
- `animal_id`
- `pig_id`
- `age_at_event`
- `event_date`
- `session_label`

Browsers do not usually expose full local filepaths for privacy, so paste the original path or folder metadata into the source field when you need it preserved in the CSV.

## Session Recovery

The app autosaves annotations, metadata, and unfinished note fields in the browser after edits and event clicks. It also restores the latest draft automatically when the page opens.

Use **Save Now** if you want to force an immediate browser draft save. Use **Restore Draft** if you cleared fields by mistake or want to reload the browser draft manually.

Autosave is for recovery on the same computer/browser. Use **Export CSV** regularly for the durable copy you can archive, share, or analyze later. After restoring an autosaved draft, re-select the video file to continue playback because browsers do not allow webpages to reopen local videos by path automatically.
