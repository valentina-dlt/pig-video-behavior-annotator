#!/usr/bin/env python3
"""Shared local launcher; no application dependencies beyond Python."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import json
import urllib.request
import webbrowser
from pathlib import Path

ROOT=Path(__file__).resolve().parent
URL="http://127.0.0.1:8765"
LOG=Path(tempfile.gettempdir())/"pig-annotator.log"

def running():
    try:
        with urllib.request.urlopen(URL+"/api/workspace",timeout=1) as response:
            info=json.load(response)
        if Path(info["project_dir"]).resolve()!=ROOT:
            raise RuntimeError("Another PiG Annotator installation is running. Open that installation or close its server first.")
        return True
    except (OSError,ValueError,KeyError):
        return False

def browser():
    candidates=[]
    if os.name=="nt":
        candidates=[Path(os.environ.get(key,""))/"Google"/"Chrome"/"Application"/"chrome.exe" for key in ("PROGRAMFILES","PROGRAMFILES(X86)","LOCALAPPDATA") if os.environ.get(key)]
    elif sys.platform=="darwin":
        candidates=[Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    for chrome in candidates:
        if chrome.is_file():
            subprocess.Popen([str(chrome),URL])
            return
    webbrowser.open(URL)

def main():
    # Never inherit a network drive as the application working directory.
    os.chdir(ROOT)
    if os.name == "nt":
        saved = ROOT / ".git-path.txt"
        if saved.is_file():
            git = Path(saved.read_text(encoding="utf-8-sig").strip())
            if git.is_file():
                os.environ["PATH"] = str(git.parent) + os.pathsep + os.environ.get("PATH", "")
    if not (ROOT / "server.py").is_file():
        raise RuntimeError("Application files missing from " + str(ROOT))
    if not running():
        with LOG.open("a") as log:
            process=subprocess.Popen([sys.executable,str(ROOT/"server.py")],cwd=str(ROOT),stdout=log,stderr=log,stdin=subprocess.DEVNULL,**({"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.DETACHED_PROCESS} if os.name=="nt" else {"start_new_session":True}))
        for _ in range(100):
            if running(): break
            if process.poll() is not None: raise RuntimeError("Server did not start. See "+str(LOG))
            time.sleep(.25)
        else: raise RuntimeError("Server did not become ready. See "+str(LOG))
    browser()
if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(exc,file=sys.stderr)
        sys.exit(1)
