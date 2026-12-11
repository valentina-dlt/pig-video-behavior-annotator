# PiG Annotator

Local, read-only-source pig video annotation and seizure processing. One application for macOS and Windows.

## Install

[Download the installer bundle](https://github.com/valentina-dlt/pig-video-behavior-annotator/archive/refs/heads/main.zip) (GitHub access required). Extract the ZIP, then open the installer for your computer:

| macOS | Windows |
|---|---|
| Install Pig Annotator.command | Install Pig Annotator.bat |

Choose where to install the software (Documents is suggested). The installer checks Python and Git, downloads an updateable Git clone and opens the workspace wizard. Windows can offer dependency installation through WinGet when available; managed university computers may require IT approval. On Mac, if Gatekeeper blocks the launcher, follow your organization's approved software policy; on a trusted downloaded copy, executable permission may need to be set once with `chmod +x "Install Pig Annotator.command"`. Chrome is recommended. FFmpeg and FFprobe are optional for annotation but required for crop previews and video exports. On Windows, use an approved FFmpeg build with libx264 and drawtext; on Mac, FFmpeg on PATH or standalone binaries in ~/.local/bin are supported.

After installation, use **Open Pig Annotator.command** (Mac) or the **PiG Annotator** desktop shortcut / **Open Pig Annotator.bat** (Windows). Do not use the extracted installer ZIP as your research workspace. The toolbar **Update** button saves progress and updates the Git clone; GitHub credentials may be required. Do not edit tracked code in the installed copy.

## Desktop shortcut and reconnecting videos

Installers create a desktop shortcut. Existing users can choose **Settings → Workspace → Create desktop shortcut**. If permission is denied, on Mac make a Finder alias of Open Pig Annotator.command and move the alias to Desktop; on Windows right-click Open Pig Annotator.bat → Show more options → Send to → Desktop (create shortcut).

The Source indicator checks read-only video access at startup, after returning from at least five minutes away, after network reconnection, after video errors, or when requested. No periodic connection probes run during normal playback. If disconnected, manually reconnect your datastore using Finder (Mac) or File Explorer (Windows), then click Check connection. The application never writes to the video source. A successful sample read is not a guarantee that every video is reachable.

## First project

1. Create a workspace in a dedicated local folder, enter a reviewer ID and choose the original video directory (mounted network or local folder).
2. Settings → Manage animals: select or add an animal, set the review-week end and Browse to its current video source. Change the folder whenever the animal moves; existing events and finished marks remain saved. Each new annotation records its original source. Consolidation, crop previews and exports use that recording, not the currently selected folder. If an episode crosses different camera folders, split and verify the crops separately. Settings → Video library: refresh the current videos.
3. Annotate using buttons or shortcuts. Videos load in sequence; Finish + next records completion. Click Saved to see the durable save folder.
4. Seizure Processing → Consolidate: group markers, set onset and offset, draw a crop and confirm.
5. Review: verify confirmed episodes and crops (Verify All is available).
6. Export: generate clips and consolidated spreadsheet, then download the export.

Click the small **i** on either toolbar for this guide.

## Requirements and data safety

- Python 3.9 or newer, Git, Chrome recommended. No Python package installation is required for the app itself.
- Source MP4 names must contain a date and time in the supported format, e.g. 2023-02-13 06-20-31.mp4. The review window filters by recording date.
- Original videos are read-only. New reviewers use separate local data folders, browser drafts and review state. This is not a multi-user cloud sync or access-control system. Do not edit the same reviewer session from multiple tabs or computers simultaneously.
- Keep workspace folders outside the application and source video folders. Move an existing project only after saving and making a backup. To resume an existing reviewer choose Open existing and its original workspace root. Legacy sessions can be opened using Use old sessions. Existing Mac configuration is preserved.
- Crop preview and export require FFmpeg and FFprobe, including H.264 encoding and drawtext for labeled clips. Export runs are saved separately and include Excel/CSV and MP4 files.
- Windows support has been implemented but needs a real Windows end-to-end acceptance test. macOS first-install and export regression testing are also recommended.

## Shortcuts

Y yes seizure · ? possible · T note · R restless sleep · Space play/pause · Left/Right scrub · Z undo · B hide/show buttons.

## Troubleshooting

Check the save indicator and Settings first. If a required tool cannot be installed on a managed computer, contact IT; do not bypass institutional security policies. The launcher log is in the operating system's temporary folder as pig-annotator.log. Use the configured source folder rather than a Mac-specific mount path on Windows.
