#!/usr/bin/env python3
"""One-time local migration for the existing Pig_Stuff installation.
No deletion, no overwrites, no network access. Close both applications first.
Every displaced file is retained in a dated recovery directory.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime

home=Path.home()
base=home/"Documents"/"Pig_Stuff"
app=base/"Pig-Video-Annotator"
source=app/"session_data"
dest=base/"PiG-Annotator-Workspace"
config=home/"Library"/"Application Support"/"PiG Annotator"/"workspace.json"

def die(msg):
    raise SystemExit(msg)
def fingerprint(root):
    result={}
    for p in root.rglob("*"):
        if p.is_symlink():
            die("Symlink found; migration stopped: "+str(p))
        if p.is_file():
            h=hashlib.sha256()
            with p.open("rb") as f:
                for block in iter(lambda:f.read(1024*1024),b""):
                    h.update(block)
            result[str(p.relative_to(root))]=h.hexdigest()
    return result

if Path(__file__).resolve().parent != app.resolve():
    die("Run this helper from the intended Documents/Pig_Stuff installation.")
if not source.is_dir() or not (app/".git").is_dir():
    die("Expected existing installation and session_data not found.")
if dest.exists():
    die("Destination already exists; no changes made.")
if not config.is_file():
    die("Current permanent workspace configuration is missing.")
settings=json.loads(config.read_text())
if Path(settings["data_dir"]).resolve()!=source.resolve() or settings.get("reviewer"):
    die("Current workspace does not match the original session_data; no changes made.")
if subprocess.run(["/usr/sbin/lsof","-nP","-iTCP:8765","-sTCP:LISTEN"],capture_output=True).returncode==0:
    die("Annotator is still running. Save, finish exports, and stop its server first.")
processes=subprocess.check_output(["ps","-axo","pid,command"],text=True)
if any("pigtrack.gui" in line and "python" in line.lower() for line in processes.splitlines()):
    die("Close Pig-Tracking first.")
for pig in ("17","28"):
    p=source/("pig_"+pig)/"session.json"
    if not p.is_file():
        die("Missing expected Pig "+pig+" session.")
    session=json.loads(p.read_text())
    print("Pig",pig,"events:",len(session.get("state",{}).get("events",[])))
archive=base/"Archived_Pig_Stuff"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
archive.mkdir(parents=True,exist_ok=False)
shutil.copy2(config,archive/"workspace.json")
print("Copying and verifying workspace...")
before=fingerprint(source)
shutil.copytree(source,dest)
if fingerprint(dest)!=before or fingerprint(source)!=before:
    die("Verification failed. Both folders retained. Configuration unchanged.")
settings.update(data_dir=str(dest),workspace_root=str(dest),scope_required=True)
temp=config.with_suffix(".migration.tmp")
temp.write_text(json.dumps(settings,indent=2))
os.replace(temp,config)
shutil.move(str(source),str(archive/"original_session_data"))
for label,path in [
    ("old-annotator",home/"Documents"/"Pig-Video-Annotator"),
    ("documents-zip-annotator",base/"pig-video-behavior-annotator-main"),
    ("downloads-zip-annotator",home/"Downloads"/"pig-video-behavior-annotator-main"),
    ("documents-loose-session.json",base/"session.json"),
    ("downloads-loose-session.json",home/"Downloads"/"session.json"),
]:
    if path.exists() and not path.is_symlink():
        shutil.move(str(path),str(archive/label))
# Only archive the Downloads tracking installation if the Documents environment
# proves it imports from the correct checkout and its launchers are relocated.
tracking=base/"Pig-Tracking-main"
old_tracking=home/"Downloads"/"Pig-Tracking-main"
if old_tracking.is_dir() and not old_tracking.is_symlink():
    py=tracking/".venv"/"bin"/"python"
    try:
        check=subprocess.run([str(py),"-c","import pigtrack,torch; print(pigtrack.__file__); print(torch.backends.mps.is_available())"],cwd=str(tracking),capture_output=True,text=True,timeout=60)
        old_bytes=str(old_tracking).encode()
        stale=[]
        for p in (tracking/".venv"/"bin").iterdir():
            if p.is_file() and not p.is_symlink():
                with p.open("rb") as f: head=f.read(65536)
                if b"\x00" not in head and old_bytes in head: stale.append(p.name)
        if check.returncode==0 and str(tracking) in check.stdout and not stale:
            shutil.move(str(old_tracking),str(archive/"downloads-tracking"))
        else:
            print("Downloads tracking copy retained: environment requires further verification.")
    except (OSError,subprocess.SubprocessError) as e:
        print("Downloads tracking copy retained:",e)
print("Verified workspace:",dest)
print("All displaced originals retained:",archive)
print("Open the Annotator from:",app)
