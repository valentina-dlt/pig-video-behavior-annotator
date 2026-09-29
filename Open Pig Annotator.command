#!/bin/zsh
VIDEO_ROOT="/Volumes/INCR-SFARI_behaviour/Projects/CDKL5_Pigs/Pigs/Pig Videos/Videos up to 10th March/Pens 1-12, 13-24 up to 10 March/Pens 1-12- Litter 2 and 3- Jan 23 onwards"
if [[ -d "$VIDEO_ROOT" ]]; then
  open "$VIDEO_ROOT"
else
  osascript -e 'display alert "Video drive unavailable" message "Connect INCR-SFARI_behaviour, then open the annotator again." as warning'
fi
open -a "Google Chrome" "/Users/valentinadelatorre/Documents/ChatGPT/Pig Annotation Valentina/index.html"
