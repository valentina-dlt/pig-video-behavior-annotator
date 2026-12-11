"""Bounded read-only health check. Run in a child process so stalled SMB I/O
cannot block the HTTP server or create unbounded background probes."""
import json
import os
import sys
from pathlib import Path
import network_video_stream as network

def check(root, relative=""):
    root=Path(root).resolve(strict=True)
    if not root.is_dir():
        raise OSError("Video source is not a directory")
    if relative:
        sample=(root/relative).resolve(strict=True)
        sample.relative_to(root)
        if sample.suffix.lower()!=".mp4": raise ValueError("Not a video")
    else:
        sample=None
        # Bounded sample search; do not enumerate the whole dataset.
        folders=[(root,0)]
        visited=0
        while folders and visited<400 and sample is None:
            folder,depth=folders.pop()
            with os.scandir(folder) as entries:
                for entry in entries:
                    visited+=1
                    if entry.is_file(follow_symlinks=False) and entry.name.lower().endswith(".mp4"):
                        sample=Path(entry.path); break
                    if depth<7 and entry.is_dir(follow_symlinks=False):
                        folders.append((Path(entry.path),depth+1))
                    if visited>=400: break
        if sample is None:
            return {"state":"folder_only","message":"Folder is readable; no sample video found in limited check."}
    with sample.open("rb") as handle:
        if not handle.read(32): raise OSError("Video is empty")
    return {"state":"connected","message":"Video opened read-only."}

if __name__=="__main__":
    try:
        source=sys.argv[1]
        root=Path(source) if source else network.locate_series_root(network.SERIES)
        print(json.dumps(check(root,sys.argv[2] if len(sys.argv)>2 else "")))
    except (OSError,ValueError) as exc:
        print(json.dumps({"state":"unavailable","message":str(exc)}))
