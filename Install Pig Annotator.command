#!/bin/zsh
set -e
cd "$(dirname "$0")"
if ! command -v git >/dev/null || ! /usr/bin/python3 -c 'import sys; assert sys.version_info >= (3,9)' 2>/dev/null; then
  /usr/bin/osascript -e 'display dialog "PiG Annotator needs Apple Command Line Tools (Git and Python). Click OK to start installation, then reopen this installer." buttons {"OK"}'
  xcode-select --install || true
  exit 1
fi
folder=$(/usr/bin/osascript -e 'POSIX path of (choose folder with prompt "Choose where to install PiG Annotator (software only)" default location (path to documents folder))') || exit 0
dest="$folder/PiG-Annotator"
if [[ ! -e "$dest" ]]; then
  git clone https://github.com/valentina-dlt/pig-video-behavior-annotator.git "$dest"
elif [[ ! -d "$dest/.git" ]]; then
  /usr/bin/osascript -e 'display alert "The selected installation folder already exists. Choose another location."'
  exit 1
fi
chmod +x "$dest/Open Pig Annotator.command"
if ! command -v ffmpeg >/dev/null && [[ ! -x "$HOME/.local/bin/ffmpeg" ]]; then
  /usr/bin/osascript -e 'display dialog "FFmpeg is needed only for cropped video exports. You can begin annotating now and install FFmpeg later." buttons {"OK"}'
fi
if ! /usr/bin/python3 "$dest/desktop_shortcut.py"; then
  /usr/bin/osascript -e 'display dialog "To add a desktop shortcut, locate Open Pig Annotator.command in Finder, choose Make Alias, and move the alias to Desktop." buttons {"OK"}'
fi
open "$dest/Open Pig Annotator.command"
