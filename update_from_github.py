#!/usr/bin/env python3
"""Apply a fast-forward GitHub update and restart only this local annotator server."""
import os
import signal
import subprocess
import sys
import time
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("PIG_ANNOTATOR_DATA_DIR", str(ROOT / "session_data")))
LOG = DATA_DIR / "updater.log"
STATUS = DATA_DIR / "update-status.json"
def report(state, message):
    import json
    STATUS.parent.mkdir(exist_ok=True)
    STATUS.write_text(json.dumps({"state":state,"message":message,"updated":time.time()}), encoding="utf-8")
def git(*args):
    executable = "git"
    saved = ROOT / ".git-path.txt"
    if os.name == "nt" and saved.is_file():
        candidate = Path(saved.read_text(encoding="utf-8-sig").strip())
        if candidate.is_file():
            executable = str(candidate)
    return subprocess.run([executable, "-C", str(ROOT), *args], capture_output=True, text=True, timeout=90, env={**os.environ,"GIT_TERMINAL_PROMPT":"0"})
def main():
    pid = int(sys.argv[1])
    try:
        report("running","Checking GitHub...")
        if not (ROOT / ".git").exists():
            raise RuntimeError("Install from a Git clone, not a ZIP.")
        status = git("status","--porcelain","--untracked-files=no")
        if status.returncode or status.stdout.strip():
            raise RuntimeError("Tracked code has local changes. Update cancelled to protect modifications.")
        fetched = git("fetch","origin","main")
        if fetched.returncode:
            raise RuntimeError("GitHub fetch failed: " + (fetched.stderr or fetched.stdout).strip()[-350:])
        current = git("rev-parse","HEAD").stdout.strip()
        remote = git("rev-parse","origin/main").stdout.strip()
        if current == remote:
            report("current","Already up to date.")
            return
        merged = git("merge","--ff-only","origin/main")
        if merged.returncode:
            raise RuntimeError("Fast-forward update failed: " + (merged.stderr or merged.stdout).strip()[-350:])
        report("restarting","Code updated; restarting the annotator.")
        os.kill(pid, signal.SIGTERM)
        time.sleep(1.2)
        with open(Path(tempfile.gettempdir())/"pig-annotator.log","a") as log:
            subprocess.Popen([sys.executable,str(ROOT/"server.py")],cwd=str(ROOT),stdout=log,stderr=log,**({"creationflags":subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS} if os.name=="nt" else {"start_new_session":True}))
        report("updated","Updated to " + remote[:8] + ". Reload the browser.")
    except Exception as error:
        report("error",str(error))
if __name__ == "__main__":
    main()
