#!/bin/zsh
cd "/Users/valentinadelatorre/Documents/ChatGPT/Pig Annotation Valentina" || exit 1
echo "Drag an exported annotation CSV onto this terminal window, then press Return:"
read csv_path
python3 export_detection_clips.py "$csv_path" --output-dir exported_clips
echo
echo "Done. Clips are in:"
echo "/Users/valentinadelatorre/Documents/ChatGPT/Pig Annotation Valentina/exported_clips"
echo "Press Return to close."
read
