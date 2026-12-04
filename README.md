# Pig Video Behavior Annotator

Local browser tool for **Mode 1: Seizure Detection**. Classification/severity scoring is for a later mode.

## Use

1. Double-click `Open Pig Annotator.command`.
2. Select **Videos up to 10th March** once. On reconnect, choose **Allow on every visit**.
3. Only March 2-9 filenames are queued; one video opens at a time.
4. Log `Yes`, `Possible`, a timestamped note, or restless sleep; add pig/zone and notes as needed.
5. Export CSV.

Videos are newest-first. Repeated timestamps are collapsed. Finishing a video removes it from the active list and loads the next unfinished file. Use **Show finished** to review completed files.
The worklist is the single place to load, finish, and review video status.

Playback speed ranges from `0.25x` to `16x` and carries across videos.
Playback zoom and drag position also carry across videos.
Audio controls are below the video. **Audio mode** returns playback to `4x` and unmutes it.

Cropping and clipping are done manually from the seizure log. New annotations use the current video timestamp; historical clip fields remain compatible with saved sessions.

## Viewing Tracker

The fixed window is `2023-03-02 05:59:58` through `2023-03-09 05:59:58`. The tracker builds automatically. Only UI **finished** marks count.

Coverage turns green only if queued files reach the required start timestamp and have no >45 minute gaps.

## Shortcuts

- `Y` yes, `?` possible
- `T` timestamped note; `R` restless sleep (Asleep + restless sleep tag)
- Notes and restless sleep leave the seizure cell blank, use the current video timestamp, and retain per-event video metadata. Existing No annotations remain readable; `N` no longer logs an event.
- `Space` play/pause
- `Left` / `Right` scrub 5s
- `Z` undo, `B` hide/show buttons, `P` print key

## Autosave

The local Python server now automatically saves **session_data/session.json** and **session_data/seizure_details.csv** after changes. Each file has a **.bak** previous-version backup. Chrome also retains a fallback draft. The status bar confirms durable saves or reports errors. On a new Mac, choose the mounted video folder again; session data is local and is intentionally not committed to GitHub. Copy your session_data directory from the old Mac to retain your actual session. The launcher locates the project directory automatically.

## Moving sessions between devices

Use **Export session.json** on the source Mac, transfer that file, and use **Import session.json** on the destination Mac. The imported file replaces the active session after confirmation, then the local server persists it to `session_data/session.json` and regenerates `session_data/seizure_details.csv`. Select the mounted video folder again for playback. Exporting the CSV alone does not restore full tracker state.

## Updating without downloading ZIP files

Install a Git clone once (instead of a GitHub ZIP download):

```sh
cd "$HOME/Documents"
git clone https://github.com/valentina-dlt/pig-video-behavior-annotator.git Pig-Video-Annotator
chmod +x "$HOME/Documents/Pig-Video-Annotator/Open Pig Annotator.command"
```

Double-click the `.command` launcher for subsequent uses. A Git-clone installation checks for updates with `git pull --ff-only` before opening; a downloaded ZIP has no Git metadata and cannot update this way. Do not delete the old `session_data` directory or Chrome draft until your session has been migrated. Restart an already-running Python server to apply server-code updates. GitHub hosting itself cannot access the local SMB-mounted video files or write local session files.

## Multi-pig workspaces

The toolbar provides **Active pig**, **+ New pig**, **End of review week**, and **View pig files**. Each pig has a separate browser draft, remembered Chrome video-directory permission, finished-video tracker, and disk workspace. Choose the end of that pig's review week (local date/time): the app uses the preceding 7 days to filter video timestamps. Choose or reconnect the pig's video folder once, and Chrome remembers its directory handle for that pig. Video discovery traverses nested subfolders to depth 7.

Files are written to `session_data/pig_<NUMBER>/session.json` and `session_data/pig_<NUMBER>/pig_<NUMBER>_seizure_details.csv`, with previous-version `.bak` files. **View pig files** offers direct download links. Switching pigs first attempts to save the current pig and refuses the switch if disk saving fails. Old files in `session_data/session.json` and `session_data/seizure_details.csv` are not modified; legacy JSON is a fallback for Pig 17 if no pig-specific copy exists. Import other historical sessions while the correct pig is selected, keeping originals as backups. For new pigs, verify the review-week endpoint before scoring.

This feature is not a cloud session sync: copying the separate pig folders between machines or importing each pig's JSON is still required. Stop/restart an existing Python server after pulling updates to `server.py`. Do not open the app simultaneously in multiple tabs for independent edits to the same pig.

## One-click GitHub updates

The **Update from GitHub** toolbar button saves the active pig first, checks the authenticated Git clone for new commits, fast-forward updates tracked code, restarts the local Python server when code changed, and reloads the page. Updates never modify the ignored `session_data/` pig folders. Failures show a visible message. The update requires working Git credentials in macOS Keychain, a Git clone rather than a ZIP, and clean tracked files. Only localhost is allowed to trigger the update.

**One-time bootstrap:** Because old copies of `server.py` lack `/api/update`, run `git pull --ff-only` and restart the local server once after installing this feature. Thereafter the GUI button handles normal updates.

## Laptop viewing layout

Session controls start minimized. Use **Show session controls** in the compact top bar to access updates, pig selection, saving and imports; **Hide session controls** returns the space to the video. This preference is remembered on this browser. Autosave status stays visible and saving continues while controls are hidden. On laptop-width screens, the video fits the available screen height and the annotation sidebar stays in the normal page layout with compact controls and no separate scrollbar.

The **Video setup & worklist** toggle shares the compact top bar with session controls. The events preview wraps long notes within the sidebar width. Session points have been removed.


## Seizure Processing — stage 1

Open **Seizure Processing** from the original annotator header. This separate page reads saved sessions for all pigs and groups Yes/Possible markers with a 60-minute consecutive-marker gap, across recording boundaries. Original recordings and session files remain unchanged. Review progress is saved locally to `session_data/processing/review.json`, with revision checks and a previous-version backup. Load recordings, set onset/offset, draw and preview a crop, confirm/reject/defer, or merge/split untouched groups. New markers can be refreshed without replacing existing review work. Unresolved source timestamps and ambiguous recordings are surfaced instead of guessed. Review and Export are reserved for subsequent verified stages.

Planned final outputs: `CDKL5_Pig_Seizure_Log.xlsx` and matching CSV (Pig, Seizure ID, Date, Onset, Offset, Duration (s), Filepath), plus `Seizure Clips/Pig 17/Pig17_S001_2023-03-02.mp4` (date of onset, no time in filename). MP4/H.264 at real time with native crop proportions and frame rate, original audio, 30 seconds padding each side, top-left pig/seizure ID and top-right updating recording timestamp only. No bottom labels. Only confirmed episodes appear in the final review table.


## Seizure Processing — stage 2

The Review tab displays only confirmed episodes, chronological per pig, with date-inclusive clip paths. Edit pig IDs and recording timestamps (within the same verified recording); use Open to correct cross-recording bounds or crop in Consolidate. Preview the crop at onset and offset and mark it verified. Review reports unresolved groups and missing marker accounting without showing rejected or merged rows. Add omitted episodes via source recording lookup and validate them in Consolidate. Export remains disabled until the next implementation stage.


## Seizure Processing — stage 3

Consolidate: Zoom +/− (1×–8×), Reset zoom and drag to pan; crop coordinates remain normalized to the source frame. Export verifies that every original Yes/Possible marker is accounted for, all groups are resolved, and all confirmed crops are verified. It runs locally in the background and writes each run to `session_data/exports/<run>/CDKL5 Pig Seizure Review/`, never overwriting an earlier run. Excel/CSV use the agreed columns and relative clickable clip paths. FFmpeg/FFprobe must be installed for MP4 production (Homebrew paths supported). The exporter reads original recordings without modifying them; small camera gaps are logged and the timestamp jumps over missing footage, larger gaps or ambiguous sources stop export. Source-native frame rate and crop dimensions are preserved (even-pixel rounding for H.264). Test with `python test_export.py` (test-only dependency openpyxl).
