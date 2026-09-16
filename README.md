# Pig Video Behavior Annotator

A small browser-based tool for reviewing local MP4 videos and exporting timestamped behavior annotations as CSV.

## Use

Open `index.html` in a browser, choose or drag in an MP4, fill in any useful metadata, and click behavior buttons while watching. Number keys log the first nine visible behaviors at the current video timestamp. Press `space` to play or pause, and `z` to undo the last event.

The structured fields support both broad behavior scanning and seizure-style logs, including pig ID, age at event, date, severity, asleep/awake state, activity duration, recovery duration, description, video file reference, and notes.

## CSV Fields

The exported CSV includes:

- `event_index`
- `logged_at_iso`
- `video_time_seconds`
- `video_time_hms`
- `behavior`
- `severity`
- `description`
- `asleep_awake`
- `activity_duration_seconds`
- `recovery_duration_seconds`
- `note`
- `source_path`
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

Use **Save Session** to store the current annotations in the browser. Use **Load Session** to recover them later, then re-select the video file to continue playback.
