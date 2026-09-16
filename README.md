# Pig Video Behavior Annotator

A small browser-based tool for reviewing local MP4 videos and exporting timestamped behavior annotations as CSV.

## Use

Open `index.html` in a browser, choose or drag in an MP4, fill in any useful metadata, and click behavior buttons while watching. Number keys log the first nine visible behaviors at the current video timestamp. Press `space` to play or pause, and `z` to undo the last event.

The structured fields support both broad behavior scanning and seizure-style logs, including pig ID, age at event, date, severity, asleep/awake state, activity duration, recovery duration, description, video file reference, and notes.

On this Mac, double-click `Open Pig Annotator.command` to open the tool in Chrome.

## External Drive Videos

Chrome will not let a webpage directly browse arbitrary `/Volumes/...` paths unless you choose files yourself. The supported workflows are:

- Drag one or more MP4 files from Finder onto the drop zone.
- Use the single-video picker for a few files.
- Use the folder picker to select a whole folder from the external drive and create a review queue.
- Paste the drive folder into **Common video folder** so exported rows keep a readable `/Volumes/...` source path.

The example folder hint is:

`/Volumes/INCR-SFARI_behaviour/Projects/CDKL5_Pigs/Pigs/Pig Videos/Videos up to 10th March/All up to Jan 23/Litter 1- June- Nov 22/220711-220712/`

## Shortcuts

The first nine shortcuts match the example seizure log options:

- `1` Seizure observed
- `2` Possible seizure
- `3` Head / mouth movement
- `4` Twitching / spasm
- `5` Walking backwards
- `6` Circling
- `7` Fall / collapse
- `8` Convulsion
- `9` Recovery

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

The app autosaves annotations, metadata, and unfinished note fields in the browser after edits and event clicks. It also restores the latest draft automatically when the page opens.

Use **Save Now** if you want to force an immediate browser draft save. Use **Restore Draft** if you cleared fields by mistake or want to reload the browser draft manually.

Autosave is for recovery on the same computer/browser. Use **Export CSV** regularly for the durable copy you can archive, share, or analyze later. After restoring an autosaved draft, re-select the video file to continue playback because browsers do not allow webpages to reopen local videos by path automatically.
